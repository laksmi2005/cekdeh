"""Fungsi pembantu antarmuka Cekdeh yang dapat diuji secara terpisah dari Streamlit."""

from __future__ import annotations

import os
import re
from collections import defaultdict
from typing import Any

from dotenv import load_dotenv

from checker.kbbi import normalisasi_kata_kbbi
from checker.llm import HasilLapis2
from checker.models import Temuan

_ID_ATURAN_KALIMAT_EFEKTIF = {
    "EXT-E-01",
    "EXT-E-02",
    "EXT-E-03",
    "EXT-E-04",
    "EXT-E-05",
}


def cek_status_env_gemini() -> tuple[bool, str]:
    """Periksa apakah GEMINI_API_KEY di .env siap dipakai tanpa membocorkan isinya."""
    load_dotenv(override=True)
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
    siap = bool(api_key) and api_key != "isi_api_key_gemini_anda_di_sini"
    return siap, model


def pecah_paragraf_teks(teks_mentah: str) -> list[str]:
    """Pecah teks tempelan menjadi daftar paragraf per baris tidak kosong."""
    if not teks_mentah:
        return []
    return [baris for baris in teks_mentah.splitlines() if baris.strip()]


def kelompokkan_temuan(
    temuan_lapis1: list[Temuan],
    hasil_lapis2: HasilLapis2 | None = None,
) -> dict[str, Any]:
    """Gabungkan semua temuan dan petakan indeksnya ke 4 kelompok tinjauan."""
    semua: list[Temuan] = []
    indeks_utama: list[int] = []
    indeks_rendah: list[int] = []
    indeks_efektif: list[int] = []
    indeks_perlu_dicek: list[int] = []

    for t in temuan_lapis1:
        idx = len(semua)
        semua.append(t)
        if t.tingkat_keparahan == "perlu_dicek":
            indeks_perlu_dicek.append(idx)
        else:
            indeks_utama.append(idx)

    if hasil_lapis2 is not None:
        for t in hasil_lapis2.temuan:
            idx = len(semua)
            semua.append(t)
            indeks_utama.append(idx)

        for t in hasil_lapis2.temuan_yakin_rendah:
            idx = len(semua)
            semua.append(t)
            indeks_rendah.append(idx)

        for t in hasil_lapis2.saran_kalimat_efektif:
            idx = len(semua)
            semua.append(t)
            indeks_efektif.append(idx)

    return {
        "semua_temuan": semua,
        "indeks_utama": indeks_utama,
        "indeks_rendah": indeks_rendah,
        "indeks_efektif": indeks_efektif,
        "indeks_perlu_dicek": indeks_perlu_dicek,
    }


def indeks_layak_terima_yakin_tinggi(
    semua_temuan: list[Temuan],
    indeks_utama: list[int],
) -> list[int]:
    """Ambil indeks temuan utama berkeyakinan tinggi yang aman diterima otomatis."""
    layak: list[int] = []
    for idx in indeks_utama:
        if idx < 0 or idx >= len(semua_temuan):
            continue
        t = semua_temuan[idx]
        if (
            t.tingkat_yakin == "tinggi"
            and t.dapat_diterapkan_otomatis is True
            and t.tingkat_keparahan != "perlu_dicek"
            and bool(t.teks_saran)
            and t.teks_saran != t.teks_asli
            and t.id_aturan not in _ID_ATURAN_KALIMAT_EFEKTIF
        ):
            layak.append(idx)
    return layak


def saring_indeks_temuan(
    daftar_indeks: list[int],
    semua_temuan: list[Temuan],
    status_map: dict[int, str],
    kategori_dipilih: list[str] | None = None,
    keyakinan_dipilih: list[str] | None = None,
    status_dipilih: list[str] | None = None,
) -> list[int]:
    """Saring daftar indeks temuan berdasarkan kategori, tingkat keyakinan, dan status."""
    kat_set = set(kategori_dipilih) if kategori_dipilih else None
    yak_set = set(keyakinan_dipilih) if keyakinan_dipilih else None
    sta_set = set(status_dipilih) if status_dipilih else None

    hasil: list[int] = []
    for idx in daftar_indeks:
        t = semua_temuan[idx]
        status = status_map.get(idx, "menunggu")
        if kat_set is not None and t.kategori not in kat_set:
            continue
        if yak_set is not None and t.tingkat_yakin not in yak_set:
            continue
        if sta_set is not None and status not in sta_set:
            continue
        hasil.append(idx)
    return hasil


def bangun_baris_tabel(
    daftar_indeks: list[int],
    semua_temuan: list[Temuan],
    status_map: dict[int, str],
) -> list[dict[str, Any]]:
    """Bangun daftar baris untuk tabel ringkasan temuan di antarmuka."""
    baris: list[dict[str, Any]] = []
    for idx in daftar_indeks:
        t = semua_temuan[idx]
        baris.append(
            {
                "No. Paragraf": t.paragraf_id,
                "Kalimat Asli": t.kalimat_asli,
                "Teks Asli": t.teks_asli,
                "Saran": t.teks_saran if t.teks_saran else "(Perlu dicek)",
                "Kategori": t.kategori,
                "Rujukan Aturan": f"{t.id_aturan} ({t.rujukan})",
                "Penjelasan": t.penjelasan,
                "Tingkat Keyakinan": t.tingkat_yakin,
                "Status": status_map.get(idx, "menunggu"),
            }
        )
    return baris


def ekstrak_kata_untuk_kbbi(teks_asli: str) -> str:
    """Ambil satu kata bersih yang representatif dari teks temuan untuk dicek di KBBI."""
    bersih = teks_asli.strip()
    if not bersih:
        return ""
    token = re.findall(r"[A-Za-zÀ-ÿ]+(?:-[A-Za-zÀ-ÿ]+)*", bersih)
    if token:
        # Jika ada dua kata yang terpisah padahal seharusnya dirangkai (mis. 'di jual'),
        # ambil kata kedua atau kata yang bermakna; bila tunggal langsung normalisasi.
        if len(token) == 2 and token[0].lower() in {"di", "ke", "dari"}:
            return normalisasi_kata_kbbi(token[1])
        return normalisasi_kata_kbbi(token[0])
    return normalisasi_kata_kbbi(bersih)


def terapkan_perbaikan_teks_polos(
    paragraf_list: list[str],
    temuan_diterima: list[Temuan],
) -> tuple[str, int, int]:
    """Terapkan perbaikan diterima pada daftar paragraf teks polos dari kanan ke kiri."""
    hasil_paragraf = list(paragraf_list)
    per_paragraf: dict[int, list[Temuan]] = defaultdict(list)
    dilewati = 0

    for t in temuan_diterima:
        if not t.teks_saran or t.teks_saran == t.teks_asli:
            dilewati += 1
            continue
        if t.paragraf_id < 1 or t.paragraf_id > len(hasil_paragraf):
            dilewati += 1
            continue
        per_paragraf[t.paragraf_id].append(t)

    diterapkan = 0
    for pid, daftar in per_paragraf.items():
        teks_p = hasil_paragraf[pid - 1]
        rentang_terpakai: list[tuple[int, int]] = []

        for t in sorted(daftar, key=lambda x: (x.start, x.end), reverse=True):
            s, e = t.start, t.end
            if not (0 <= s < e <= len(teks_p) and teks_p[s:e] == t.teks_asli):
                idx_cari = teks_p.find(t.teks_asli)
                if idx_cari == -1:
                    dilewati += 1
                    continue
                s, e = idx_cari, idx_cari + len(t.teks_asli)

            if any(s < prev_e and e > prev_s for prev_s, prev_e in rentang_terpakai):
                dilewati += 1
                continue

            teks_p = teks_p[:s] + t.teks_saran + teks_p[e:]
            rentang_terpakai.append((s, e))
            diterapkan += 1

        hasil_paragraf[pid - 1] = teks_p

    return "\n\n".join(hasil_paragraf), diterapkan, dilewati
