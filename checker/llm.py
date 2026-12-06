"""Mesin pemeriksa Lapis 2 berbasis konteks dengan LLM (pengiriman per paragraf)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable

from checker.llm_provider import LLMError, LLMProvider
from checker.models import SpanTerlindungi, Temuan
from checker.protect import (
    apakah_terlindungi,
    cari_span_terlindungi,
    deteksi_rentang_daftar_pustaka,
)

_ROOT_DIR = Path(__file__).resolve().parent.parent
_DEFAULT_ATURAN_DIR = _ROOT_DIR / "data" / "aturan"

_TINGKAT_YAKIN_SAH = {"tinggi", "sedang", "rendah"}
_FIELD_WAJIB_LLM = {
    "paragraf_id",
    "teks_asli",
    "teks_saran",
    "kategori",
    "id_aturan",
    "rujukan",
    "penjelasan",
    "tingkat_yakin",
}
_ATURAN_FORMAT_MIRING = {"EYD5-I-G-01", "EYD5-I-G-03", "EYD5-I-G-03a", "EYD5-IV-00"}

KATEGORI_LAPIS2: dict[str, dict[str, Any]] = {
    "kata_depan_imbuhan": {
        "label": "Kata Depan & Imbuhan Ambigu",
        "id_aturan": [
            "EYD5-II-D",
            "EYD5-II-B-1a",
            "EYD5-II-H-01",
            "EYD5-II-H-02",
            "EYD5-II-E-02",
            "EYD5-II-E-03",
        ],
    },
    "tanda_baca": {
        "label": "Tanda Baca (Koma, Titik Koma, Titik Dua)",
        "id_aturan": [
            "EYD5-III-B-01",
            "EYD5-III-B-02",
            "EYD5-III-B-03",
            "EYD5-III-B-04",
            "EYD5-III-B-05",
            "EYD5-III-B-06",
            "EYD5-III-B-07",
            "EYD5-III-B-08",
            "EYD5-III-B-09",
            "EYD5-III-B-10",
            "EYD5-III-B-11",
            "EYD5-III-B-12",
            "EYD5-III-B-13",
            "EYD5-III-B-14",
            "EYD5-III-C-02",
            "EYD5-III-C-03",
            "EYD5-III-D-01",
            "EYD5-III-D-02",
            "EYD5-III-A-02",
        ],
    },
    "huruf_miring": {
        "label": "Huruf Miring (Istilah Asing & Nama Ilmiah)",
        "id_aturan": [
            "EYD5-I-G-01",
            "EYD5-I-G-03",
            "EYD5-I-G-03a",
            "EYD5-IV-00",
        ],
    },
    "huruf_kapital": {
        "label": "Huruf Kapital Kontekstual",
        "id_aturan": [
            "EYD5-I-F-02",
            "EYD5-I-F-04",
            "EYD5-I-F-06",
            "EYD5-I-F-07",
            "EYD5-I-F-08",
            "EYD5-I-F-09",
            "EYD5-I-F-10",
            "EYD5-I-F-11",
            "EYD5-I-F-13",
            "EYD5-I-F-14",
            "EYD5-I-F-15",
            "EYD5-I-F-16",
            "EYD5-I-F-17",
            "EYD5-I-F-18",
            "EYD5-I-F-19",
            "EYD5-I-F-20",
            "EYD5-I-F-21",
            "EYD5-I-F-23",
            "EYD5-I-F-23b",
            "EYD5-I-F-23c",
        ],
    },
    "kalimat_efektif": {
        "label": "Saran Kalimat Efektif",
        "id_aturan": [
            "EXT-E-01",
            "EXT-E-02",
            "EXT-E-03",
            "EXT-E-04",
            "EXT-E-05",
        ],
    },
}


@dataclass
class HasilLapis2:
    """Kumpulan hasil pemeriksaan kontekstual Lapis 2 yang terpisah sesuai keyakinan & jenis."""

    temuan: list[Temuan] = field(default_factory=list)
    temuan_yakin_rendah: list[Temuan] = field(default_factory=list)
    saran_kalimat_efektif: list[Temuan] = field(default_factory=list)
    paragraf_diproses: int = 0
    paragraf_dilewati: list[dict[str, Any]] = field(default_factory=list)

    def semua_temuan(self) -> list[Temuan]:
        """Gabungkan seluruh temuan Lapis 2 secara terurut."""
        gabungan = [*self.temuan, *self.temuan_yakin_rendah, *self.saran_kalimat_efektif]
        gabungan.sort(key=lambda t: (t.paragraf_id, t.start, t.end))
        return gabungan


@lru_cache(maxsize=4)
def muat_indeks_aturan(aturan_dir_str: str | None = None) -> dict[str, dict[str, Any]]:
    """Muat seluruh aturan dari data/aturan/*.json dan indeks berdasarkan id aturan."""
    aturan_dir = Path(aturan_dir_str) if aturan_dir_str else _DEFAULT_ATURAN_DIR
    indeks: dict[str, dict[str, Any]] = {}
    for berkas in sorted(aturan_dir.glob("*.json")):
        with berkas.open("r", encoding="utf-8") as f:
            data = json.load(f)
        for aturan in data.get("aturan", []):
            rid = aturan.get("id")
            if rid:
                indeks[rid] = aturan
    return indeks


def muat_aturan_relevan(
    kategori_dipilih: list[str] | None = None,
    aturan_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Ambil hanya aturan yang relevan dengan kategori Lapis 2 yang dipilih."""
    indeks = muat_indeks_aturan(str(aturan_dir) if aturan_dir else None)
    kunci_kategori = kategori_dipilih if kategori_dipilih is not None else list(KATEGORI_LAPIS2.keys())

    id_terpilih: list[str] = []
    dilihat: set[str] = set()
    for kat in kunci_kategori:
        info = KATEGORI_LAPIS2.get(kat)
        if not info:
            continue
        for rid in info["id_aturan"]:
            if rid in indeks and rid not in dilihat:
                dilihat.add(rid)
                id_terpilih.append(rid)

    hasil: list[dict[str, Any]] = []
    for rid in id_terpilih:
        r = indeks[rid]
        hasil.append(
            {
                "id": r["id"],
                "kelompok": r["kelompok"],
                "rujukan": r["rujukan"],
                "deskripsi": r["deskripsi"],
                "contoh_benar": r.get("contoh_benar", [])[:2],
                "contoh_salah": r.get("contoh_salah", [])[:2],
                "tingkat_keparahan": r.get("tingkat_keparahan", "kesalahan"),
            }
        )
    return hasil


def bangun_prompt_lapis2(
    teks: str,
    paragraf_id: int,
    aturan_relevan: list[dict[str, Any]],
    rentang_miring: list[tuple[int, int]] | None = None,
    spans_terlindungi: list[SpanTerlindungi] | None = None,
) -> tuple[str, str]:
    """Susun system prompt dan user prompt ketat per paragraf untuk LLM."""
    system_prompt = (
        "Anda adalah penyunting bahasa Indonesia ahli yang sangat berhati-hati dan taat pada "
        "EYD Edisi V (SK Kepala Badan Bahasa No. 0424/I/BS.00.01/2022).\n"
        "ATURAN KERAS:\n"
        "1. Hanya periksa aspek kontekstual sesuai daftar aturan yang diberikan pada pesan pengguna.\n"
        "2. DILARANG menambah atau menghapus isi, mengubah gaya penulis, atau mengganti istilah teknis.\n"
        "3. DILARANG mengubah teks di dalam kutipan langsung (\"...\"), URL, email, sitasi ((Nama, 2020) / [1]), "
        "nama orang/lembaga, kode/rumus, serta potongan teks yang sudah bergaya miring.\n"
        "4. Lebih baik melewatkan satu hal yang meragukan daripada menyalahkan tulisan yang sebenarnya benar. "
        "Jika ragu, beri tingkat_yakin \"rendah\".\n"
        "5. Saran kalimat efektif (EXT-E-01 s.d. EXT-E-05) hanya berupa saran perbaikan ringkas, bukan kesalahan ejaan.\n"
        "6. 'teks_asli' HARUS merupakan kutipan persis (verbatim) dari paragraf sumber.\n"
        "7. Wajib kembalikan JSON murni dengan skema tetap:\n"
        '{"temuan": [{"paragraf_id": <int>, "teks_asli": <str>, "teks_saran": <str>, '
        '"kategori": <str>, "id_aturan": <str>, "rujukan": <str>, "penjelasan": <str>, '
        '"tingkat_yakin": "tinggi"|"sedang"|"rendah"}]}\n'
        'Jika tidak ada temuan yang meyakinkan, kembalikan {"temuan": []}.'
    )

    daftar_aturan_ringkas = [
        {
            "id": a["id"],
            "rujukan": a["rujukan"],
            "deskripsi": a["deskripsi"],
            "contoh_benar": a["contoh_benar"],
            "contoh_salah": a["contoh_salah"],
        }
        for a in aturan_relevan
    ]

    info_miring: list[str] = []
    if rentang_miring:
        for s, e in rentang_miring:
            potongan = teks[max(0, s) : min(len(teks), e)].strip()
            if potongan:
                info_miring.append(potongan)

    info_lindungi = [sp.teks for sp in (spans_terlindungi or []) if sp.jenis != "miring"]

    bagian_user = [
        f"paragraf_id: {paragraf_id}",
        f"TEKS PARAGRAF:\n{teks}",
    ]
    if info_miring:
        bagian_user.append(
            "TEKS SUDAH MIRING (hormati, jangan sarankan dimiringkan lagi): "
            + json.dumps(info_miring, ensure_ascii=False)
        )
    if info_lindungi:
        bagian_user.append(
            "BAGIAN TERLINDUNGI (jangan diubah): "
            + json.dumps(info_lindungi[:12], ensure_ascii=False)
        )
    bagian_user.append(
        "ATURAN RELEVAN YANG DIPERIKSA:\n"
        + json.dumps(daftar_aturan_ringkas, ensure_ascii=False, indent=2)
    )

    return system_prompt, "\n\n".join(bagian_user)


def _bersihkan_pagar_json(raw_text: str) -> str:
    """Buang pagar markdown ```json ... ``` bila model menyertakannya."""
    teks = raw_text.strip()
    m = re.match(r"^```(?:json)?\s*([\s\S]*?)\s*```$", teks, re.IGNORECASE)
    return m.group(1).strip() if m else teks


def _ambil_kalimat_sekitar(teks: str, start: int, end: int) -> str:
    if len(teks) <= 220:
        return teks
    kiri = max(teks.rfind(". ", 0, start), teks.rfind("? ", 0, start), teks.rfind("! ", 0, start))
    awal = 0 if kiri == -1 else kiri + 2
    kanan = [p for p in (teks.find(". ", end), teks.find("? ", end), teks.find("! ", end)) if p != -1]
    akhir = len(teks) if not kanan else min(kanan) + 1
    return teks[awal:akhir].strip()


def validasi_respons_llm(
    raw_text: str,
    paragraf_id: int,
    teks_paragraf: str,
    indeks_aturan: dict[str, dict[str, Any]],
    spans_terlindungi: list[SpanTerlindungi],
) -> list[Temuan]:
    """Validasi skema JSON respons LLM dan saring halusinasi atau span terlindungi."""
    bersih = _bersihkan_pagar_json(raw_text)
    try:
        parsed = json.loads(bersih)
    except ValueError as exc:
        raise ValueError(f"Respons LLM bukan JSON valid: {exc}") from exc

    if isinstance(parsed, dict):
        if "temuan" not in parsed or not isinstance(parsed["temuan"], list):
            raise ValueError("Objek JSON LLM harus memiliki kunci 'temuan' bertipe array.")
        items = parsed["temuan"]
    elif isinstance(parsed, list):
        items = parsed
    else:
        raise ValueError("Struktur JSON LLM harus berupa objek {'temuan': [...]} atau array.")

    hasil: list[Temuan] = []
    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"Item temuan ke-{idx + 1} bukan objek JSON.")
        kurang = _FIELD_WAJIB_LLM - set(item.keys())
        if kurang:
            raise ValueError(f"Item temuan ke-{idx + 1} kekurangan field wajib: {sorted(kurang)}")

        tingkat_yakin = str(item["tingkat_yakin"]).strip().lower()
        if tingkat_yakin not in _TINGKAT_YAKIN_SAH:
            raise ValueError(
                f"Nilai tingkat_yakin '{item['tingkat_yakin']}' tidak valid (harus tinggi/sedang/rendah)."
            )

        id_aturan = str(item["id_aturan"]).strip()
        if id_aturan not in indeks_aturan:
            # Aturan yang dikarang model diabaikan demi keterlacakan penuh
            continue

        teks_asli = str(item["teks_asli"])
        teks_saran = str(item["teks_saran"])
        if not teks_asli or teks_asli not in teks_paragraf:
            # Cegah halusinasi: teks_asli harus persis ada di paragraf
            continue

        start = teks_paragraf.index(teks_asli)
        end = start + len(teks_asli)

        if apakah_terlindungi(start, end, spans_terlindungi):
            continue

        info_aturan = indeks_aturan[id_aturan]
        rujukan = str(item["rujukan"]).strip() or info_aturan.get("rujukan", "")
        kategori = str(item["kategori"]).strip() or info_aturan.get("kelompok", "Kontekstual")
        penjelasan = str(item["penjelasan"]).strip()

        adalah_kalimat_efektif = id_aturan.startswith("EXT-E-") or "kalimat efektif" in kategori.lower()
        adalah_format_miring = id_aturan in _ATURAN_FORMAT_MIRING

        if adalah_kalimat_efektif:
            tingkat_keparahan = "saran"
            otomatis = False
        else:
            tingkat_keparahan = info_aturan.get("tingkat_keparahan", "peringatan")
            if tingkat_yakin == "rendah" or adalah_format_miring or not teks_saran or teks_saran == teks_asli:
                otomatis = False
            else:
                otomatis = tingkat_yakin == "tinggi"

        hasil.append(
            Temuan(
                paragraf_id=paragraf_id,
                kalimat_asli=_ambil_kalimat_sekitar(teks_paragraf, start, end),
                teks_asli=teks_asli,
                teks_saran=teks_saran,
                start=start,
                end=end,
                kategori=kategori,
                id_aturan=id_aturan,
                rujukan=rujukan,
                penjelasan=penjelasan,
                tingkat_keparahan=tingkat_keparahan,
                tingkat_yakin=tingkat_yakin,
                sumber_lapis="lapis_2",
                dapat_diterapkan_otomatis=otomatis,
            )
        )

    return hasil


def periksa_paragraf_lapis2(
    teks: str,
    provider: LLMProvider,
    paragraf_id: int = 1,
    kategori_dipilih: list[str] | None = None,
    rentang_miring: list[tuple[int, int]] | None = None,
    rentang_tambahan: list[tuple[int, int, str]] | None = None,
    aturan_dir: Path | None = None,
) -> tuple[list[Temuan], str | None]:
    """Periksa satu paragraf lewat LLM dengan validasi JSON dan coba ulang maksimal 1 kali."""
    if not teks or not teks.strip():
        return [], None

    aturan_relevan = muat_aturan_relevan(kategori_dipilih=kategori_dipilih, aturan_dir=aturan_dir)
    if not aturan_relevan:
        return [], None

    indeks_aturan = muat_indeks_aturan(str(aturan_dir) if aturan_dir else None)
    spans = cari_span_terlindungi(
        teks,
        rentang_miring=rentang_miring,
        rentang_tambahan=rentang_tambahan,
    )
    system_prompt, user_prompt = bangun_prompt_lapis2(
        teks=teks,
        paragraf_id=paragraf_id,
        aturan_relevan=aturan_relevan,
        rentang_miring=rentang_miring,
        spans_terlindungi=spans,
    )

    galat_terakhir = ""
    for percobaan in range(2):
        prompt_kirim = user_prompt
        if percobaan == 1:
            prompt_kirim = (
                f"{user_prompt}\n\n"
                f"PERHATIAN: Jawaban sebelumnya gagal divalidasi ({galat_terakhir}). "
                "Harap balas HANYA JSON valid sesuai skema {\"temuan\": [...]}."
            )
        try:
            raw = provider.panggil(system_prompt, prompt_kirim)
        except LLMError as exc:
            return [], f"Paragraf {paragraf_id} dilewati karena gangguan layanan LLM: {exc}"

        try:
            temuan = validasi_respons_llm(
                raw_text=raw,
                paragraf_id=paragraf_id,
                teks_paragraf=teks,
                indeks_aturan=indeks_aturan,
                spans_terlindungi=spans,
            )
            return temuan, None
        except ValueError as exc:
            galat_terakhir = str(exc)

    return [], (
        f"Paragraf {paragraf_id} dilewati karena keluaran LLM tidak sesuai format JSON "
        f"setelah 2 kali percobaan ({galat_terakhir})."
    )


def periksa_dokumen_lapis2(
    paragraf_list: list[str],
    provider: LLMProvider,
    kategori_dipilih: list[str] | None = None,
    lewati_daftar_pustaka: bool = True,
    rentang_miring_per_paragraf: dict[int, list[tuple[int, int]]] | None = None,
    rentang_tambahan_per_paragraf: dict[int, list[tuple[int, int, str]]] | None = None,
    temuan_lapis1: list[Temuan] | None = None,
    progress_callback: Callable[[int, int, str], None] | None = None,
    aturan_dir: Path | None = None,
) -> HasilLapis2:
    """Jalankan pemeriksaan Lapis 2 per paragraf dengan pemisahan keyakinan rendah & kalimat efektif."""
    indeks_dapus = deteksi_rentang_daftar_pustaka(paragraf_list) if lewati_daftar_pustaka else set()

    target_paragraf: list[tuple[int, str]] = []
    for idx, teks in enumerate(paragraf_list):
        if idx in indeks_dapus or not teks.strip():
            continue
        target_paragraf.append((idx + 1, teks))

    l1_per_paragraf: dict[int, list[tuple[int, int]]] = {}
    for t in temuan_lapis1 or []:
        l1_per_paragraf.setdefault(t.paragraf_id, []).append((t.start, t.end))

    hasil = HasilLapis2()
    total = len(target_paragraf)

    for urutan, (pid, teks) in enumerate(target_paragraf, start=1):
        if progress_callback:
            progress_callback(urutan - 1, total, f"Memeriksa paragraf {pid} ({urutan}/{total})...")

        miring = rentang_miring_per_paragraf.get(pid) if rentang_miring_per_paragraf else None
        tambahan = rentang_tambahan_per_paragraf.get(pid) if rentang_tambahan_per_paragraf else None

        temuan_p, pesan_lewati = periksa_paragraf_lapis2(
            teks=teks,
            provider=provider,
            paragraf_id=pid,
            kategori_dipilih=kategori_dipilih,
            rentang_miring=miring,
            rentang_tambahan=tambahan,
            aturan_dir=aturan_dir,
        )
        hasil.paragraf_diproses += 1

        if pesan_lewati:
            hasil.paragraf_dilewati.append({"paragraf_id": pid, "alasan": pesan_lewati})
            continue

        rentang_l1 = l1_per_paragraf.get(pid, [])
        for t in temuan_p:
            # Hindari duplikasi jika span sudah ditangani Lapis 1
            if any(t.start < e1 and t.end > s1 for s1, e1 in rentang_l1):
                continue
            if t.id_aturan.startswith("EXT-E-") or "kalimat efektif" in t.kategori.lower():
                hasil.saran_kalimat_efektif.append(t)
            elif t.tingkat_yakin == "rendah":
                hasil.temuan_yakin_rendah.append(t)
            else:
                hasil.temuan.append(t)

    if progress_callback:
        progress_callback(total, total, "Pemeriksaan Lapis 2 selesai.")

    return hasil
