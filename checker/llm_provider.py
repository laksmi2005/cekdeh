"""Modul provider LLM terpisah untuk Cekdeh (default: Gemini API lewat .env)."""

from __future__ import annotations

import os
import time
from typing import Any, Callable, Protocol, runtime_checkable

import requests
from dotenv import load_dotenv

_GEMINI_ENDPOINT_TEMPLATE = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)


class LLMError(Exception):
    """Kesalahan dasar saat berkomunikasi dengan layanan LLM."""


class LLMConfigError(LLMError):
    """Konfigurasi provider LLM tidak lengkap atau tidak valid (mis. API key kosong)."""


class LLMRateLimitError(LLMError):
    """Batas laju (HTTP 429) terlampaui setelah beberapa kali percobaan ulang."""


class LLMRequestError(LLMError):
    """Permintaan ke layanan LLM gagal atau respons tidak dapat diproses."""


@runtime_checkable
class LLMProvider(Protocol):
    """Antarmuka standar bagi semua penyedia model LLM di Cekdeh."""

    nama: str

    def panggil(self, system_prompt: str, user_prompt: str) -> str:
        """Kirim prompt sistem dan pengguna lalu kembalikan teks respons mentah."""


class GeminiProvider:
    """Implementasi provider Gemini API dengan batas laju dan backoff 429."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        jeda_minimal_detik: float = 4.2,
        maks_retry_http: int = 3,
        backoff_awal_detik: float = 2.0,
        timeout_detik: float = 60.0,
        session: Any | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        load_dotenv()
        self.api_key = (api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")).strip()
        self.model = (
            model if model is not None else os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
        ).strip() or "gemini-2.5-flash"

        if not self.api_key or self.api_key == "isi_api_key_gemini_anda_di_sini":
            raise LLMConfigError(
                "GEMINI_API_KEY belum diisi. Salin .env.example menjadi .env lalu isi API key Gemini Anda."
            )

        self.nama = f"gemini:{self.model}"
        self.jeda_minimal_detik = max(0.0, jeda_minimal_detik)
        self.maks_retry_http = max(0, maks_retry_http)
        self.backoff_awal_detik = max(0.1, backoff_awal_detik)
        self.timeout_detik = timeout_detik
        self._session = session or requests.Session()
        self._sleep = sleep_fn
        self._clock = clock_fn
        self._waktu_terakhir: float | None = None

    def _tunggu_batas_laju(self) -> None:
        """Jaga jarak minimal antarpermintaan agar tidak melampaui kuota gratis."""
        if self._waktu_terakhir is not None and self.jeda_minimal_detik > 0:
            selisih = self._clock() - self._waktu_terakhir
            sisa = self.jeda_minimal_detik - selisih
            if sisa > 0:
                self._sleep(sisa)

    @staticmethod
    def _ekstrak_teks(data: dict[str, Any]) -> str:
        """Ambil teks kandidat pertama dari respons JSON Gemini API."""
        kandidat = data.get("candidates")
        if not isinstance(kandidat, list) or not kandidat:
            umpan_balik = data.get("promptFeedback", {})
            alasan = umpan_balik.get("blockReason", "tidak ada kandidat jawaban")
            raise LLMRequestError(f"Gemini tidak mengembalikan jawaban ({alasan}).")

        konten = kandidat[0].get("content", {})
        bagian = konten.get("parts", [])
        teks_list = [p.get("text", "") for p in bagian if isinstance(p, dict) and p.get("text")]
        if not teks_list:
            raise LLMRequestError("Respons Gemini kosong (bagian teks tidak ditemukan).")
        return "".join(teks_list)

    def panggil(self, system_prompt: str, user_prompt: str) -> str:
        """Panggil Gemini generateContent dengan header x-goog-api-key dan retry backoff 429."""
        url = _GEMINI_ENDPOINT_TEMPLATE.format(model=self.model)
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,
        }
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }

        for percobaan in range(self.maks_retry_http + 1):
            self._tunggu_batas_laju()
            try:
                resp = self._session.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=self.timeout_detik,
                )
                self._waktu_terakhir = self._clock()
            except requests.RequestException as exc:
                if percobaan < self.maks_retry_http:
                    jeda = self.backoff_awal_detik * (2 ** percobaan)
                    self._sleep(jeda)
                    continue
                raise LLMRequestError(f"Gagal menghubungi Gemini API: {exc}") from exc

            if resp.status_code == 200:
                try:
                    data = resp.json()
                except ValueError as exc:
                    raise LLMRequestError("Respons Gemini API bukan JSON yang valid.") from exc
                return self._ekstrak_teks(data)

            if resp.status_code in (429, 500, 503):
                if percobaan < self.maks_retry_http:
                    retry_after = resp.headers.get("Retry-After") if hasattr(resp, "headers") else None
                    if retry_after and str(retry_after).strip().isdigit():
                        jeda = float(str(retry_after).strip())
                    else:
                        jeda = self.backoff_awal_detik * (2 ** percobaan)
                    self._sleep(jeda)
                    continue
                if resp.status_code == 429:
                    raise LLMRateLimitError(
                        "Kuota laju Gemini API (HTTP 429) terlampaui setelah beberapa kali coba ulang."
                    )
                raise LLMRequestError(
                    f"Layanan Gemini API mengalami gangguan sementara (HTTP {resp.status_code})."
                )

            pesan = ""
            try:
                err_json = resp.json()
                pesan = err_json.get("error", {}).get("message", "")
            except ValueError:
                pesan = getattr(resp, "text", "")[:200]
            raise LLMRequestError(f"Kesalahan Gemini API (HTTP {resp.status_code}): {pesan}")

        raise LLMRateLimitError("Permintaan ke Gemini API gagal setelah semua percobaan.")


def buat_provider_default(**kwargs: Any) -> GeminiProvider:
    """Buat instance provider default (GeminiProvider) dari konfigurasi .env."""
    return GeminiProvider(**kwargs)
