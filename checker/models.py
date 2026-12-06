"""Model data untuk temuan dan rentang teks terlindungi di Cekdeh."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class SpanTerlindungi:
    """Menyatakan rentang indeks karakter [start, end) yang tidak boleh diubah."""

    start: int
    end: int
    jenis: str
    teks: str


@dataclass
class Temuan:
    """Representasi satu temuan pemeriksaan ejaan, tanda baca, atau saran."""

    paragraf_id: int
    kalimat_asli: str
    teks_asli: str
    teks_saran: str
    start: int
    end: int
    kategori: str
    id_aturan: str
    rujukan: str
    penjelasan: str
    tingkat_keparahan: str  # "kesalahan" | "peringatan" | "saran" | "perlu_dicek"
    tingkat_yakin: str  # "tinggi" | "sedang" | "rendah"
    sumber_lapis: str  # "lapis_1" | "lapis_2" | "kamus_cek"
    dapat_diterapkan_otomatis: bool

    def to_dict(self) -> dict[str, object]:
        """Ubah temuan menjadi dictionary standar (mis. untuk ekspor atau UI)."""
        return asdict(self)
