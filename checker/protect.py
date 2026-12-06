"""Modul perlindungan teks agar bagian sensitif naskah tidak rusak."""

from __future__ import annotations

import re

from checker.models import SpanTerlindungi

# Blok kode markdown dan kode inline
_RE_CODE_BLOCK = re.compile(r"```[\s\S]*?```")
_RE_INLINE_CODE = re.compile(r"`[^`\n]+`")

# Rumus LaTeX / matematika ($$...$$ atau $...$ yang tidak diawali mata uang seperti US$3,50 / $10)
_RE_MATH_BLOCK = re.compile(r"\$\$[\s\S]*?\$\$")
_RE_MATH_INLINE = re.compile(
    r"(?<![A-Za-z0-9\\])\$(?!\d+(?:[.,]\d+)?(?:\b|[^\w$]))([^\$\n]+?)(?<!\\)\$"
)

# URL (http/https, www., atau domain seperti kbbi.kemendikdasmen.go.id, paktani.com)
_RE_URL_PROTO = re.compile(r"(?:https?://|www\.)[^\s<>\"'\]\)]+")
_RE_BARE_DOMAIN = re.compile(
    r"\b(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+"
    r"(?:go\.id|ac\.id|or\.id|co\.id|sch\.id|web\.id|net\.id|id|com|org|net|edu|gov|io|ai)\b"
    r"(?:/[^\s<>\"'\]\)]*)?",
    re.IGNORECASE,
)

# Alamat email
_RE_EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")

# Sitasi dalam tanda kurung atau kurung siku (gaya APA/MLA/Chicago/IEEE)
_RE_CITATION_PAREN = re.compile(
    r"\((?:[A-Z][A-Za-zÀ-ÿ'’.-]+(?:\s+(?:dkk\.|et\s+al\.|dan|&|[A-Z][A-Za-zÀ-ÿ'’.-]+))*,\s*\d{4}[a-z]?"
    r"(?:,\s*(?:hlm\.|hal\.|p\.|pp\.)\s*\d+(?:\s*[-–—]\s*\d+)?)?"
    r"(?:\s*:\s*\d+(?:\s*[-–—]\s*\d+)?)?"
    r"(?:\s*;\s*[A-Z][A-Za-zÀ-ÿ'’.-]+(?:\s+(?:dkk\.|et\s+al\.|dan|&|[A-Z][A-Za-zÀ-ÿ'’.-]+))*,\s*\d{4}[a-z]?"
    r"(?:,\s*(?:hlm\.|hal\.|p\.|pp\.)\s*\d+(?:\s*[-–—]\s*\d+)?)?"
    r"(?:\s*:\s*\d+(?:\s*[-–—]\s*\d+)?)?)*)\)"
)
_RE_CITATION_IEEE = re.compile(r"\[\d+(?:\s*(?:[-–—]|,)\s*\d+)*\]")

# Kutipan langsung berpasangan dalam satu paragraf ("..." atau “...”)
_RE_QUOTE_STRAIGHT = re.compile(r'"[^"\n]+"')
_RE_QUOTE_CURLY = re.compile(r"“[^”\n]+”")

# Tajuk daftar pustaka yang umum pada karya ilmiah mahasiswa
_RE_HEADING_DAPUS = re.compile(
    r"^\s*(?:[IVXLCDM\d]+(?:\.\d+)*\.?\s+)?"
    r"(?:daftar\s+pustaka|daftar\s+rujukan|referensi|kepustakaan|bibliografi)\s*$",
    re.IGNORECASE,
)
_RE_HEADING_LAMPIRAN = re.compile(
    r"^\s*(?:[IVXLCDM\d]+\.?\s+)?lampiran(?:\s+[A-Z0-9]+)?\b",
    re.IGNORECASE,
)

_TRAILING_URL_PUNCT = ".,;:!?)"


def _trim_url_match(teks: str, start: int, end: int) -> tuple[int, int]:
    """Pangkas tanda baca penutup di akhir URL agar titik kalimat tidak ikut terlindungi."""
    while end > start and teks[end - 1] in _TRAILING_URL_PUNCT:
        if teks[end - 1] == ")" and teks[start:end].count("(") >= teks[start:end].count(")"):
            break
        end -= 1
    return start, end


def cari_span_terlindungi(
    teks: str,
    rentang_miring: list[tuple[int, int]] | None = None,
    rentang_tambahan: list[tuple[int, int, str]] | None = None,
) -> list[SpanTerlindungi]:
    """Temukan seluruh rentang teks yang harus dilindungi dari perubahan otomatis."""
    if not teks:
        return []

    spans: list[SpanTerlindungi] = []

    for m in _RE_CODE_BLOCK.finditer(teks):
        spans.append(SpanTerlindungi(m.start(), m.end(), "kode", m.group(0)))

    for m in _RE_INLINE_CODE.finditer(teks):
        spans.append(SpanTerlindungi(m.start(), m.end(), "kode", m.group(0)))

    for m in _RE_MATH_BLOCK.finditer(teks):
        spans.append(SpanTerlindungi(m.start(), m.end(), "rumus", m.group(0)))

    for m in _RE_MATH_INLINE.finditer(teks):
        spans.append(SpanTerlindungi(m.start(), m.end(), "rumus", m.group(0)))

    for m in _RE_EMAIL.finditer(teks):
        spans.append(SpanTerlindungi(m.start(), m.end(), "email", m.group(0)))

    for m in _RE_URL_PROTO.finditer(teks):
        s, e = _trim_url_match(teks, m.start(), m.end())
        if e > s:
            spans.append(SpanTerlindungi(s, e, "url", teks[s:e]))

    for m in _RE_BARE_DOMAIN.finditer(teks):
        s, e = _trim_url_match(teks, m.start(), m.end())
        # Jangan tumpang-tindih dengan bagian domain dari email
        if s > 0 and teks[s - 1] == "@":
            continue
        if e > s:
            spans.append(SpanTerlindungi(s, e, "url", teks[s:e]))

    for m in _RE_CITATION_PAREN.finditer(teks):
        spans.append(SpanTerlindungi(m.start(), m.end(), "sitasi", m.group(0)))

    for m in _RE_CITATION_IEEE.finditer(teks):
        spans.append(SpanTerlindungi(m.start(), m.end(), "sitasi", m.group(0)))

    for m in _RE_QUOTE_STRAIGHT.finditer(teks):
        spans.append(SpanTerlindungi(m.start(), m.end(), "kutipan", m.group(0)))

    for m in _RE_QUOTE_CURLY.finditer(teks):
        spans.append(SpanTerlindungi(m.start(), m.end(), "kutipan", m.group(0)))

    if rentang_miring:
        panjang = len(teks)
        for s, e in rentang_miring:
            s_clamp = max(0, min(s, panjang))
            e_clamp = max(0, min(e, panjang))
            if e_clamp > s_clamp:
                spans.append(SpanTerlindungi(s_clamp, e_clamp, "miring", teks[s_clamp:e_clamp]))

    if rentang_tambahan:
        panjang = len(teks)
        for s, e, jenis in rentang_tambahan:
            s_clamp = max(0, min(s, panjang))
            e_clamp = max(0, min(e, panjang))
            if e_clamp > s_clamp:
                spans.append(SpanTerlindungi(s_clamp, e_clamp, jenis, teks[s_clamp:e_clamp]))

    spans.sort(key=lambda sp: (sp.start, -sp.end))
    return spans


def apakah_terlindungi(
    start: int,
    end: int,
    spans: list[SpanTerlindungi],
    kecualikan_jenis: set[str] | None = None,
) -> bool:
    """Kembalikan True jika rentang [start, end) bersinggungan dengan span terlindungi."""
    for sp in spans:
        if kecualikan_jenis and sp.jenis in kecualikan_jenis:
            continue
        if start < sp.end and end > sp.start:
            return True
    return False


def deteksi_rentang_daftar_pustaka(paragraf_list: list[str]) -> set[int]:
    """Deteksi indeks paragraf (0-based) yang termasuk bagian Daftar Pustaka."""
    indeks_dapus: set[int] = set()
    sedang_di_dapus = False

    for idx, teks in enumerate(paragraf_list):
        bersih = teks.strip()
        if not sedang_di_dapus:
            if _RE_HEADING_DAPUS.match(bersih):
                sedang_di_dapus = True
                indeks_dapus.add(idx)
        else:
            if _RE_HEADING_LAMPIRAN.match(bersih):
                sedang_di_dapus = False
            else:
                indeks_dapus.add(idx)

    return indeks_dapus
