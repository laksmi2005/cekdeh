"""Unit test untuk modul perlindungan teks checker/protect.py."""

from checker.protect import (
    apakah_terlindungi,
    cari_span_terlindungi,
    deteksi_rentang_daftar_pustaka,
)


def test_lindungi_kutipan_lurus_dan_lengkung():
    teks = 'Kata dia, "aktifitas di apotik" dan “analisa resiko” tidak diubah.'
    spans = cari_span_terlindungi(teks)
    kutipan = [sp for sp in spans if sp.jenis == "kutipan"]
    assert len(kutipan) == 2
    idx_aktifitas = teks.index("aktifitas")
    idx_analisa = teks.index("analisa")
    assert apakah_terlindungi(idx_aktifitas, idx_aktifitas + 9, spans)
    assert apakah_terlindungi(idx_analisa, idx_analisa + 7, spans)


def test_kutipan_tidak_berpasangan_tidak_melindungi_seluruh_paragraf():
    teks = 'Kalimat dengan "tanda petik terbuka saja sehingga aktifitas tetap diperiksa.'
    spans = cari_span_terlindungi(teks)
    idx_aktifitas = teks.index("aktifitas")
    assert not apakah_terlindungi(idx_aktifitas, idx_aktifitas + 9, spans)


def test_lindungi_url_dan_email():
    teks = "Cek https://kbbi.kemendikdasmen.go.id/entri/aktifitas atau kirim ke admin@kampus.ac.id."
    spans = cari_span_terlindungi(teks)
    idx_url = teks.index("https://")
    idx_email = teks.index("admin@")
    assert apakah_terlindungi(idx_url, idx_url + 20, spans)
    assert apakah_terlindungi(idx_email, idx_email + 15, spans)
    # Titik di akhir kalimat setelah email tidak ikut terlindungi
    assert not apakah_terlindungi(len(teks) - 1, len(teks), spans)


def test_lindungi_sitasi_apa_dan_ieee():
    teks = "Sesuai kajian terdahulu (Badan Bahasa, 2022, hlm. 15; Moeliono, 1985) serta [1, 2]."
    spans = cari_span_terlindungi(teks)
    sitasi = [sp for sp in spans if sp.jenis == "sitasi"]
    assert len(sitasi) == 2
    assert "(Badan Bahasa, 2022, hlm. 15; Moeliono, 1985)" in sitasi[0].teks
    assert sitasi[1].teks == "[1, 2]"


def test_lindungi_kode_dan_rumus_bukan_mata_uang():
    teks = "Harga US$3,50 dan `aktifitas_kode` serta rumus $a^2 + b^2 = c^2$ diuji."
    spans = cari_span_terlindungi(teks)
    jenis_set = {sp.jenis for sp in spans}
    assert "kode" in jenis_set
    assert "rumus" in jenis_set
    # US$3,50 tidak boleh dianggap rumus
    idx_us = teks.index("US$3,50")
    assert not apakah_terlindungi(idx_us, idx_us + 7, spans)


def test_lindungi_rentang_miring_dari_docx():
    teks = "Pendekatan machine learning digunakan untuk analisis."
    idx_ml = teks.index("machine learning")
    spans = cari_span_terlindungi(teks, rentang_miring=[(idx_ml, idx_ml + len("machine learning"))])
    assert apakah_terlindungi(idx_ml + 2, idx_ml + 7, spans)
    assert not apakah_terlindungi(teks.index("analisis"), len(teks), spans)


def test_deteksi_rentang_daftar_pustaka():
    paragraf = [
        "BAB I PENDAHULUAN",
        "Isi pendahuluan.",
        "Daftar Pustaka",
        "Badan Bahasa. 2022. EYD Edisi V.",
        "Moeliono, A. 1985. Santun Bahasa.",
        "Lampiran A",
        "Isi lampiran tetap diperiksa.",
    ]
    dapus = deteksi_rentang_daftar_pustaka(paragraf)
    assert dapus == {2, 3, 4}
