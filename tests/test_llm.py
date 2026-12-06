"""Unit test mock untuk modul provider LLM dan pemeriksa kontekstual Lapis 2."""

from __future__ import annotations

import json
from unittest.mock import MagicMock

import pytest

from checker.llm import (
    KATEGORI_LAPIS2,
    bangun_prompt_lapis2,
    muat_aturan_relevan,
    periksa_dokumen_lapis2,
    periksa_paragraf_lapis2,
)
from checker.llm_provider import (
    GeminiProvider,
    LLMConfigError,
    LLMRateLimitError,
)
from checker.rules import periksa_paragraf_lapis1


class _MockProvider:
    """Provider tiruan untuk menguji alur Lapis 2 tanpa memanggil API sungguhan."""

    def __init__(self, balasan: list[str]) -> None:
        self.nama = "mock:test"
        self._balasan = list(balasan)
        self.panggilan: list[tuple[str, str]] = []

    def panggil(self, system_prompt: str, user_prompt: str) -> str:
        self.panggilan.append((system_prompt, user_prompt))
        if not self._balasan:
            return json.dumps({"temuan": []})
        return self._balasan.pop(0)


def test_muat_aturan_relevan_hanya_kategori_dipilih():
    aturan_tb = muat_aturan_relevan(["tanda_baca"])
    ids_tb = {a["id"] for a in aturan_tb}
    assert "EYD5-III-B-02" in ids_tb
    assert "EXT-E-01" not in ids_tb
    assert "EYD5-I-F-02" not in ids_tb
    assert all(a.get("id") and a.get("rujukan") for a in aturan_tb)


def test_prompt_menyertakan_aturan_dan_rentang_miring():
    teks = "Pendekatan machine learning dipakai dalam penelitian ini."
    idx_ml = teks.index("machine learning")
    aturan = muat_aturan_relevan(["huruf_miring"])
    sys_p, usr_p = bangun_prompt_lapis2(
        teks=teks,
        paragraf_id=3,
        aturan_relevan=aturan,
        rentang_miring=[(idx_ml, idx_ml + len("machine learning"))],
    )
    assert "EYD5-I-G-03" in usr_p
    assert "Bab I, Bagian G, Butir 3" in usr_p
    assert "machine learning" in usr_p
    assert "TEKS SUDAH MIRING" in usr_p
    assert "DILARANG" in sys_p


def test_validasi_json_sukses_dan_pemisahan_yakin_rendah_serta_kalimat_efektif():
    paragraf = (
        "Dalam penelitian ini membahas metode survei, tetapi sampelnya kecil. "
        "Dosen pengampu adalah Bapak Budi."
    )
    respons = json.dumps(
        {
            "temuan": [
                {
                    "paragraf_id": 1,
                    "teks_asli": "Dalam penelitian ini membahas metode survei",
                    "teks_saran": "Penelitian ini membahas metode survei",
                    "kategori": "Kalimat Efektif",
                    "id_aturan": "EXT-E-01",
                    "rujukan": "Tata bahasa baku",
                    "penjelasan": "Subjek kalimat terhalang kata depan 'Dalam'.",
                    "tingkat_yakin": "tinggi",
                },
                {
                    "paragraf_id": 1,
                    "teks_asli": "sampelnya kecil",
                    "teks_saran": "sampelnya terbatas",
                    "kategori": "Tanda Baca",
                    "id_aturan": "EYD5-III-B-02",
                    "rujukan": "Bab III, Bagian B, Butir 2 (hlm. 40)",
                    "penjelasan": "Contoh temuan ragu untuk uji pemisahan keyakinan rendah.",
                    "tingkat_yakin": "rendah",
                },
                {
                    "paragraf_id": 1,
                    "teks_asli": "Bapak Budi",
                    "teks_saran": "Bapak Budi",
                    "kategori": "Huruf Kapital",
                    "id_aturan": "EYD5-I-F-23",
                    "rujukan": "Bab I, Bagian F, Butir 23 (hlm. 13)",
                    "penjelasan": "Sapaan/acuan sudah kapital.",
                    "tingkat_yakin": "tinggi",
                },
            ]
        },
        ensure_ascii=False,
    )
    provider = _MockProvider([respons])
    hasil = periksa_dokumen_lapis2([paragraf], provider=provider)

    assert len(hasil.saran_kalimat_efektif) == 1
    assert hasil.saran_kalimat_efektif[0].dapat_diterapkan_otomatis is False
    assert hasil.saran_kalimat_efektif[0].tingkat_keparahan == "saran"

    assert len(hasil.temuan_yakin_rendah) == 1
    assert hasil.temuan_yakin_rendah[0].dapat_diterapkan_otomatis is False

    assert len(hasil.temuan) == 1
    # Tidak ada saran pengganti yang berbeda dari teks asli -> tidak diterapkan otomatis
    assert hasil.temuan[0].dapat_diterapkan_otomatis is False


def test_validasi_json_gagal_coba_ulang_sekali_lalu_berhasil():
    teks = "Saya ingin membeli buku tetapi uang belum cukup."
    respons_valid = json.dumps(
        {
            "temuan": [
                {
                    "paragraf_id": 1,
                    "teks_asli": "buku tetapi",
                    "teks_saran": "buku, tetapi",
                    "kategori": "Tanda Baca",
                    "id_aturan": "EYD5-III-B-02",
                    "rujukan": "Bab III, Bagian B, Butir 2 (hlm. 40)",
                    "penjelasan": "Gunakan tanda koma sebelum 'tetapi'.",
                    "tingkat_yakin": "tinggi",
                }
            ]
        }
    )
    provider = _MockProvider(["BUKAN JSON {", respons_valid])
    temuan, pesan = periksa_paragraf_lapis2(teks, provider=provider, paragraf_id=1)

    assert pesan is None
    assert len(provider.panggilan) == 2
    assert len(temuan) == 1
    assert temuan[0].teks_saran == "buku, tetapi"
    assert temuan[0].dapat_diterapkan_otomatis is True


def test_validasi_json_gagal_dua_kali_lewati_paragraf_dengan_pesan_jelas():
    teks = "Paragraf uji untuk kegagalan JSON berulang."
    provider = _MockProvider(["{rusak", '{"temuan": [{"kurang_field": 1}]}'])
    hasil = periksa_dokumen_lapis2([teks], provider=provider)

    assert len(provider.panggilan) == 2
    assert hasil.temuan == []
    assert len(hasil.paragraf_dilewati) == 1
    assert hasil.paragraf_dilewati[0]["paragraf_id"] == 1
    assert "dilewati" in hasil.paragraf_dilewati[0]["alasan"].lower()


def test_filter_halusinasi_dan_perlindungan_teks_pada_respons_llm():
    teks = 'Kata dia, "tetapi tidak jadi" di https://contoh.id dan istilah survey tetap ada.'
    idx_survey = teks.index("survey")
    respons = json.dumps(
        {
            "temuan": [
                {
                    "paragraf_id": 1,
                    "teks_asli": "tetapi tidak jadi",
                    "teks_saran": ", tetapi tidak jadi",
                    "kategori": "Tanda Baca",
                    "id_aturan": "EYD5-III-B-02",
                    "rujukan": "Bab III.B.2",
                    "penjelasan": "Di dalam kutipan langsung.",
                    "tingkat_yakin": "tinggi",
                },
                {
                    "paragraf_id": 1,
                    "teks_asli": "https://contoh.id",
                    "teks_saran": "https://contoh.co.id",
                    "kategori": "URL",
                    "id_aturan": "EYD5-I-G-01",
                    "rujukan": "Bab I.G.1",
                    "penjelasan": "URL tidak boleh diubah.",
                    "tingkat_yakin": "tinggi",
                },
                {
                    "paragraf_id": 1,
                    "teks_asli": "survey",
                    "teks_saran": "survei",
                    "kategori": "Huruf Miring",
                    "id_aturan": "EYD5-I-G-03",
                    "rujukan": "Bab I.G.3",
                    "penjelasan": "Sudah miring.",
                    "tingkat_yakin": "tinggi",
                },
                {
                    "paragraf_id": 1,
                    "teks_asli": "teks halusinasi yang tidak ada",
                    "teks_saran": "teks lain",
                    "kategori": "Tanda Baca",
                    "id_aturan": "EYD5-III-B-02",
                    "rujukan": "Bab III.B.2",
                    "penjelasan": "Tidak ada di paragraf.",
                    "tingkat_yakin": "tinggi",
                },
                {
                    "paragraf_id": 1,
                    "teks_asli": "tetap ada",
                    "teks_saran": "tetap berada",
                    "kategori": "Ngawur",
                    "id_aturan": "ATURAN-PALSU-999",
                    "rujukan": "Tidak ada",
                    "penjelasan": "Aturan palsu.",
                    "tingkat_yakin": "tinggi",
                },
            ]
        }
    )
    provider = _MockProvider([respons])
    temuan, pesan = periksa_paragraf_lapis2(
        teks,
        provider=provider,
        rentang_miring=[(idx_survey, idx_survey + len("survey"))],
    )
    assert pesan is None
    assert temuan == []


def test_deduplikasi_terhadap_temuan_lapis1():
    teks = "Membaca buku lebih baik dari pada bermain gim."
    l1 = periksa_paragraf_lapis1(teks, paragraf_id=1)
    assert any(t.teks_asli == "dari pada" for t in l1)

    respons = json.dumps(
        {
            "temuan": [
                {
                    "paragraf_id": 1,
                    "teks_asli": "dari pada",
                    "teks_saran": "daripada",
                    "kategori": "Penulisan Kata",
                    "id_aturan": "EYD5-II-D",
                    "rujukan": "Bab II.D",
                    "penjelasan": "Duplikat dari Lapis 1.",
                    "tingkat_yakin": "tinggi",
                }
            ]
        }
    )
    provider = _MockProvider([respons])
    hasil = periksa_dokumen_lapis2([teks], provider=provider, temuan_lapis1=l1)
    assert hasil.temuan == []


def test_gemini_provider_retry_backoff_429_dan_rate_limit():
    waktu = [0.0]
    tidur: list[float] = []

    def fake_sleep(detik: float) -> None:
        tidur.append(detik)
        waktu[0] += detik

    def fake_clock() -> float:
        return waktu[0]

    resp_429_a = MagicMock(status_code=429, headers={"Retry-After": "3"})
    resp_429_b = MagicMock(status_code=429, headers={})
    resp_ok_1 = MagicMock(status_code=200, headers={})
    resp_ok_1.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": '{"temuan": []}'}]}}]
    }
    resp_ok_2 = MagicMock(status_code=200, headers={})
    resp_ok_2.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": '{"temuan": []}'}]}}]
    }

    fake_session = MagicMock()
    fake_session.post.side_effect = [resp_429_a, resp_429_b, resp_ok_1, resp_ok_2]

    provider = GeminiProvider(
        api_key="kunci-uji-rahasia",
        model="gemini-2.5-flash",
        jeda_minimal_detik=4.0,
        maks_retry_http=3,
        backoff_awal_detik=2.0,
        session=fake_session,
        sleep_fn=fake_sleep,
        clock_fn=fake_clock,
    )

    out1 = provider.panggil("sys", "user1")
    out2 = provider.panggil("sys", "user2")

    assert out1 == '{"temuan": []}'
    assert out2 == '{"temuan": []}'
    # Retry-After=3.0 (+ 1.0s pelengkap jeda minimal 4.0s), lalu backoff 2.0*(2**1)=4.0,
    # lalu jeda rate limit 4.0s sebelum panggilan ke-2
    assert tidur == [3.0, 1.0, 4.0, 4.0]
    # Pastikan API key dikirim di header x-goog-api-key, bukan di URL
    panggilan_post = fake_session.post.call_args_list[0]
    assert "kunci-uji-rahasia" not in panggilan_post.args[0]
    assert panggilan_post.kwargs["headers"]["x-goog-api-key"] == "kunci-uji-rahasia"


def test_gemini_provider_retry_429_habis_lempar_rate_limit_error():
    fake_session = MagicMock()
    fake_session.post.return_value = MagicMock(status_code=429, headers={})
    provider = GeminiProvider(
        api_key="kunci-uji",
        maks_retry_http=1,
        backoff_awal_detik=0.1,
        session=fake_session,
        sleep_fn=lambda _: None,
    )
    with pytest.raises(LLMRateLimitError):
        provider.panggil("sys", "user")


def test_gemini_provider_tanpa_api_key_lempar_config_error(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    with pytest.raises(LLMConfigError):
        GeminiProvider(api_key="")


def test_progress_callback_dan_lewati_daftar_pustaka():
    paragraf = [
        "Kalimat pertama untuk diperiksa.",
        "Daftar Pustaka",
        "Badan Bahasa. 2022. EYD Edisi V.",
    ]
    provider = _MockProvider(['{"temuan": []}'])
    progres: list[tuple[int, int, str]] = []

    hasil = periksa_dokumen_lapis2(
        paragraf,
        provider=provider,
        lewati_daftar_pustaka=True,
        progress_callback=lambda s, t, p: progres.append((s, t, p)),
    )

    assert hasil.paragraf_diproses == 1
    assert len(provider.panggilan) == 1
    assert progres[0][0] == 0 and progres[0][1] == 1
    assert progres[-1][0] == 1 and progres[-1][1] == 1
    assert set(KATEGORI_LAPIS2.keys()) == {
        "kata_depan_imbuhan",
        "tanda_baca",
        "huruf_miring",
        "huruf_kapital",
        "kalimat_efektif",
    }
