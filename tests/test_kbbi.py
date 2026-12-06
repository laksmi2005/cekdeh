"""Unit test offline untuk modul checker/kbbi.py."""

from __future__ import annotations

from pathlib import Path

from checker.kbbi import (
    ALASAN_MODE_TAUTAN,
    KBBI_BASE_URL,
    PembatasLajuKBBI,
    apakah_diizinkan_robots,
    buat_tautan_kbbi,
    cek_kata_kbbi,
    simpan_hasil_manual_kbbi,
)

_ROBOTS_KBBI_RESMI = """
User-Agent: python-requests
Disallow: /
Crawl-delay: 100000

User-Agent: *bot
Disallow: /
Crawl-delay: 100000

User-Agent: *bot*
Disallow: /
Crawl-delay: 100000
"""


def test_buat_tautan_kbbi_normalisasi_dan_url_encode():
    assert buat_tautan_kbbi("  Aktifitas, ") == "https://kbbi.kemendikdasmen.go.id/entri/aktifitas"
    assert buat_tautan_kbbi("tanggung jawab") == "https://kbbi.kemendikdasmen.go.id/entri/tanggung%20jawab"
    assert buat_tautan_kbbi("") == KBBI_BASE_URL


def test_apakah_diizinkan_robots_menolak_python_requests_dan_bot():
    izin_req, alasan_req = apakah_diizinkan_robots(_ROBOTS_KBBI_RESMI, "python-requests/2.32.0")
    assert izin_req is False
    assert "Disallow: /" in alasan_req

    izin_bot, _ = apakah_diizinkan_robots(_ROBOTS_KBBI_RESMI, "CekdehBot/1.0")
    assert izin_bot is False

    izin_biasa, _ = apakah_diizinkan_robots(_ROBOTS_KBBI_RESMI, "Mozilla/5.0")
    assert izin_biasa is True


def test_cek_kata_kbbi_tidak_baku_dari_kamus_lokal(tmp_path: Path):
    hasil = cek_kata_kbbi("Aktifitas,", cache_path=tmp_path / "kbbi_cache.json")
    assert hasil.kata == "aktifitas"
    assert hasil.status_lokal == "tidak_baku_lokal"
    assert hasil.saran_baku == "aktivitas"
    assert hasil.mode_daring == "tautan_browser_saja"
    assert hasil.alasan_mode == ALASAN_MODE_TAUTAN
    assert hasil.tautan_kbbi == "https://kbbi.kemendikdasmen.go.id/entri/aktifitas"
    assert hasil.dari_cache is False


def test_cek_kata_kbbi_baku_dari_kamus_dasar(tmp_path: Path):
    hasil = cek_kata_kbbi("aktivitas", cache_path=tmp_path / "kbbi_cache.json")
    assert hasil.status_lokal == "baku_lokal"
    assert hasil.saran_baku == "aktivitas"
    assert hasil.mode_daring == "tautan_browser_saja"


def test_cek_kata_kbbi_belum_di_kamus_dan_cache_lokal(tmp_path: Path):
    cache_file = tmp_path / "kbbi_cache.json"
    pertama = cek_kata_kbbi("xyloquant", cache_path=cache_file)
    assert pertama.status_lokal == "belum_di_kamus"
    assert pertama.saran_baku is None
    assert pertama.dari_cache is False
    assert cache_file.exists()

    kedua = cek_kata_kbbi("xyloquant", cache_path=cache_file)
    assert kedua.status_lokal == "belum_di_kamus"
    assert kedua.dari_cache is True


def test_simpan_hasil_manual_kbbi_tersimpan_di_cache(tmp_path: Path):
    cache_file = tmp_path / "kbbi_cache.json"
    simpan_hasil_manual_kbbi(
        "xyloquant",
        status="terverifikasi_manual",
        saran_baku="xilokuant",
        catatan="Dicek manual di KBBI Daring.",
        cache_path=cache_file,
    )
    hasil = cek_kata_kbbi("xyloquant", cache_path=cache_file)
    assert hasil.dari_cache is True
    assert hasil.status_lokal == "terverifikasi_manual"
    assert hasil.saran_baku == "xilokuant"
    assert "Dicek manual" in hasil.catatan


def test_pembatas_laju_kbbi_maks_1_per_2_detik():
    waktu = [10.0]
    tidur: list[float] = []

    def fake_sleep(detik: float) -> None:
        tidur.append(detik)
        waktu[0] += detik

    pembatas = PembatasLajuKBBI(
        jeda_minimal_detik=0.5,  # tetap dipaksa minimal 2.0 detik
        sleep_fn=fake_sleep,
        clock_fn=lambda: waktu[0],
    )
    assert pembatas.jeda_minimal_detik == 2.0
    assert pembatas.tunggu() == 0.0
    waktu[0] += 0.3
    d2 = pembatas.tunggu()
    assert abs(d2 - 1.7) < 1e-6
    assert len(tidur) == 1
