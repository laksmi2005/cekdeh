"""Modul baca dan tulis berkas .docx di tingkat run serta ekspor CSV."""

from __future__ import annotations

import copy
import csv
import io
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, BinaryIO

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.hyperlink import Hyperlink
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from checker.models import Temuan
from checker.rules import periksa_dokumen_lapis1

_TAG_AMAN_DALAM_RUN = {"rPr", "t"}


@dataclass
class ParagrafDocx:
    """Representasi satu paragraf hasil pembacaan berkas .docx."""

    paragraf_id: int
    lokasi: str  # "body" | "tabel"
    gaya: str
    teks: str
    rentang_miring: list[tuple[int, int]]
    rentang_tautan: list[tuple[int, int]]


@dataclass
class RingkasanTerapan:
    """Ringkasan hasil penerapan komentar atau perbaikan ke dokumen .docx."""

    jumlah_diterapkan: int
    jumlah_dilewati: int
    detail_dilewati: list[str]


def _muat_dokumen(sumber: str | Path | bytes | BinaryIO) -> Document:
    """Buka Document dari path, bytes, atau stream biner tanpa mengubah aslinya."""
    if isinstance(sumber, (str, Path)):
        return Document(str(sumber))
    if isinstance(sumber, (bytes, bytearray)):
        return Document(io.BytesIO(sumber))
    pos = sumber.tell() if hasattr(sumber, "seekable") and sumber.seekable() else None
    data = sumber.read()
    if pos is not None:
        sumber.seek(pos)
    return Document(io.BytesIO(data))


def _kumpulkan_paragraf_tabel(
    tbl: Table,
    hasil: list[tuple[Paragraph, str]],
    dilihat: set[int],
) -> None:
    """Telusuri seluruh sel tabel (termasuk tabel bersarang) secara terurut tanpa duplikasi."""
    for row in tbl.rows:
        for cell in row.cells:
            for child in cell._tc:
                if isinstance(child, CT_P):
                    pid = id(child)
                    if pid not in dilihat:
                        dilihat.add(pid)
                        hasil.append((Paragraph(child, cell), "tabel"))
                elif isinstance(child, CT_Tbl):
                    _kumpulkan_paragraf_tabel(Table(child, cell), hasil, dilihat)


def _iter_semua_paragraf(doc: Document) -> list[tuple[Paragraph, str]]:
    """Kumpulkan seluruh paragraf pada badan dokumen dan tabel sesuai urutan baca."""
    hasil: list[tuple[Paragraph, str]] = []
    dilihat: set[int] = set()

    for child in doc.element.body:
        if isinstance(child, CT_P):
            pid = id(child)
            if pid not in dilihat:
                dilihat.add(pid)
                hasil.append((Paragraph(child, doc), "body"))
        elif isinstance(child, CT_Tbl):
            _kumpulkan_paragraf_tabel(Table(child, doc), hasil, dilihat)

    return hasil


def _run_aman_diubah(run: Run) -> bool:
    """Periksa apakah run hanya berisi rPr dan elemen teks <w:t> biasa."""
    for child in run._r:
        nama = child.tag.rsplit("}", 1)[-1]
        if nama not in _TAG_AMAN_DALAM_RUN:
            return False
    return True


def _peta_run_paragraf(paragraph: Paragraph) -> list[dict[str, Any]]:
    """Petakan setiap Run dan Hyperlink dalam paragraf beserta rentang offset teksnya."""
    peta: list[dict[str, Any]] = []
    cursor = 0
    for item in paragraph.iter_inner_content():
        teks_item = item.text
        panjang = len(teks_item)
        if isinstance(item, Hyperlink):
            peta.append(
                {
                    "jenis": "hyperlink",
                    "obj": item,
                    "start": cursor,
                    "end": cursor + panjang,
                    "aman": False,
                }
            )
        else:
            peta.append(
                {
                    "jenis": "run",
                    "obj": item,
                    "start": cursor,
                    "end": cursor + panjang,
                    "aman": _run_aman_diubah(item),
                }
            )
        cursor += panjang
    return peta


def _gabungkan_rentang(rentang: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Gabungkan rentang yang bersebelahan atau tumpang-tindih."""
    if not rentang:
        return []
    terurut = sorted(rentang)
    hasil = [terurut[0]]
    for s, e in terurut[1:]:
        prev_s, prev_e = hasil[-1]
        if s <= prev_e:
            hasil[-1] = (prev_s, max(prev_e, e))
        else:
            hasil.append((s, e))
    return hasil


def _set_run_text(run: Run, teks_baru: str) -> None:
    """Ubah teks run dengan tetap menjaga xml:space='preserve' untuk spasi tepi."""
    run.text = teks_baru
    for t_el in run._r.findall(qn("w:t")):
        if teks_baru.startswith(" ") or teks_baru.endswith(" "):
            t_el.set(qn("xml:space"), "preserve")


def _pecah_run_pada_offset(
    paragraph: Paragraph,
    run_info: dict[str, Any],
    offset_global: int,
) -> tuple[Run, Run]:
    """Pecah satu run teks aman pada offset_global menjadi dua run bersaudara berformat identik."""
    run_kiri: Run = run_info["obj"]
    lokal = offset_global - run_info["start"]
    teks_penuh = run_kiri.text
    teks_kiri = teks_penuh[:lokal]
    teks_kanan = teks_penuh[lokal:]

    _set_run_text(run_kiri, teks_kiri)

    new_r = OxmlElement("w:r")
    if run_kiri._r.rPr is not None:
        new_r.append(copy.deepcopy(run_kiri._r.rPr))
    t_el = OxmlElement("w:t")
    if teks_kanan.startswith(" ") or teks_kanan.endswith(" "):
        t_el.set(qn("xml:space"), "preserve")
    t_el.text = teks_kanan
    new_r.append(t_el)

    run_kiri._r.addnext(new_r)
    return run_kiri, Run(new_r, paragraph)


def _cari_posisi_teks(teks_paragraf: str, temuan: Temuan) -> tuple[int, int] | None:
    """Verifikasi atau cari ulang posisi teks_asli agar tahan terhadap selisih offset minor."""
    s, e = temuan.start, temuan.end
    if 0 <= s < e <= len(teks_paragraf) and teks_paragraf[s:e] == temuan.teks_asli:
        return s, e

    if not temuan.teks_asli:
        return None

    kandidat: list[int] = []
    mulai = 0
    while True:
        idx = teks_paragraf.find(temuan.teks_asli, mulai)
        if idx == -1:
            break
        kandidat.append(idx)
        mulai = idx + 1

    if not kandidat:
        return None

    terdekat = min(kandidat, key=lambda idx: abs(idx - temuan.start))
    return terdekat, terdekat + len(temuan.teks_asli)


def baca_docx(sumber: str | Path | bytes | BinaryIO) -> list[ParagrafDocx]:
    """Baca seluruh paragraf badan dan tabel dari .docx tanpa mengubah dokumen."""
    doc = _muat_dokumen(sumber)
    daftar: list[ParagrafDocx] = []

    for idx, (p, lokasi) in enumerate(_iter_semua_paragraf(doc), start=1):
        peta = _peta_run_paragraf(p)
        teks = "".join(
            item["obj"].text for item in peta
        )
        miring_raw: list[tuple[int, int]] = []
        tautan_raw: list[tuple[int, int]] = []

        for item in peta:
            if item["end"] <= item["start"]:
                continue
            if item["jenis"] == "hyperlink":
                tautan_raw.append((item["start"], item["end"]))
            elif item["jenis"] == "run" and item["obj"].italic is True:
                miring_raw.append((item["start"], item["end"]))

        gaya = p.style.name if p.style is not None and p.style.name else ""
        daftar.append(
            ParagrafDocx(
                paragraf_id=idx,
                lokasi=lokasi,
                gaya=gaya,
                teks=teks,
                rentang_miring=_gabungkan_rentang(miring_raw),
                rentang_tautan=_gabungkan_rentang(tautan_raw),
            )
        )

    return daftar


def periksa_docx_lapis1(
    sumber: str | Path | bytes | BinaryIO,
    lewati_daftar_pustaka: bool = True,
    sertakan_perlu_dicek: bool = False,
) -> tuple[list[ParagrafDocx], list[Temuan]]:
    """Baca .docx dan jalankan pemeriksaan Lapis 1 sambil menghormati huruf miring dan tautan."""
    paragraf_docx = baca_docx(sumber)
    teks_list = [p.teks for p in paragraf_docx]
    miring_map = {p.paragraf_id: p.rentang_miring for p in paragraf_docx if p.rentang_miring}
    tambahan_map = {
        p.paragraf_id: [(s, e, "tautan") for s, e in p.rentang_tautan]
        for p in paragraf_docx
        if p.rentang_tautan
    }
    temuan = periksa_dokumen_lapis1(
        teks_list,
        lewati_daftar_pustaka=lewati_daftar_pustaka,
        sertakan_perlu_dicek=sertakan_perlu_dicek,
        rentang_miring_per_paragraf=miring_map,
        rentang_tambahan_per_paragraf=tambahan_map,
    )
    return paragraf_docx, temuan


def format_teks_komentar(temuan: Temuan) -> str:
    """Format isi komentar Word agar ringkas, sopan, dan mudah ditelusuri ke aturannya."""
    saran = temuan.teks_saran if temuan.teks_saran else "(Perlu dicek manual)"
    return (
        f"[Cekdeh | {temuan.id_aturan}] {temuan.kategori} "
        f"({temuan.tingkat_keparahan}, yakin: {temuan.tingkat_yakin})\n"
        f"Asli: {temuan.teks_asli}\n"
        f"Saran: {saran}\n"
        f"Penjelasan: {temuan.penjelasan}\n"
        f"Rujukan: {temuan.rujukan}"
    )


def terapkan_komentar_docx(
    sumber: str | Path | bytes | BinaryIO,
    temuan_list: list[Temuan],
    author: str = "Cekdeh",
    initials: str = "CD",
) -> tuple[bytes, RingkasanTerapan]:
    """Mode A: tambahkan semua temuan sebagai komentar Word tanpa mengubah isi naskah."""
    doc = _muat_dokumen(sumber)
    paragraf_map = {
        idx: p for idx, (p, _) in enumerate(_iter_semua_paragraf(doc), start=1)
    }

    per_paragraf: dict[int, list[Temuan]] = defaultdict(list)
    for t in temuan_list:
        per_paragraf[t.paragraf_id].append(t)

    diterapkan = 0
    dilewati: list[str] = []

    for pid, daftar in per_paragraf.items():
        p = paragraf_map.get(pid)
        if p is None:
            for t in daftar:
                dilewati.append(f"P{pid} ({t.id_aturan}): paragraf tidak ditemukan.")
            continue

        # Proses dari kanan ke kiri agar pemecahan run tidak menggeser offset temuan sebelumnya
        for t in sorted(daftar, key=lambda x: (x.start, x.end), reverse=True):
            peta = _peta_run_paragraf(p)
            teks_p = "".join(item["obj"].text for item in peta)
            posisi = _cari_posisi_teks(teks_p, t)
            if posisi is None:
                dilewati.append(f"P{pid} ({t.id_aturan}): teks '{t.teks_asli}' tidak ditemukan.")
                continue

            s, e = posisi

            # Pecah run batas kanan lebih dulu jika memotong di tengah run aman
            for item in peta:
                if item["jenis"] == "run" and item["aman"] and item["start"] < e < item["end"]:
                    _pecah_run_pada_offset(p, item, e)
                    peta = _peta_run_paragraf(p)
                    break

            # Pecah run batas kiri jika memotong di tengah run aman
            for item in peta:
                if item["jenis"] == "run" and item["aman"] and item["start"] < s < item["end"]:
                    _pecah_run_pada_offset(p, item, s)
                    peta = _peta_run_paragraf(p)
                    break

            target_runs = [
                item["obj"]
                for item in peta
                if item["jenis"] == "run" and item["start"] < e and item["end"] > s
            ]
            if not target_runs:
                dilewati.append(
                    f"P{pid} ({t.id_aturan}): rentang '{t.teks_asli}' berada di luar run teks (mis. tautan)."
                )
                continue

            doc.add_comment(
                runs=target_runs,
                text=format_teks_komentar(t),
                author=author,
                initials=initials,
            )
            diterapkan += 1

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue(), RingkasanTerapan(
        jumlah_diterapkan=diterapkan,
        jumlah_dilewati=len(dilewati),
        detail_dilewati=dilewati,
    )


def terapkan_perbaikan_docx(
    sumber: str | Path | bytes | BinaryIO,
    temuan_diterima: list[Temuan],
) -> tuple[bytes, RingkasanTerapan]:
    """Mode B: terapkan saran yang diterima di tingkat run sambil menjaga format asli."""
    doc = _muat_dokumen(sumber)
    paragraf_map = {
        idx: p for idx, (p, _) in enumerate(_iter_semua_paragraf(doc), start=1)
    }

    per_paragraf: dict[int, list[Temuan]] = defaultdict(list)
    dilewati: list[str] = []

    for t in temuan_diterima:
        if not t.teks_saran or t.teks_saran == t.teks_asli:
            dilewati.append(f"P{t.paragraf_id} ({t.id_aturan}): tidak memiliki teks saran pengganti.")
            continue
        per_paragraf[t.paragraf_id].append(t)

    diterapkan = 0

    for pid, daftar in per_paragraf.items():
        p = paragraf_map.get(pid)
        if p is None:
            for t in daftar:
                dilewati.append(f"P{pid} ({t.id_aturan}): paragraf tidak ditemukan.")
            continue

        rentang_terpakai: list[tuple[int, int]] = []

        for t in sorted(daftar, key=lambda x: (x.start, x.end), reverse=True):
            peta = _peta_run_paragraf(p)
            teks_p = "".join(item["obj"].text for item in peta)
            posisi = _cari_posisi_teks(teks_p, t)
            if posisi is None:
                dilewati.append(f"P{pid} ({t.id_aturan}): teks '{t.teks_asli}' tidak ditemukan.")
                continue

            s, e = posisi
            if any(s < prev_e and e > prev_s for prev_s, prev_e in rentang_terpakai):
                dilewati.append(
                    f"P{pid} ({t.id_aturan}): tumpang-tindih dengan perbaikan lain pada '{t.teks_asli}'."
                )
                continue

            terkena = [item for item in peta if item["start"] < e and item["end"] > s]
            if not terkena or any(item["jenis"] != "run" or not item["aman"] for item in terkena):
                dilewati.append(
                    f"P{pid} ({t.id_aturan}): rentang '{t.teks_asli}' menyentuh elemen non-teks/tautan yang dilindungi."
                )
                continue

            if len(terkena) == 1:
                info = terkena[0]
                run: Run = info["obj"]
                lok_s = s - info["start"]
                lok_e = e - info["start"]
                teks_baru = run.text[:lok_s] + t.teks_saran + run.text[lok_e:]
                _set_run_text(run, teks_baru)
            else:
                first_info = terkena[0]
                last_info = terkena[-1]
                r_first: Run = first_info["obj"]
                r_last: Run = last_info["obj"]
                lok_s = s - first_info["start"]
                lok_e = e - last_info["start"]

                _set_run_text(r_first, r_first.text[:lok_s] + t.teks_saran)
                for mid in terkena[1:-1]:
                    _set_run_text(mid["obj"], "")
                _set_run_text(r_last, r_last.text[lok_e:])

            rentang_terpakai.append((s, e))
            diterapkan += 1

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue(), RingkasanTerapan(
        jumlah_diterapkan=diterapkan,
        jumlah_dilewati=len(dilewati),
        detail_dilewati=dilewati,
    )


def ekspor_temuan_csv(
    temuan_list: list[Temuan],
    status_per_indeks: dict[int, str] | None = None,
) -> bytes:
    """Ekspor daftar temuan ke CSV (UTF-8 BOM agar rapi dibuka di Microsoft Excel Windows)."""
    buf = io.StringIO()
    kolom = [
        "paragraf_id",
        "kalimat_asli",
        "teks_asli",
        "teks_saran",
        "kategori",
        "id_aturan",
        "rujukan",
        "penjelasan",
        "tingkat_keparahan",
        "tingkat_yakin",
        "sumber_lapis",
        "status",
    ]
    writer = csv.DictWriter(buf, fieldnames=kolom)
    writer.writeheader()
    for idx, t in enumerate(temuan_list):
        status = status_per_indeks.get(idx, "menunggu") if status_per_indeks else "menunggu"
        writer.writerow(
            {
                "paragraf_id": t.paragraf_id,
                "kalimat_asli": t.kalimat_asli,
                "teks_asli": t.teks_asli,
                "teks_saran": t.teks_saran,
                "kategori": t.kategori,
                "id_aturan": t.id_aturan,
                "rujukan": t.rujukan,
                "penjelasan": t.penjelasan,
                "tingkat_keparahan": t.tingkat_keparahan,
                "tingkat_yakin": t.tingkat_yakin,
                "sumber_lapis": t.sumber_lapis,
                "status": status,
            }
        )
    return buf.getvalue().encode("utf-8-sig")
