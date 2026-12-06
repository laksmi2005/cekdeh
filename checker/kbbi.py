"""Modul pengecekan KBBI per kata yang menghormati robots.txt dan ketentuan situs."""

from __future__ import annotations

import fnmatch
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable
from urllib.parse import quote

from checker.rules import muat_kamus_baku, muat_kata_dasar

_ROOT_DIR = Path(__file__).resolve().parent.parent
_DEFAULT_CACHE_PATH = _ROOT_DIR / "data" / "cache" / "kbbi_cache.json"

KBBI_BASE_URL = "https://kbbi.kemendikdasmen.go.id"
KBBI_ENTRI_URL_TEMPLATE = "https://kbbi.kemendikdasmen.go.id/entri/{kata}"
USER_AGENT_CEKDEH = "Cekdeh/1.0 (Pemeriksa Ejaan Mahasiswa; lokal)"
JEDA_MINIMAL_DETIK = 2.0

ALASAN_MODE_TAUTAN = (
    "Berdasarkan robots.txt resmi https://kbbi.kemendikdasmen.go.id/robots.txt "
    "(User-Agent: python-requests -> Disallow: / dengan Crawl-delay: 100000, serta pemblokiran *bot*) "
    "dan ketentuan hak cipta Badan Pengembangan dan Pembinaan Bahasa, Cekdeh tidak melakukan "
    "pengambilan halaman otomatis ke KBBI Daring. Sebagai gantinya, Cekdeh memeriksa kamus & cache lokal "
    "serta menyediakan tombol tautan langsung untuk membuka entri KBBI di browser Anda."
)

_STATUS_MANUAL_SAH = {"baku_lokal", "tidak_baku_lokal", "terverifikasi_manual"}


@dataclass
class HasilCekKBBI:
    """Hasil pemeriksaan satu kata terhadap kamus lokal, cache, dan tautan KBBI Daring."""

    kata: str
    tautan_kbbi: str
    status_lokal: str  # "baku_lokal" | "tidak_baku_lokal" | "belum_di_kamus" | "terverifikasi_manual"
    saran_baku: str | None
    rujukan_lokal: str
    mode_daring: str  # "tautan_browser_saja"
    alasan_mode: str
    dari_cache: bool
    catatan: str = ""


def normalisasi_kata_kbbi(kata: str) -> str:
    """Bersihkan spasi tepi dan tanda baca di sekitar kata lalu ubah ke huruf kecil."""
    return kata.strip().strip(".,;:!?\"'()[]{}“”‘’").strip().lower()


def buat_tautan_kbbi(kata: str) -> str:
    """Bangun tautan pencarian KBBI Daring yang siap dibuka di browser."""
    bersih = normalisasi_kata_kbbi(kata)
    if not bersih:
        return KBBI_BASE_URL
    return KBBI_ENTRI_URL_TEMPLATE.format(kata=quote(bersih, safe=""))


def apakah_diizinkan_robots(
    robots_text: str,
    user_agent: str,
    path: str = "/entri/",
) -> tuple[bool, str]:
    """Periksa apakah user_agent diizinkan mengakses path berdasarkan isi robots.txt."""
    ua_low = user_agent.strip().lower()
    path_norm = path if path.startswith("/") else f"/{path}"

    grup: list[tuple[list[str], list[tuple[str, str]]]] = []
    agents_aktif: list[str] = []
    aturan_aktif: list[tuple[str, str]] = []
    sudah_lihat_aturan = False

    for baris_mentah in robots_text.splitlines():
        baris = baris_mentah.split("#", 1)[0].strip()
        if not baris or ":" not in baris:
            continue
        kunci, nilai = baris.split(":", 1)
        kunci_low = kunci.strip().lower()
        nilai_bersih = nilai.strip()

        if kunci_low == "user-agent":
            if sudah_lihat_aturan and agents_aktif:
                grup.append((agents_aktif, aturan_aktif))
                agents_aktif = []
                aturan_aktif = []
                sudah_lihat_aturan = False
            agents_aktif.append(nilai_bersih.lower())
        elif kunci_low in ("disallow", "allow"):
            sudah_lihat_aturan = True
            aturan_aktif.append((kunci_low, nilai_bersih))

    if agents_aktif:
        grup.append((agents_aktif, aturan_aktif))

    def _cocok_agent(pola_agent: str) -> bool:
        if pola_agent == "*":
            return True
        if "*" in pola_agent:
            return fnmatch.fnmatch(ua_low, pola_agent)
        return pola_agent in ua_low

    aturan_cocok: list[tuple[str, str]] = []
    for daftar_ua, daftar_aturan in grup:
        if any(_cocok_agent(pola) for pola in daftar_ua):
            aturan_cocok.extend(daftar_aturan)

    terpanjang_match: tuple[int, str, str] | None = None
    for tipe, pola_path in aturan_cocok:
        if not pola_path:
            continue
        if path_norm.startswith(pola_path) or fnmatch.fnmatch(path_norm, pola_path):
            kandidat = (len(pola_path), tipe, pola_path)
            if terpanjang_match is None or (kandidat[0], 1 if tipe == "allow" else 0) > (
                terpanjang_match[0],
                1 if terpanjang_match[1] == "allow" else 0,
            ):
                terpanjang_match = kandidat

    if terpanjang_match and terpanjang_match[1] == "disallow":
        return (
            False,
            f"Dilarang oleh robots.txt untuk User-Agent '{user_agent}' (Disallow: {terpanjang_match[2]}).",
        )
    return True, "Diizinkan oleh robots.txt."


class PembatasLajuKBBI:
    """Pembatas laju ketat maksimal 1 permintaan per 2 detik untuk akses KBBI."""

    def __init__(
        self,
        jeda_minimal_detik: float = JEDA_MINIMAL_DETIK,
        sleep_fn: Callable[[float], None] = time.sleep,
        clock_fn: Callable[[], float] = time.monotonic,
    ) -> None:
        self.jeda_minimal_detik = max(JEDA_MINIMAL_DETIK, float(jeda_minimal_detik))
        self._sleep = sleep_fn
        self._clock = clock_fn
        self._terakhir: float | None = None

    def tunggu(self) -> float:
        """Tunggu sisa jeda bila perlu dan kembalikan durasi tidur (detik)."""
        durasi = 0.0
        if self._terakhir is not None:
            selisih = self._clock() - self._terakhir
            sisa = self.jeda_minimal_detik - selisih
            if sisa > 0:
                self._sleep(sisa)
                durasi = sisa
        self._terakhir = self._clock()
        return durasi


class CacheKBBI:
    """Cache lokal hasil pengecekan per kata agar kata yang sama tidak dicek ulang."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or _DEFAULT_CACHE_PATH

    def _baca_semua(self) -> dict[str, dict[str, Any]]:
        if not self.path.exists():
            return {}
        try:
            with self.path.open("r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _tulis_semua(self, data: dict[str, dict[str, Any]]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def ambil(self, kata: str) -> dict[str, Any] | None:
        kunci = normalisasi_kata_kbbi(kata)
        if not kunci:
            return None
        return self._baca_semua().get(kunci)

    def simpan(self, kata: str, entri: dict[str, Any]) -> None:
        kunci = normalisasi_kata_kbbi(kata)
        if not kunci:
            return
        semua = self._baca_semua()
        semua[kunci] = entri
        self._tulis_semua(semua)

    def daftar(self) -> dict[str, dict[str, Any]]:
        return self._baca_semua()


def cek_kata_kbbi(
    kata: str,
    cache_path: Path | None = None,
    kamus_baku_path: str | None = None,
    kata_dasar_path: str | None = None,
) -> HasilCekKBBI:
    """Periksa satu kata melalui cache & kamus lokal, plus tautan KBBI Daring untuk browser."""
    bersih = normalisasi_kata_kbbi(kata)
    tautan = buat_tautan_kbbi(bersih)
    cache = CacheKBBI(cache_path)

    if bersih:
        tersimpan = cache.ambil(bersih)
        if tersimpan:
            return HasilCekKBBI(
                kata=bersih,
                tautan_kbbi=tersimpan.get("tautan_kbbi", tautan),
                status_lokal=tersimpan.get("status_lokal", "belum_di_kamus"),
                saran_baku=tersimpan.get("saran_baku"),
                rujukan_lokal=tersimpan.get("rujukan_lokal", "Cache lokal Cekdeh"),
                mode_daring="tautan_browser_saja",
                alasan_mode=ALASAN_MODE_TAUTAN,
                dari_cache=True,
                catatan=tersimpan.get("catatan", ""),
            )

    kamus_baku = muat_kamus_baku(kamus_baku_path)
    kata_dasar = muat_kata_dasar(kata_dasar_path)

    if bersih in kamus_baku:
        entri = kamus_baku[bersih]
        status_lokal = "tidak_baku_lokal"
        saran_baku: str | None = entri["baku"]
        rujukan_lokal = entri.get("rujukan", "data/kamus/kata_baku.json")
        catatan = f"Kata '{bersih}' tercatat tidak baku di kamus lokal; bentuk baku: '{saran_baku}'."
    elif bersih in kata_dasar:
        status_lokal = "baku_lokal"
        saran_baku = bersih
        rujukan_lokal = "data/kamus/kata_dasar.txt"
        catatan = f"Kata '{bersih}' terdapat pada daftar kata baku lokal."
    else:
        status_lokal = "belum_di_kamus"
        saran_baku = None
        rujukan_lokal = "Belum tercatat di kamus lokal"
        catatan = (
            f"Kata '{bersih}' belum tercatat di kamus lokal. "
            "Silakan buka tautan KBBI Daring di browser untuk memastikan kebakuannya."
        )

    if bersih:
        cache.simpan(
            bersih,
            {
                "tautan_kbbi": tautan,
                "status_lokal": status_lokal,
                "saran_baku": saran_baku,
                "rujukan_lokal": rujukan_lokal,
                "catatan": catatan,
            },
        )

    return HasilCekKBBI(
        kata=bersih,
        tautan_kbbi=tautan,
        status_lokal=status_lokal,
        saran_baku=saran_baku,
        rujukan_lokal=rujukan_lokal,
        mode_daring="tautan_browser_saja",
        alasan_mode=ALASAN_MODE_TAUTAN,
        dari_cache=False,
        catatan=catatan,
    )


def simpan_hasil_manual_kbbi(
    kata: str,
    status: str = "terverifikasi_manual",
    saran_baku: str | None = None,
    catatan: str = "",
    cache_path: Path | None = None,
) -> HasilCekKBBI:
    """Simpan hasil verifikasi manual setelah pengguna mengecek entri di browser."""
    bersih = normalisasi_kata_kbbi(kata)
    if status not in _STATUS_MANUAL_SAH:
        raise ValueError(f"Status manual tidak valid: {status}")

    tautan = buat_tautan_kbbi(bersih)
    cache = CacheKBBI(cache_path)
    saran_final = saran_baku.strip() if saran_baku else None
    catatan_final = catatan.strip() or "Diverifikasi manual oleh pengguna melalui KBBI Daring."

    cache.simpan(
        bersih,
        {
            "tautan_kbbi": tautan,
            "status_lokal": status,
            "saran_baku": saran_final,
            "rujukan_lokal": "Verifikasi manual KBBI Daring",
            "catatan": catatan_final,
        },
    )
    return HasilCekKBBI(
        kata=bersih,
        tautan_kbbi=tautan,
        status_lokal=status,
        saran_baku=saran_final,
        rujukan_lokal="Verifikasi manual KBBI Daring",
        mode_daring="tautan_browser_saja",
        alasan_mode=ALASAN_MODE_TAUTAN,
        dari_cache=False,
        catatan=catatan_final,
    )
