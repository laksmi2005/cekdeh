"""Unit test untuk mesin pemeriksa Lapis 1 dan kamus lokal Cekdeh."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from checker.rules import (
    muat_kamus_baku,
    muat_kata_dasar,
    periksa_dokumen_lapis1,
    periksa_paragraf_lapis1,
)

_ROOT = Path(__file__).resolve().parent.parent
_DATA_UJI_PATH = _ROOT / "tests" / "data_uji_lapis1.json"

with _DATA_UJI_PATH.open("r", encoding="utf-8") as _f:
    _KASUS_UJI = json.load(_f)["kasus"]


def test_jumlah_kasus_uji_minimal_80():
    assert len(_KASUS_UJI) >= 80


@pytest.mark.parametrize("kasus", _KASUS_UJI, ids=[k["id"] for k in _KASUS_UJI])
def test_benchmark_lapis1(kasus: dict):
    temuan = periksa_paragraf_lapis1(kasus["teks"])
    id_terdeteksi = {t.id_aturan for t in temuan}

    if kasus["harus_terdeteksi"]:
        assert len(temuan) >= 1, f"{kasus['id']} tidak terdeteksi: {kasus['teks']}"
        for id_harapan in kasus["aturan_diharapkan"]:
            assert id_harapan in id_terdeteksi, (
                f"{kasus['id']} gagal mendeteksi {id_harapan}; dapat {id_terdeteksi}"
            )
    else:
        assert temuan == [], (
            f"{kasus['id']} memicu false positive: {[(t.id_aturan, t.teks_asli, t.teks_saran) for t in temuan]}"
        )


def test_kamus_baku_minimal_300_dan_tanpa_homonim_berbahaya():
    kamus = muat_kamus_baku()
    assert len(kamus) >= 300

    homonim_terlarang = {
        "masa", "rubah", "sarat", "gajih", "syah", "bis", "sate",
        "mengkaji", "tahu", "kali", "bisa", "bukan", "sah",
        "mentransfer", "mengklaim", "mengkritik",
    }
    for tidak_baku, info in kamus.items():
        assert tidak_baku == tidak_baku.lower()
        assert tidak_baku != info["baku"].lower(), f"Entri identik: {tidak_baku}"
        assert tidak_baku not in homonim_terlarang, f"Homonim terlarang masuk kamus: {tidak_baku}"


def test_kata_dasar_termuat_cukup_banyak():
    kata_dasar = muat_kata_dasar()
    assert len(kata_dasar) >= 1000
    for contoh in ("aktivitas", "risiko", "analisis", "apotek", "silakan", "sistem"):
        assert contoh in kata_dasar


def test_pelestarian_kapitalisasi_dan_klitik():
    temuan = periksa_paragraf_lapis1("Aktifitasnya dan resikonya perlu ditinjau.")
    pasangan = {(t.teks_asli, t.teks_saran) for t in temuan}
    assert ("Aktifitasnya", "Aktivitasnya") in pasangan
    assert ("resikonya", "risikonya") in pasangan


def test_kata_tak_dikenal_bukan_kesalahan():
    teks = "Metode xyloquant digunakan untuk menguji sampel."
    temuan_bawaan = periksa_paragraf_lapis1(teks, sertakan_perlu_dicek=False)
    assert temuan_bawaan == []

    temuan_cek = periksa_paragraf_lapis1(teks, sertakan_perlu_dicek=True)
    assert len(temuan_cek) == 1
    assert temuan_cek[0].teks_asli == "xyloquant"
    assert temuan_cek[0].tingkat_keparahan == "perlu_dicek"
    assert temuan_cek[0].dapat_diterapkan_otomatis is False


def test_periksa_dokumen_lewati_daftar_pustaka_secara_bawaan():
    paragraf = [
        "Aktifitas penelitian berjalan lancar.",
        "Daftar Pustaka",
        "Nama Penulis. 2020. Analisa Resiko Apotik.",
    ]
    temuan_skip = periksa_dokumen_lapis1(paragraf, lewati_daftar_pustaka=True)
    assert {t.paragraf_id for t in temuan_skip} == {1}

    temuan_semua = periksa_dokumen_lapis1(paragraf, lewati_daftar_pustaka=False)
    assert {t.paragraf_id for t in temuan_semua} == {1, 3}


def test_rentang_miring_melindungi_istilah_asing():
    teks = "Istilah survey dan voucher ditulis miring."
    miring = [
        (teks.index("survey"), teks.index("survey") + len("survey")),
        (teks.index("voucher"), teks.index("voucher") + len("voucher")),
    ]
    temuan = periksa_paragraf_lapis1(teks, rentang_miring=miring)
    assert temuan == []
