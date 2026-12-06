"""Pengujian unit untuk helper antarmuka dan alur klik Streamlit app.py."""

from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from checker.llm import HasilLapis2
from checker.models import Temuan
from checker.ui_helpers import (
    bangun_baris_tabel,
    cek_status_env_gemini,
    ekstrak_kata_untuk_kbbi,
    indeks_layak_terima_yakin_tinggi,
    kelompokkan_temuan,
    pecah_paragraf_teks,
    saring_indeks_temuan,
    terapkan_perbaikan_teks_polos,
)

_APP_PATH = Path(__file__).resolve().parent.parent / "app.py"


def _buat_temuan(
    *,
    paragraf_id: int = 1,
    teks_asli: str = "analisa",
    teks_saran: str = "analisis",
    start: int = 0,
    end: int = 7,
    kategori: str = "Tata Bahasa & Kebakuan",
    id_aturan: str = "EXT-E-06",
    tingkat_keparahan: str = "saran",
    tingkat_yakin: str = "tinggi",
    sumber_lapis: str = "lapis_1",
    dapat_diterapkan_otomatis: bool = True,
) -> Temuan:
    return Temuan(
        paragraf_id=paragraf_id,
        kalimat_asli="Kalimat contoh pengujian.",
        teks_asli=teks_asli,
        teks_saran=teks_saran,
        start=start,
        end=end,
        kategori=kategori,
        id_aturan=id_aturan,
        rujukan="Rujukan uji",
        penjelasan="Penjelasan uji",
        tingkat_keparahan=tingkat_keparahan,
        tingkat_yakin=tingkat_yakin,
        sumber_lapis=sumber_lapis,
        dapat_diterapkan_otomatis=dapat_diterapkan_otomatis,
    )


def test_pecah_paragraf_teks_mengabaikan_baris_kosong() -> None:
    hasil = pecah_paragraf_teks("\nParagraf satu.\n\n  \nParagraf dua.\n")
    assert hasil == ["Paragraf satu.", "Paragraf dua."]


def test_kelompokkan_dan_saring_yakin_tinggi_ketat() -> None:
    t_l1_baku = _buat_temuan(id_aturan="EXT-E-06", tingkat_yakin="tinggi", dapat_diterapkan_otomatis=True)
    t_l1_cek = _buat_temuan(
        teks_asli="blabla",
        teks_saran="",
        id_aturan="KAMUS-CEK-01",
        tingkat_keparahan="perlu_dicek",
        tingkat_yakin="rendah",
        sumber_lapis="kamus_cek",
        dapat_diterapkan_otomatis=False,
    )
    t_l2_tinggi = _buat_temuan(
        teks_asli="dimana",
        teks_saran="di mana",
        id_aturan="EYD5-II-D",
        tingkat_keparahan="kesalahan",
        tingkat_yakin="tinggi",
        sumber_lapis="lapis_2",
        dapat_diterapkan_otomatis=True,
    )
    t_l2_rendah = _buat_temuan(
        teks_asli="aktif",
        teks_saran="aktiv",
        id_aturan="EYD5-IV-00",
        tingkat_keparahan="peringatan",
        tingkat_yakin="rendah",
        sumber_lapis="lapis_2",
        dapat_diterapkan_otomatis=False,
    )
    t_l2_efektif = _buat_temuan(
        teks_asli="adalah merupakan",
        teks_saran="merupakan",
        id_aturan="EXT-E-02",
        kategori="Kalimat Efektif",
        tingkat_keparahan="saran",
        tingkat_yakin="tinggi",
        sumber_lapis="lapis_2",
        dapat_diterapkan_otomatis=False,
    )

    hasil_l2 = HasilLapis2(
        temuan=[t_l2_tinggi],
        temuan_yakin_rendah=[t_l2_rendah],
        saran_kalimat_efektif=[t_l2_efektif],
    )
    kelompok = kelompokkan_temuan([t_l1_baku, t_l1_cek], hasil_l2)

    assert len(kelompok["semua_temuan"]) == 5
    assert kelompok["indeks_utama"] == [0, 2]
    assert kelompok["indeks_perlu_dicek"] == [1]
    assert kelompok["indeks_rendah"] == [3]
    assert kelompok["indeks_efektif"] == [4]

    layak = indeks_layak_terima_yakin_tinggi(kelompok["semua_temuan"], kelompok["indeks_utama"])
    assert layak == [0, 2]

    status_map = {0: "diterima", 1: "menunggu", 2: "ditolak", 3: "menunggu", 4: "menunggu"}
    assert saring_indeks_temuan([0, 2], kelompok["semua_temuan"], status_map, status_dipilih=["diterima"]) == [0]
    baris = bangun_baris_tabel([0], kelompok["semua_temuan"], status_map)
    assert baris[0]["Status"] == "diterima"
    assert baris[0]["No. Paragraf"] == 1


def test_ekstrak_kata_untuk_kbbi_dan_terapkan_teks_polos() -> None:
    assert ekstrak_kata_untuk_kbbi("  \"analisa,\" ") == "analisa"
    assert ekstrak_kata_untuk_kbbi("di jual") == "jual"

    paragraf = ["Analisa  resiko di lakukan."]
    t1 = _buat_temuan(teks_asli="Analisa", teks_saran="Analisis", start=0, end=7)
    t2 = _buat_temuan(teks_asli="  ", teks_saran=" ", start=7, end=9, id_aturan="TIPO-SPASI-01")
    t3 = _buat_temuan(teks_asli="resiko", teks_saran="risiko", start=9, end=15)
    t4 = _buat_temuan(teks_asli="di lakukan", teks_saran="dilakukan", start=16, end=26)

    teks_baru, diterapkan, dilewati = terapkan_perbaikan_teks_polos(paragraf, [t1, t2, t3, t4])
    assert diterapkan == 4
    assert dilewati == 0
    assert teks_baru == "Analisis risiko dilakukan."


def test_cek_status_env_gemini_mendeteksi_placeholder(monkeypatch) -> None:
    monkeypatch.setattr("checker.ui_helpers.load_dotenv", lambda *a, **kw: False)
    monkeypatch.setenv("GEMINI_API_KEY", "isi_api_key_gemini_anda_di_sini")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-2.5-flash")
    siap, model = cek_status_env_gemini()
    assert siap is False
    assert model == "gemini-2.5-flash"

    monkeypatch.setenv("GEMINI_API_KEY", "AIzaSyContohValidTesting123")
    siap2, _ = cek_status_env_gemini()
    assert siap2 is True


def test_apptest_muat_awal_dan_validasi_teks_kosong() -> None:
    at = AppTest.from_file(str(_APP_PATH), default_timeout=15).run()
    assert not at.exception
    assert len(at.sidebar.toggle) >= 3
    assert at.sidebar.toggle(key="mode_offline").value is True
    assert at.sidebar.toggle(key="lewati_dapus").value is True

    # Klik Periksa teks saat kosong harus memunculkan pesan galat yang jelas
    at.button(key="btn_periksa_teks").click().run()
    assert not at.exception
    assert len(at.error) >= 1
    assert "kosong" in at.error[0].value.lower()


def test_apptest_periksa_teks_terima_semua_tolak_dan_kbbi(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("checker.kbbi._DEFAULT_CACHE_PATH", tmp_path / "kbbi_cache.json")

    at = AppTest.from_file(str(_APP_PATH), default_timeout=20).run()
    assert not at.exception

    # Isi teks bermasalah (termasuk kutipan terlindungi agar terbukti aman)
    at.text_area(key="input_teks").set_value(
        'Penelitian analisa resiko ini perlu di periksa ulang  dan 80 %. '
        'Kutipan "analisa resiko" tetap dijaga.'
    ).run()
    at.button(key="btn_periksa_teks").click().run()
    assert not at.exception
    assert len(at.error) == 0

    hasil = at.session_state["hasil_cek"]
    assert hasil is not None
    assert len(hasil["indeks_utama"]) >= 4

    # Klik Terima semua yang yakin tinggi
    at.button(key="btn_terima_semua_tinggi").click().run()
    assert not at.exception
    status_map = at.session_state["status_temuan"]
    assert any(v == "diterima" for v in status_map.values())

    # Tolak temuan pertama lalu periksa tombol Cek di KBBI pada temuan pertama
    first_idx = hasil["indeks_utama"][0]
    at.button(key=f"tolak_{first_idx}").click().run()
    assert not at.exception
    assert at.session_state["status_temuan"][first_idx] == "ditolak"

    at.button(key=f"kbbi_{first_idx}").click().run()
    assert not at.exception
    kbbi_hasil = at.session_state["kbbi_aktif_hasil"]
    assert kbbi_hasil is not None
    assert "kbbi.kemendikdasmen.go.id/entri/" in kbbi_hasil.tautan_kbbi


def test_apptest_mode_online_tanpa_api_key_fallback_lapis1(monkeypatch) -> None:
    monkeypatch.setattr("checker.ui_helpers.load_dotenv", lambda *a, **kw: False)
    monkeypatch.setattr("checker.llm_provider.load_dotenv", lambda *a, **kw: False)
    monkeypatch.setenv("GEMINI_API_KEY", "")

    at = AppTest.from_file(str(_APP_PATH), default_timeout=15).run()
    at.sidebar.toggle(key="mode_offline").set_value(False).run()
    assert not at.exception

    at.text_area(key="input_teks").set_value("Penelitian ini memakai analisa awal.").run()
    at.button(key="btn_periksa_teks").click().run()
    assert not at.exception
    # Menampilkan error konfigurasi API key yang jelas sambil tetap menyimpan temuan Lapis 1
    assert len(at.error) >= 1
    assert "GEMINI_API_KEY" in at.error[0].value
    hasil = at.session_state["hasil_cek"]
    assert hasil is not None
    assert len(hasil["indeks_utama"]) >= 1
