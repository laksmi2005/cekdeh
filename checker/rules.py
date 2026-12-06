"""Mesin pemeriksa Lapis 1 (deterministik, berbasis aturan pasti dan kamus lokal)."""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from checker.models import SpanTerlindungi, Temuan
from checker.protect import (
    apakah_terlindungi,
    cari_span_terlindungi,
    deteksi_rentang_daftar_pustaka,
)

_ROOT_DIR = Path(__file__).resolve().parent.parent
_DEFAULT_KATA_BAKU_PATH = _ROOT_DIR / "data" / "kamus" / "kata_baku.json"
_DEFAULT_KATA_DASAR_PATH = _ROOT_DIR / "data" / "kamus" / "kata_dasar.txt"

# Singkatan bertitik yang sah di tengah kalimat agar tidak memicu aturan huruf kapital/spasi
_SINGKATAN_BERTITIK = {
    "a.n.", "d.a.", "s.d.", "u.b.", "u.p.",
    "s.e.", "s.h.", "s.kom.", "s.pd.", "s.sos.", "s.t.", "s.si.", "s.i.p.", "s.k.m.",
    "m.si.", "m.hum.", "m.a.", "m.pd.", "m.sc.", "m.b.a.", "ph.d.", "sp.a.",
    "k.r.t.", "r.m.", "r.ng.", "a.h.", "a.k.b.p.", "h.c.",
    "e.g.", "i.e.", "dkk.", "dll.", "dsb.", "dst.", "hlm.", "sda.", "ttd.", "ybs.", "yth.",
}

_SINGKATAN_SEBELUM_TITIK = {
    "dkk", "dll", "dsb", "dst", "hlm", "hal", "sda", "ttd", "ybs", "yth",
    "dr", "prof", "sdr", "no", "jl", "gd", "gg", "kav", "km", "lt",
    "mis", "lih", "cth", "vol", "ed", "al", "fig", "tab", "p", "pp", "vs",
    "hj", "pdt", "dg", "dt", "kol", "inf", "ny", "muh", "subsp", "end",
}

_EKSTENSI_BERKAS = {
    "docx", "doc", "pdf", "json", "csv", "py", "txt", "md",
    "xlsx", "xls", "pptx", "png", "jpg", "jpeg", "html", "css", "js", "xml",
}

_GABUNGAN_KATA_PADU: dict[str, tuple[str, str]] = {
    "dari pada": ("daripada", "EYD5-II-B-3e"),
    "kaca mata": ("kacamata", "EYD5-II-B-3e"),
    "kosa kata": ("kosakata", "EYD5-II-B-3e"),
    "olah raga": ("olahraga", "EYD5-II-B-3e"),
    "sapu tangan": ("saputangan", "EYD5-II-B-3e"),
    "segi tiga": ("segitiga", "EYD5-II-B-3e"),
    "suka rela": ("sukarela", "EYD5-II-B-3e"),
    "duka cita": ("dukacita", "EYD5-II-B-3e"),
    "suka cita": ("sukacita", "EYD5-II-B-3e"),
    "bea siswa": ("beasiswa", "EYD5-II-B-3e"),
    "mata hari": ("matahari", "EYD5-II-B-3e"),
    "peri laku": ("perilaku", "EYD5-II-B-3e"),
    "peri bahasa": ("peribahasa", "EYD5-II-B-3e"),
    "karya wisata": ("karyawisata", "EYD5-II-B-3e"),
    "kasat mata": ("kasatmata", "EYD5-II-B-3e"),
    "baris bawahi": ("baris bawahi", "EYD5-II-B-3d"),
    "menggaris bawahi": ("menggarisbawahi", "EYD5-II-B-3c"),
    "menyebar luaskan": ("menyebarluaskan", "EYD5-II-B-3c"),
    "diperjual belikan": ("diperjualbelikan", "EYD5-II-B-3c"),
    "mempertanggung jawabkan": ("mempertanggungjawabkan", "EYD5-II-B-3c"),
    "dipertanggung jawabkan": ("dipertanggungjawabkan", "EYD5-II-B-3c"),
    "pertanggung jawaban": ("pertanggungjawaban", "EYD5-II-B-3c"),
    "penghancur leburan": ("penghancurleburan", "EYD5-II-B-3c"),
}
del _GABUNGAN_KATA_PADU["baris bawahi"]

_KATA_DEPAN_TERANGKAI: dict[str, str] = {
    "dimana": "di mana",
    "disini": "di sini",
    "disana": "di sana",
    "disitu": "di situ",
    "didalam": "di dalam",
    "diluar": "di luar",
    "diatas": "di atas",
    "dibawah": "di bawah",
    "disamping": "di samping",
    "diantara": "di antara",
    "didepan": "di depan",
    "dibelakang": "di belakang",
    "ditengah": "di tengah",
    "disekitar": "di sekitar",
    "disebelah": "di sebelah",
    "dirumah": "di rumah",
    "disekolah": "di sekolah",
    "dikampus": "di kampus",
    "dikantor": "di kantor",
    "dikota": "di kota",
    "didesa": "di desa",
    "ditempat": "di tempat",
    "dibagian": "di bagian",
    "dibidang": "di bidang",
    "dilapangan": "di lapangan",
    "dikelas": "di kelas",
    "diruang": "di ruang",
    "diruangan": "di ruangan",
    "dihalaman": "di halaman",
    "dijalan": "di jalan",
    "dipasar": "di pasar",
    "didunia": "di dunia",
    "diindonesia": "di Indonesia",
    "didalamnya": "di dalamnya",
    "diatasnya": "di atasnya",
    "dibawahnya": "di bawahnya",
    "diantaranya": "di antaranya",
    "disekitarnya": "di sekitarnya",
    "kemana": "ke mana",
    "kesini": "ke sini",
    "kesana": "ke sana",
    "kesitu": "ke situ",
    "kedalam": "ke dalam",
    "keatas": "ke atas",
    "kebawah": "ke bawah",
    "kesamping": "ke samping",
    "kedepan": "ke depan",
    "kebelakang": "ke belakang",
    "ketengah": "ke tengah",
    "kerumah": "ke rumah",
    "kesekolah": "ke sekolah",
    "kekampus": "ke kampus",
    "kekantor": "ke kantor",
    "kekota": "ke kota",
    "kedesa": "ke desa",
    "darimana": "dari mana",
    "darisini": "dari sini",
    "darisana": "dari sana",
    "darisitu": "dari situ",
}

_KATA_KERJA_PASIF_DI = (
    "jual", "tulis", "baca", "buat", "lakukan", "gunakan", "ambil", "berikan",
    "lihat", "ketahui", "jelaskan", "bahas", "teliti", "uji", "ukur", "hitung",
    "kumpulkan", "olah", "sajikan", "simpulkan", "temukan", "peroleh", "dapatkan",
    "terima", "kirim", "beli", "simpan", "hapus", "ubah", "perbaiki", "tingkatkan",
    "kurangi", "tambahkan", "bandingkan", "hubungkan", "sesuaikan", "terapkan",
    "laksanakan", "tetapkan", "tentukan", "pilih", "cari", "catat", "cetak",
    "unggah", "unduh", "pasang", "buka", "tutup", "selesaikan", "hentikan",
    "lanjutkan", "sebut", "sebutkan", "nyatakan", "sampaikan", "tunjukkan",
    "buktikan", "harapkan", "butuhkan", "perlukan", "wajibkan", "larang",
    "izinkan", "dukung", "tolak", "atur", "kelola", "bangun", "kembangkan",
    "rancang", "susun", "bentuk", "ciptakan", "hasilkan", "terbitkan", "kutip",
    "lampirkan", "masukkan", "keluarkan", "pindahkan", "letakkan", "tempatkan",
    "gabungkan", "pisahkan", "bagikan", "sebarkan", "bawa", "undang", "ikuti",
    "jalankan", "kerjakan", "tangani", "atasi", "pecahkan", "jawab", "tanyakan",
    "periksa", "maksud", "maksudkan", "anggap", "akui", "alami", "anjurkan",
    "arahkan", "capai", "coba", "duga", "pakai", "pelajari", "percaya",
    "pertimbangkan", "rasakan", "sarankan", "sepakati", "sertai", "siapkan",
    "tandai", "tarik", "terangkan", "tinjau", "tujukan", "ungkapkan", "uraikan",
    "usulkan", "wujudkan",
)
_RE_AWALAN_DI_TERPISAH = re.compile(
    r"\b(di)\s+(" + "|".join(_KATA_KERJA_PASIF_DI) + r")\b",
    re.IGNORECASE,
)

_KATA_ULANG_TERPISAH: dict[str, str] = {
    "anak anak": "anak-anak",
    "buku buku": "buku-buku",
    "masing masing": "masing-masing",
    "rata rata": "rata-rata",
    "tiba tiba": "tiba-tiba",
    "hati hati": "hati-hati",
    "sama sama": "sama-sama",
    "kira kira": "kira-kira",
    "faktor faktor": "faktor-faktor",
    "langkah langkah": "langkah-langkah",
    "hal hal": "hal-hal",
    "orang orang": "orang-orang",
    "teman teman": "teman-teman",
    "kata kata": "kata-kata",
    "data data": "data-data",
    "nilai nilai": "nilai-nilai",
    "jenis jenis": "jenis-jenis",
    "cara cara": "cara-cara",
    "pihak pihak": "pihak-pihak",
    "tugas tugas": "tugas-tugas",
    "berulang ulang": "berulang-ulang",
    "berkali kali": "berkali-kali",
    "bermacam macam": "bermacam-macam",
    "bersama sama": "bersama-sama",
    "berturut turut": "berturut-turut",
    "sehari hari": "sehari-hari",
    "terus menerus": "terus-menerus",
    "sayur mayur": "sayur-mayur",
    "lauk pauk": "lauk-pauk",
    "ramah tamah": "ramah-tamah",
    "mondar mandir": "mondar-mandir",
    "bolak balik": "bolak-balik",
    "porak poranda": "porak-poranda",
    "serba serbi": "serba-serbi",
    "warna warni": "warna-warni",
    "hiruk pikuk": "hiruk-pikuk",
    "simpang siur": "simpang-siur",
    "tunggang langgang": "tunggang-langgang",
}

_TEKNIS_ANGKA2 = {
    "cm2", "km2", "mm2", "dm2", "log2", "sha2", "mp2", "http2", "web2",
    "ps2", "db2", "ec2", "utf2", "tls2", "ssh2", "pop2", "sars2", "ipv2",
    "bzip2", "ext2", "fat32", "ole2", "rs2",
}

_PARTIKEL_LAH_KAH_TAH_TERPISAH: dict[str, str] = {
    "apa kah": "apakah",
    "siapa kah": "siapakah",
    "mana kah": "manakah",
    "kapan kah": "kapankah",
    "mengapa kah": "mengapakah",
    "bagaimana kah": "bagaimanakah",
    "berapa kah": "berapakah",
    "baca lah": "bacalah",
    "tulis lah": "tulislah",
    "ambil lah": "ambillah",
    "duduk lah": "duduklah",
    "pergi lah": "pergilah",
    "apa tah": "apatah",
}

_PUN_TERPISAH_SALAH_GABUNG: dict[str, str] = {
    "apapun": "apa pun",
    "siapapun": "siapa pun",
    "kapanpun": "kapan pun",
    "dimanapun": "di mana pun",
    "kemanapun": "ke mana pun",
    "berapapun": "berapa pun",
    "manapun": "mana pun",
    "satupun": "satu pun",
    "sedikitpun": "sedikit pun",
}

_PENGHUBUNG_PUN_SERANGKAI: dict[str, str] = {
    "ada pun": "adapun",
    "andai pun": "andaipun",
    "atau pun": "ataupun",
    "bagaimana pun": "bagaimanapun",
    "biar pun": "biarpun",
    "jika pun": "jikapun",
    "kalau pun": "kalaupun",
    "kendati pun": "kendatipun",
    "mau pun": "maupun",
    "meski pun": "meskipun",
    "sementang pun": "sementangpun",
    "sungguh pun": "sungguhpun",
    "walau pun": "walaupun",
}

_MAHA_SERANGKAI: dict[str, str] = {
    "mahakuasa": "Maha Kuasa",
    "maha-kuasa": "Maha Kuasa",
    "mahaesa": "Maha Esa",
    "maha-esa": "Maha Esa",
    "mahapengasih": "Maha Pengasih",
    "maha-pengasih": "Maha Pengasih",
    "mahapenyayang": "Maha Penyayang",
    "maha-penyayang": "Maha Penyayang",
    "mahapengampun": "Maha Pengampun",
    "maha-pengampun": "Maha Pengampun",
    "mahabesar": "Maha Besar",
    "maha-besar": "Maha Besar",
    "mahaagung": "Maha Agung",
    "maha-agung": "Maha Agung",
    "mahatahu": "Maha Tahu",
    "maha-tahu": "Maha Tahu",
}

_SINGKATAN_GARIS_MIRING: dict[str, str] = {
    "a/n": "a.n.",
    "s/d": "s.d.",
    "u/p": "u.p.",
    "u/b": "u.b.",
    "d/a": "d.a.",
}

_SINGKATAN_TANPA_TITIK = ("dkk", "dll", "dsb", "dst", "hlm")

_RE_SPASI_GANDA = re.compile(r"(?<=\S) {2,}(?=\S)")
_RE_SPASI_SEBELUM_TANDA = re.compile(r"(?<!\.) +([,.;:?!])(?!\.)")
_RE_TIDAK_ADA_SPASI_SESUDAH = re.compile(r"([,.;:?!])([A-Za-zÀ-ÿ])")
_RE_KATA_ANDA = re.compile(r"\banda\b")
_RE_PERSEN_SPASI = re.compile(r"(\d)\s+%")
_RE_PERSEN_GABUNG = re.compile(r"(\d)persen\b", re.IGNORECASE)
_RE_RP_SALAH = re.compile(r"\bRp(?:\.\s*|\s+)(\d[\d.,]*)")
_RE_SATUAN_BERTITIK = re.compile(
    r"\b(\d+(?:[.,]\d+)?)\s+(kg|km|cm|mm|mg|ml|gr|ha|kVA)\.(?=\s+[a-z])"
)
_RE_SATUAN_GABUNG = re.compile(
    r"\b(\d+(?:[.,]\d+)?)(kilogram|sentimeter|meter|kilometer|liter|hektare|gram|milimeter|menit|detik|jam)\b",
    re.IGNORECASE,
)
_RE_TINGKAT_ROMAWI = re.compile(r"\b(ke)-([IVXLCDM]+)\b", re.IGNORECASE)
_RE_TINGKAT_SPASI = re.compile(r"\b(ke)\s+(\d+)\b", re.IGNORECASE)
_RE_ANGKA_AN = re.compile(r"\b(\d+(?:\.\d+)?)(an)\b")
_RE_ANGKA2 = re.compile(r"\b([a-z]{3,})2(nya|ku|mu)?\b")
_RE_TOKEN_KATA = re.compile(r"\b[A-Za-zÀ-ÿ][A-Za-zÀ-ÿ'’-]*[A-Za-zÀ-ÿ]\b|\b[A-Za-zÀ-ÿ]{2,}\b")
_RE_LIST_AWAL = re.compile(r"^\s*(?:\([a-z0-9]+\)|[a-z0-9]+[.)]|[-*•])\s+", re.IGNORECASE)
_RE_BULAN = (
    "januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember"
)
_RE_TANGGAL_AWAL = re.compile(rf"^\d{{1,2}}\s+(?:{_RE_BULAN})\b", re.IGNORECASE)


@lru_cache(maxsize=4)
def muat_kamus_baku(path_str: str | None = None) -> dict[str, dict[str, str]]:
    """Muat kamus kata tidak baku -> baku dari JSON."""
    path = Path(path_str) if path_str else _DEFAULT_KATA_BAKU_PATH
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return dict(data.get("entri", {}))


@lru_cache(maxsize=4)
def muat_kata_dasar(path_str: str | None = None) -> frozenset[str]:
    """Muat daftar kata baku/dasar untuk pemeriksaan kata perlu dicek."""
    path = Path(path_str) if path_str else _DEFAULT_KATA_DASAR_PATH
    kata_set: set[str] = set()
    with path.open("r", encoding="utf-8") as f:
        for baris in f:
            bersih = baris.strip().lower()
            if bersih and not bersih.startswith("#"):
                kata_set.add(bersih)
    return frozenset(kata_set)


def _sesuaikan_kapital(contoh: str, target: str) -> str:
    """Pertahankan pola kapitalisasi kata asli pada kata saran."""
    if not contoh or not target:
        return target
    if contoh.isupper() and len(contoh) > 1:
        return target.upper()
    if any(ch.isupper() for ch in target):
        return target
    if contoh[0].isupper():
        return target[0].upper() + target[1:]
    return target


def _ambil_kalimat_sekitar(teks: str, start: int, end: int) -> str:
    """Ambil potongan kalimat yang melingkupi indeks [start, end)."""
    if len(teks) <= 220:
        return teks
    kiri = max(
        teks.rfind(". ", 0, start),
        teks.rfind("? ", 0, start),
        teks.rfind("! ", 0, start),
    )
    awal = 0 if kiri == -1 else kiri + 2
    kanan_kandidat = [p for p in (teks.find(". ", end), teks.find("? ", end), teks.find("! ", end)) if p != -1]
    akhir = len(teks) if not kanan_kandidat else min(kanan_kandidat) + 1
    return teks[awal:akhir].strip()


def _tambah_temuan(
    hasil: list[Temuan],
    spans: list[SpanTerlindungi],
    paragraf_id: int,
    teks: str,
    start: int,
    end: int,
    teks_saran: str,
    kategori: str,
    id_aturan: str,
    rujukan: str,
    penjelasan: str,
    tingkat_keparahan: str = "kesalahan",
    tingkat_yakin: str = "tinggi",
    sumber_lapis: str = "lapis_1",
    dapat_diterapkan_otomatis: bool = True,
    kecualikan_jenis: set[str] | None = None,
) -> None:
    if apakah_terlindungi(start, end, spans, kecualikan_jenis=kecualikan_jenis):
        return
    teks_asli = teks[start:end]
    if teks_asli == teks_saran and tingkat_keparahan != "perlu_dicek":
        return
    hasil.append(
        Temuan(
            paragraf_id=paragraf_id,
            kalimat_asli=_ambil_kalimat_sekitar(teks, start, end),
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
            sumber_lapis=sumber_lapis,
            dapat_diterapkan_otomatis=dapat_diterapkan_otomatis,
        )
    )


def _cek_spasi_dan_tanda_baca(
    teks: str,
    paragraf_id: int,
    spans: list[SpanTerlindungi],
    hasil: list[Temuan],
) -> None:
    # 1. Spasi ganda (TIPO-SPASI-01)
    for m in _RE_SPASI_GANDA.finditer(teks):
        # Abaikan bila tepat sebelum titik dua perataan (mis. "Ketua    : Ahmad")
        if m.end() < len(teks) and teks[m.end()] == ":":
            continue
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), " ",
            kategori="Tanda Baca & Tipografi",
            id_aturan="TIPO-SPASI-01",
            rujukan="Konvensi tipografi penulisan",
            penjelasan="Gunakan satu spasi saja di antara kata.",
        )

    # 2. Spasi sebelum tanda baca penutup (TIPO-SPASI-02)
    for m in _RE_SPASI_SEBELUM_TANDA.finditer(teks):
        # Kecualikan titik dua perataan ber-spasi >= 2 pada baris pemerian singkat (EYD5-III-D-03)
        if m.group(1) == ":" and len(m.group(0)) >= 3 and len(teks) < 80:
            continue
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), m.group(1),
            kategori="Tanda Baca & Tipografi",
            id_aturan="TIPO-SPASI-02",
            rujukan="Konvensi tipografi penulisan",
            penjelasan=f"Tidak perlu spasi sebelum tanda baca '{m.group(1)}'.",
        )

    # 3. Tidak ada spasi sesudah tanda baca (TIPO-SPASI-03)
    for m in _RE_TIDAK_ADA_SPASI_SESUDAH.finditer(teks):
        tanda = m.group(1)
        idx_tanda = m.start(1)
        if tanda == ".":
            # Cek apakah titik ini bagian dari singkatan bertitik (mis. a.n., S.E., S.Kom.)
            kiri = max(0, idx_tanda - 8)
            kanan = min(len(teks), idx_tanda + 8)
            cuplikan = teks[kiri:kanan].lower()
            if any(sing in cuplikan for sing in _SINGKATAN_BERTITIK):
                continue
            # Cek ekstensi berkas (mis. laporan.docx, app.py)
            m_ext = re.match(r"([A-Za-z0-9]+)\b", teks[idx_tanda + 1:])
            if m_ext and m_ext.group(1).lower() in _EKSTENSI_BERKAS:
                continue
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), f"{tanda} {m.group(2)}",
            kategori="Tanda Baca & Tipografi",
            id_aturan="TIPO-SPASI-03",
            rujukan="Konvensi tipografi penulisan",
            penjelasan=f"Tambahkan satu spasi sesudah tanda baca '{tanda}'.",
        )


def _cek_huruf_kapital_awal_dan_anda(
    teks: str,
    paragraf_id: int,
    spans: list[SpanTerlindungi],
    hasil: list[Temuan],
) -> None:
    # Awal paragraf (EYD5-I-F-01)
    stripped = teks.lstrip()
    offset = len(teks) - len(stripped)
    if stripped and not _RE_LIST_AWAL.match(teks):
        if stripped[0].islower():
            # Jangan tandai jika diawali singkatan gelar nonkapital sah seperti "dr."
            if not re.match(r"^dr\.\s+[A-Z]", stripped):
                _tambah_temuan(
                    hasil, spans, paragraf_id, teks, offset, offset + 1, stripped[0].upper(),
                    kategori="Penggunaan Huruf",
                    id_aturan="EYD5-I-F-01",
                    rujukan="EYD V Bab I, Bagian F, Butir 1 (hlm. 7)",
                    penjelasan="Huruf pertama pada awal kalimat harus menggunakan huruf kapital.",
                )

    # Setelah titik, tanda tanya, atau tanda seru (EYD5-I-F-01)
    for m in re.finditer(r"([.!?])(\s+)([a-zà-ÿ])", teks):
        tanda = m.group(1)
        idx_huruf = m.start(3)
        if tanda == ".":
            # Kecualikan elipsis (... akan ...)
            if m.start(1) >= 2 and teks[m.start(1) - 2 : m.start(1) + 1] == "...":
                continue
            # Ambil token tepat sebelum titik
            sebelum = teks[: m.start(1)]
            m_tok = re.search(r"([A-Za-z0-9.]+)$", sebelum)
            if m_tok:
                tok = m_tok.group(1)
                tok_low = tok.lower()
                if (
                    tok_low in _SINGKATAN_SEBELUM_TITIK
                    or (tok_low + ".") in _SINGKATAN_BERTITIK
                    or tok.isdigit()
                    or (len(tok) == 1 and tok.isalpha())
                    or "." in tok
                ):
                    continue
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, idx_huruf, idx_huruf + 1, m.group(3).upper(),
            kategori="Penggunaan Huruf",
            id_aturan="EYD5-I-F-01",
            rujukan="EYD V Bab I, Bagian F, Butir 1 (hlm. 7)",
            penjelasan="Huruf pertama sesudah tanda baca akhir kalimat harus menggunakan huruf kapital.",
        )

    # Kata "anda" nonkapital (EYD5-I-F-23a)
    for m in _RE_KATA_ANDA.finditer(teks):
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), "Anda",
            kategori="Penggunaan Huruf",
            id_aturan="EYD5-I-F-23a",
            rujukan="EYD V Bab I, Bagian F, Butir 23, Catatan a (hlm. 13)",
            penjelasan="Kata 'Anda' selalu ditulis dengan huruf awal kapital.",
        )


def _cek_frasa_dan_kata_terpola(
    teks: str,
    paragraf_id: int,
    spans: list[SpanTerlindungi],
    hasil: list[Temuan],
) -> None:
    # Gabungan kata padu yang terpisah (termasuk "dari pada" -> "daripada")
    for salah, (baku, id_aturan) in _GABUNGAN_KATA_PADU.items():
        bagian = salah.split()
        pola = re.compile(r"\b(" + re.escape(bagian[0]) + r")\s+(" + re.escape(bagian[1]) + r")\b", re.IGNORECASE)
        for m in pola.finditer(teks):
            saran = _sesuaikan_kapital(m.group(0), baku)
            rujukan = (
                "EYD V Bab II, Bagian B, Butir 3.e (hlm. 20-21)"
                if id_aturan == "EYD5-II-B-3e"
                else "EYD V Bab II, Bagian B, Butir 3.c (hlm. 20)"
            )
            _tambah_temuan(
                hasil, spans, paragraf_id, teks, m.start(), m.end(), saran,
                kategori="Penulisan Kata",
                id_aturan=id_aturan,
                rujukan=rujukan,
                penjelasan=f"Gabungan kata '{m.group(0)}' menurut EYD V ditulis serangkai menjadi '{saran}'.",
            )

    # Kata depan di/ke/dari serangkai pada kata tempat yang jelas (EYD5-II-D)
    for m in re.finditer(r"\b([A-Za-z]+)\b", teks):
        kata_low = m.group(1).lower()
        if kata_low in _KATA_DEPAN_TERANGKAI:
            baku = _KATA_DEPAN_TERANGKAI[kata_low]
            # Khusus "diindonesia" agar huruf I tetap kapital
            if kata_low == "diindonesia":
                saran = ("Di " if m.group(1)[0].isupper() else "di ") + "Indonesia"
            else:
                saran = _sesuaikan_kapital(m.group(1), baku)
            _tambah_temuan(
                hasil, spans, paragraf_id, teks, m.start(), m.end(), saran,
                kategori="Penulisan Kata",
                id_aturan="EYD5-II-D",
                rujukan="EYD V Bab II, Bagian D (hlm. 25)",
                penjelasan=f"Kata depan pada '{m.group(1)}' harus ditulis terpisah menjadi '{saran}'.",
            )

    # Awalan pasif di- terpisah pada kata kerja pasif yang jelas (EYD5-II-B-1a)
    for m in _RE_AWALAN_DI_TERPISAH.finditer(teks):
        saran = m.group(1) + m.group(2).lower()
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), saran,
            kategori="Penulisan Kata",
            id_aturan="EYD5-II-B-1a",
            rujukan="EYD V Bab II, Bagian B, Butir 1.a (hlm. 17)",
            penjelasan=f"Imbuhan pasif 'di-' pada kata kerja ditulis serangkai menjadi '{saran}'.",
        )

    # Kata ulang tanpa tanda hubung (EYD5-II-B-2a)
    for salah, baku in _KATA_ULANG_TERPISAH.items():
        w1, w2 = salah.split()
        pola = re.compile(rf"\b({w1})\s+({w2})\b", re.IGNORECASE)
        for m in pola.finditer(teks):
            saran = _sesuaikan_kapital(m.group(0), baku)
            _tambah_temuan(
                hasil, spans, paragraf_id, teks, m.start(), m.end(), saran,
                kategori="Penulisan Kata",
                id_aturan="EYD5-II-B-2a",
                rujukan="EYD V Bab II, Bagian B, Butir 2.a (hlm. 19)",
                penjelasan=f"Bentuk ulang ditulis menggunakan tanda hubung: '{saran}'.",
            )

    # Kata ulang angka '2' nonstandar (mis. anak2 -> anak-anak)
    for m in _RE_ANGKA2.finditer(teks):
        tok_low = m.group(0).lower()
        if tok_low in _TEKNIS_ANGKA2:
            continue
        dasar = m.group(1)
        klitik = m.group(2) or ""
        saran = f"{dasar}-{dasar}{klitik}"
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), saran,
            kategori="Penulisan Kata",
            id_aturan="EYD5-II-B-2a",
            rujukan="EYD V Bab II, Bagian B, Butir 2.a (hlm. 19)",
            penjelasan=f"Bentuk ulang tidak boleh disingkat dengan angka '2'; tulis '{saran}'.",
        )

    # Partikel -lah/-kah/-tah terpisah (EYD5-II-E-01)
    for salah, baku in _PARTIKEL_LAH_KAH_TAH_TERPISAH.items():
        w1, w2 = salah.split()
        pola = re.compile(rf"\b{w1}\s+{w2}\b", re.IGNORECASE)
        for m in pola.finditer(teks):
            saran = _sesuaikan_kapital(m.group(0), baku)
            _tambah_temuan(
                hasil, spans, paragraf_id, teks, m.start(), m.end(), saran,
                kategori="Penulisan Kata",
                id_aturan="EYD5-II-E-01",
                rujukan="EYD V Bab II, Bagian E, Butir 1 (hlm. 26)",
                penjelasan=f"Partikel '-{w2}' ditulis serangkai dengan kata yang mendahuluinya: '{saran}'.",
            )

    # Partikel pun salah digabung (EYD5-II-E-02) dan penghubung pun salah dipisah (EYD5-II-E-03)
    for salah, baku in _PUN_TERPISAH_SALAH_GABUNG.items():
        pola = re.compile(rf"\b{salah}\b", re.IGNORECASE)
        for m in pola.finditer(teks):
            saran = _sesuaikan_kapital(m.group(0), baku)
            _tambah_temuan(
                hasil, spans, paragraf_id, teks, m.start(), m.end(), saran,
                kategori="Penulisan Kata",
                id_aturan="EYD5-II-E-02",
                rujukan="EYD V Bab II, Bagian E, Butir 2 (hlm. 26)",
                penjelasan=f"Partikel 'pun' ditulis terpisah dari kata yang mendahuluinya: '{saran}'.",
            )

    for salah, baku in _PENGHUBUNG_PUN_SERANGKAI.items():
        w1, w2 = salah.split()
        pola = re.compile(rf"\b{w1}\s+{w2}\b", re.IGNORECASE)
        for m in pola.finditer(teks):
            saran = _sesuaikan_kapital(m.group(0), baku)
            _tambah_temuan(
                hasil, spans, paragraf_id, teks, m.start(), m.end(), saran,
                kategori="Penulisan Kata",
                id_aturan="EYD5-II-E-03",
                rujukan="EYD V Bab II, Bagian E, Butir 3 (hlm. 26)",
                penjelasan=f"Kata penghubung '{baku}' ditulis serangkai.",
            )

    # Bentuk terikat maha- untuk sifat Tuhan (EYD5-II-B-1e)
    for salah, baku in _MAHA_SERANGKAI.items():
        pola = re.compile(rf"\b{re.escape(salah)}\b", re.IGNORECASE)
        for m in pola.finditer(teks):
            _tambah_temuan(
                hasil, spans, paragraf_id, teks, m.start(), m.end(), baku,
                kategori="Penulisan Kata",
                id_aturan="EYD5-II-B-1e",
                rujukan="EYD V Bab II, Bagian B, Butir 1.e (hlm. 19)",
                penjelasan=f"Menurut EYD V, bentuk terikat 'maha-' yang mengacu pada sifat/nama Tuhan ditulis terpisah dengan huruf awal kapital: '{baku}'.",
            )


def _cek_singkatan_angka_dan_satuan(
    teks: str,
    paragraf_id: int,
    spans: list[SpanTerlindungi],
    hasil: list[Temuan],
) -> None:
    # Singkatan dua huruf dengan garis miring (EYD5-II-F-04b)
    for salah, baku in _SINGKATAN_GARIS_MIRING.items():
        pola = re.compile(rf"(?<!\S){re.escape(salah)}(?=\s|$|[,.;:?!])", re.IGNORECASE)
        for m in pola.finditer(teks):
            _tambah_temuan(
                hasil, spans, paragraf_id, teks, m.start(), m.end(), baku,
                kategori="Penulisan Kata",
                id_aturan="EYD5-II-F-04b",
                rujukan="EYD V Bab II, Bagian F, Butir 4.b (hlm. 29)",
                penjelasan=f"Singkatan dua huruf ditulis dengan tanda titik pada setiap huruf: '{baku}'.",
            )

    # Singkatan umum >2 huruf tanpa titik (EYD5-II-F-04a)
    for sing in _SINGKATAN_TANPA_TITIK:
        pola = re.compile(rf"\b({sing})\b(?!\.)", re.IGNORECASE)
        for m in pola.finditer(teks):
            baku = f"{m.group(1).lower()}."
            _tambah_temuan(
                hasil, spans, paragraf_id, teks, m.start(), m.end(), baku,
                kategori="Penulisan Kata",
                id_aturan="EYD5-II-F-04a",
                rujukan="EYD V Bab II, Bagian F, Butir 4.a (hlm. 28-29)",
                penjelasan=f"Singkatan umum surat-menyurat '{m.group(1)}' harus diikuti tanda titik: '{baku}'.",
            )

    # Persen dan mata uang Rp (EYD5-II-G-03, EYD5-II-F-05)
    for m in _RE_PERSEN_SPASI.finditer(teks):
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), f"{m.group(1)}%",
            kategori="Angka & Satuan",
            id_aturan="EYD5-II-G-03",
            rujukan="EYD V Bab II, Bagian G, Butir 3 (hlm. 31)",
            penjelasan="Tanda persen (%) ditulis serangkai langsung setelah angka tanpa spasi.",
        )

    for m in _RE_PERSEN_GABUNG.finditer(teks):
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), f"{m.group(1)} persen",
            kategori="Angka & Satuan",
            id_aturan="EYD5-II-G-03",
            rujukan="EYD V Bab II, Bagian G, Butir 3 (hlm. 31)",
            penjelasan="Kata 'persen' dipisahkan dengan spasi dari angka di depannya.",
        )

    for m in _RE_RP_SALAH.finditer(teks):
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), f"Rp{m.group(1)}",
            kategori="Angka & Satuan",
            id_aturan="EYD5-II-F-05",
            rujukan="EYD V Bab II, Bagian F, Butir 5 & G, Butir 3 (hlm. 29, 31)",
            penjelasan="Lambang mata uang 'Rp' tidak diikuti tanda titik dan langsung dirangkai dengan angka.",
        )

    for m in _RE_SATUAN_BERTITIK.finditer(teks):
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), f"{m.group(1)} {m.group(2)}",
            kategori="Angka & Satuan",
            id_aturan="EYD5-II-F-05",
            rujukan="EYD V Bab II, Bagian F, Butir 5 (hlm. 29)",
            penjelasan=f"Singkatan satuan '{m.group(2)}' di tengah kalimat tidak diikuti tanda titik.",
        )

    for m in _RE_SATUAN_GABUNG.finditer(teks):
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), f"{m.group(1)} {m.group(2).lower()}",
            kategori="Angka & Satuan",
            id_aturan="EYD5-II-G-03",
            rujukan="EYD V Bab II, Bagian G, Butir 3 (hlm. 30-31)",
            penjelasan="Pisahkan angka dan nama satuan ukuran dengan spasi.",
        )

    # Bilangan tingkat (EYD5-II-G-09)
    for m in _RE_TINGKAT_ROMAWI.finditer(teks):
        romawi = m.group(2).upper()
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), romawi,
            kategori="Angka & Satuan",
            id_aturan="EYD5-II-G-09",
            rujukan="EYD V Bab II, Bagian G, Butir 9 (hlm. 32-33)",
            penjelasan=f"Penulisan bilangan tingkat dengan angka Romawi tidak memakai awalan 'ke-' (cukup '{romawi}' atau ubah menjadi 'ke-<angka Arab>').",
            dapat_diterapkan_otomatis=False,
        )

    for m in _RE_TINGKAT_SPASI.finditer(teks):
        saran = f"{m.group(1)}-{m.group(2)}"
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), saran,
            kategori="Angka & Satuan",
            id_aturan="EYD5-II-G-09",
            rujukan="EYD V Bab II, Bagian G, Butir 9 (hlm. 32-33)",
            penjelasan=f"Gabungan awalan 'ke-' dan angka Arab dirangkaikan dengan tanda hubung: '{saran}'.",
        )

    # Angka dan akhiran -an (EYD5-II-G-10)
    for m in _RE_ANGKA_AN.finditer(teks):
        saran = f"{m.group(1)}-{m.group(2)}"
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), saran,
            kategori="Angka & Satuan",
            id_aturan="EYD5-II-G-10",
            rujukan="EYD V Bab II, Bagian G, Butir 10 (hlm. 33)",
            penjelasan=f"Angka dengan akhiran '-an' dirangkaikan dengan tanda hubung: '{saran}'.",
        )

    # Angka di awal kalimat (EYD5-II-G-04)
    kandidat_awal = [0]
    for m_end in re.finditer(r"[.!?]\s+", teks):
        kandidat_awal.append(m_end.end())

    for awal in kandidat_awal:
        sub = teks[awal:]
        m_num = re.match(r"^(\d+(?:[.,]\d+)*)\s+([A-Za-zÀ-ÿ]+)", sub)
        if not m_num:
            continue
        if _RE_TANGGAL_AWAL.match(sub):
            continue
        # Batasi sampai akhir kalimat ini
        m_batas = re.search(r"[.!?](?:\s|$)", sub)
        kalimat = sub[: m_batas.end()].strip() if m_batas else sub.strip()
        if len(kalimat.split()) < 4:
            continue
        angka_str = m_num.group(1)
        saran = f"Sebanyak {angka_str} {sub[m_num.start(2):m_num.end(2)]}"
        _tambah_temuan(
            hasil, spans, paragraf_id, teks,
            awal, awal + m_num.end(2), saran,
            kategori="Angka & Satuan",
            id_aturan="EYD5-II-G-04",
            rujukan="EYD V Bab II, Bagian G, Butir 4 (hlm. 31)",
            penjelasan="Bilangan berupa angka di awal kalimat sebaiknya didahului kata seperti 'Sebanyak'/'Sejumlah' atau susunan kalimatnya diubah.",
            dapat_diterapkan_otomatis=False,
        )


def _cek_kamus_baku(
    teks: str,
    paragraf_id: int,
    spans: list[SpanTerlindungi],
    hasil: list[Temuan],
    kamus_baku: dict[str, dict[str, str]],
    kata_dasar: frozenset[str],
) -> None:
    _KLITIK = ("nya", "ku", "mu", "lah", "kah")
    for m in _RE_TOKEN_KATA.finditer(teks):
        token = m.group(0)
        tok_low = token.lower()
        entri = kamus_baku.get(tok_low)
        baku_target: str | None = None

        if entri:
            baku_target = entri["baku"]
        elif tok_low not in kata_dasar:
            for k in _KLITIK:
                if tok_low.endswith(k) and len(tok_low) > len(k) + 3:
                    dasar = tok_low[: -len(k)]
                    if dasar in kamus_baku:
                        entri = kamus_baku[dasar]
                        baku_target = f"{entri['baku']}{k}"
                        break

        if not entri or not baku_target:
            continue

        saran = _sesuaikan_kapital(token, baku_target)
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), saran,
            kategori="Kata Tidak Baku",
            id_aturan="EXT-E-06",
            rujukan=entri.get("rujukan", "KBBI / data/kamus/kata_baku.json"),
            penjelasan=f"Kata '{token}' tidak baku; bentuk bakunya adalah '{saran}'.",
            tingkat_keparahan="saran",
            tingkat_yakin="tinggi",
            sumber_lapis="lapis_1",
            dapat_diterapkan_otomatis=True,
        )


def _cek_kata_perlu_dicek(
    teks: str,
    paragraf_id: int,
    spans: list[SpanTerlindungi],
    hasil: list[Temuan],
    kamus_baku: dict[str, dict[str, str]],
    kata_dasar: frozenset[str],
) -> None:
    """Tandai kata huruf kecil yang tidak dikenal kamus sebagai 'perlu_dicek' (bukan kesalahan)."""
    prefiks = ("meng", "meny", "mem", "men", "me", "peng", "peny", "pem", "pen", "pe", "ber", "ter", "di", "ke", "se", "per")
    sufiks = ("kannya", "inya", "annya", "kan", "an", "i", "nya", "ku", "mu", "lah", "kah")

    def _dikenal_morfologi(kata: str) -> bool:
        if kata in kata_dasar:
            return True
        if "-" in kata:
            bagian = [b for b in kata.split("-") if b]
            if bagian and all(b in kata_dasar or _dikenal_morfologi(b) for b in bagian):
                return True
        kandidat_akar = [kata]
        for s in sufiks:
            if kata.endswith(s) and len(kata) - len(s) >= 3:
                kandidat_akar.append(kata[: -len(s)])
        for k in list(kandidat_akar):
            for p in prefiks:
                if k.startswith(p) and len(k) - len(p) >= 3:
                    kandidat_akar.append(k[len(p) :])
                    if p in ("meng", "peng"):
                        kandidat_akar.append("k" + k[len(p) :])
                    elif p in ("meny", "peny"):
                        kandidat_akar.append("s" + k[len(p) :])
                    elif p in ("mem", "pem"):
                        kandidat_akar.append("p" + k[len(p) :])
                    elif p in ("men", "pen"):
                        kandidat_akar.append("t" + k[len(p) :])
        return any(ak in kata_dasar for ak in kandidat_akar)

    for m in _RE_TOKEN_KATA.finditer(teks):
        token = m.group(0)
        # Abaikan kata berhuruf awal kapital (kemungkinan besar nama diri/istilah khusus)
        if token[0].isupper() or len(token) < 3:
            continue
        tok_low = token.lower()
        if tok_low in kamus_baku or _dikenal_morfologi(tok_low):
            continue
        if any(t.start <= m.start() < t.end or t.start < m.end() <= t.end for t in hasil):
            continue
        _tambah_temuan(
            hasil, spans, paragraf_id, teks, m.start(), m.end(), "",
            kategori="Perlu Dicek (Kamus)",
            id_aturan="KAMUS-PERLU-DICEK",
            rujukan="Kamus lokal & KBBI Daring",
            penjelasan=f"Kata '{token}' belum ada di kamus lokal; periksa apakah ini istilah teknis, serapan baru, atau salah ketik.",
            tingkat_keparahan="perlu_dicek",
            tingkat_yakin="rendah",
            sumber_lapis="kamus_cek",
            dapat_diterapkan_otomatis=False,
        )


def _deduplikasi_temuan(temuan_list: list[Temuan]) -> list[Temuan]:
    """Hapus temuan tumpang-tindih pada rentang yang sama dengan memprioritaskan aturan spesifik."""
    prioritas_keparahan = {"kesalahan": 3, "peringatan": 2, "saran": 1, "perlu_dicek": 0}

    def _skor(t: Temuan) -> tuple[int, int, int]:
        bukan_umum = 1 if t.id_aturan != "EXT-E-06" else 0
        return (prioritas_keparahan.get(t.tingkat_keparahan, 0), bukan_umum, -(t.end - t.start))

    terurut = sorted(temuan_list, key=lambda t: (t.start, -_skor(t)[0], -_skor(t)[1]))
    hasil: list[Temuan] = []
    for t in terurut:
        bentrok = False
        for idx, ada in enumerate(hasil):
            if t.start < ada.end and t.end > ada.start:
                bentrok = True
                if _skor(t) > _skor(ada):
                    hasil[idx] = t
                break
        if not bentrok:
            hasil.append(t)

    hasil.sort(key=lambda t: (t.paragraf_id, t.start, t.end))
    return hasil


def periksa_paragraf_lapis1(
    teks: str,
    paragraf_id: int = 1,
    rentang_miring: list[tuple[int, int]] | None = None,
    sertakan_perlu_dicek: bool = False,
    kamus_baku_path: str | None = None,
    kata_dasar_path: str | None = None,
    rentang_tambahan: list[tuple[int, int, str]] | None = None,
) -> list[Temuan]:
    """Periksa satu paragraf menggunakan aturan pasti Lapis 1 (tanpa LLM)."""
    if not teks or not teks.strip():
        return []

    spans = cari_span_terlindungi(
        teks,
        rentang_miring=rentang_miring,
        rentang_tambahan=rentang_tambahan,
    )
    kamus_baku = muat_kamus_baku(kamus_baku_path)
    kata_dasar = muat_kata_dasar(kata_dasar_path)

    hasil: list[Temuan] = []
    _cek_spasi_dan_tanda_baca(teks, paragraf_id, spans, hasil)
    _cek_huruf_kapital_awal_dan_anda(teks, paragraf_id, spans, hasil)
    _cek_frasa_dan_kata_terpola(teks, paragraf_id, spans, hasil)
    _cek_singkatan_angka_dan_satuan(teks, paragraf_id, spans, hasil)
    _cek_kamus_baku(teks, paragraf_id, spans, hasil, kamus_baku, kata_dasar)

    hasil = _deduplikasi_temuan(hasil)

    if sertakan_perlu_dicek:
        _cek_kata_perlu_dicek(teks, paragraf_id, spans, hasil, kamus_baku, kata_dasar)
        hasil.sort(key=lambda t: (t.paragraf_id, t.start, t.end))

    return hasil


def periksa_dokumen_lapis1(
    paragraf_list: list[str],
    lewati_daftar_pustaka: bool = True,
    sertakan_perlu_dicek: bool = False,
    rentang_miring_per_paragraf: dict[int, list[tuple[int, int]]] | None = None,
    rentang_tambahan_per_paragraf: dict[int, list[tuple[int, int, str]]] | None = None,
) -> list[Temuan]:
    """Periksa daftar paragraf dengan opsi melewati bagian Daftar Pustaka."""
    indeks_dapus = deteksi_rentang_daftar_pustaka(paragraf_list) if lewati_daftar_pustaka else set()
    semua_temuan: list[Temuan] = []

    for idx, teks in enumerate(paragraf_list):
        if idx in indeks_dapus:
            continue
        paragraf_id = idx + 1
        miring = rentang_miring_per_paragraf.get(paragraf_id) if rentang_miring_per_paragraf else None
        tambahan = rentang_tambahan_per_paragraf.get(paragraf_id) if rentang_tambahan_per_paragraf else None
        semua_temuan.extend(
            periksa_paragraf_lapis1(
                teks,
                paragraf_id=paragraf_id,
                rentang_miring=miring,
                sertakan_perlu_dicek=sertakan_perlu_dicek,
                rentang_tambahan=tambahan,
            )
        )

    return semua_temuan
