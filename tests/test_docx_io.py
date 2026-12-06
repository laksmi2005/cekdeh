"""Unit test untuk pembacaan/penulisan .docx tingkat run dan ekspor CSV."""

from __future__ import annotations

import base64
import csv
import io

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, RGBColor

from checker.docx_io import (
    baca_docx,
    ekspor_temuan_csv,
    periksa_docx_lapis1,
    terapkan_komentar_docx,
    terapkan_perbaikan_docx,
)
from checker.rules import periksa_paragraf_lapis1

# PNG valid 1x1 piksel transparan untuk uji pelestarian gambar di .docx
_PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


def _tambah_field_halaman(paragraph) -> None:
    """Sisipkan field nomor halaman Word (PAGE) ke paragraf footer."""
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_sep)
    run._r.append(fld_end)


def _buat_docx_uji() -> bytes:
    """Bangun dokumen .docx sintetis lengkap (heading, bold/warna, split run, gambar, tabel, header/footer)."""
    doc = Document()

    # Header & Footer dengan nomor halaman
    header = doc.sections[0].header
    header.paragraphs[0].text = "Tugas Akhir - Fakultas Teknik"
    footer = doc.sections[0].footer
    fp = footer.paragraphs[0]
    fp.add_run("Halaman ")
    _tambah_field_halaman(fp)

    # Paragraf 1: Heading 1
    doc.add_heading("BAB I PENDAHULUAN", level=1)

    # Paragraf 2: Kata "aktifitas" terpecah ke dalam 3 run dengan format bold + warna biru
    p2 = doc.add_paragraph()
    p2.add_run("Penelitian ini mengamati ")
    r_ak = p2.add_run("ak")
    r_ak.bold = True
    r_ak.font.color.rgb = RGBColor(0x11, 0x44, 0x88)
    r_tif = p2.add_run("tif")
    r_tif.bold = True
    r_tif.font.color.rgb = RGBColor(0x11, 0x44, 0x88)
    r_itas = p2.add_run("itas")
    r_itas.bold = True
    r_itas.font.color.rgb = RGBColor(0x11, 0x44, 0x88)
    p2.add_run(" mahasiswa di kampus.")

    # Paragraf 3: Teks mengandung istilah miring yang harus dihormati + gambar inline
    p3 = doc.add_paragraph()
    p3.add_run("Metode ")
    r_miring = p3.add_run("survey")
    r_miring.italic = True
    p3.add_run(" dipakai dan resiko dicatat. ")
    p3.add_run().add_picture(io.BytesIO(_PNG_1X1), width=Inches(0.5))

    # Tabel 2x2 dengan kesalahan di salah satu sel (menjadi paragraf 4-7)
    tbl = doc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Komponen"
    tbl.cell(0, 1).text = "Keterangan"
    tbl.cell(1, 0).text = "Data"
    tbl.cell(1, 1).text = "Diambil di apotik pusat."

    # Paragraf 8-9: Bagian Daftar Pustaka
    doc.add_paragraph("Daftar Pustaka")
    doc.add_paragraph("Penulis. 2021. Analisa Resiko Apotik.")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_baca_docx_paragraf_tabel_dan_rentang_miring():
    docx_bytes = _buat_docx_uji()
    daftar = baca_docx(docx_bytes)

    assert len(daftar) == 9
    assert daftar[0].lokasi == "body"
    assert daftar[0].gaya == "Heading 1"
    assert daftar[0].teks == "BAB I PENDAHULUAN"

    assert daftar[1].teks == "Penelitian ini mengamati aktifitas mahasiswa di kampus."
    assert daftar[2].rentang_miring == [(7, 13)]  # "survey"

    lokasi_tabel = [p for p in daftar if p.lokasi == "tabel"]
    assert len(lokasi_tabel) == 4
    assert lokasi_tabel[-1].teks == "Diambil di apotik pusat."


def test_mode_komentar_tidak_mengubah_teks_dan_format_utuh():
    docx_bytes = _buat_docx_uji()
    paragraf_awal, temuan = periksa_docx_lapis1(docx_bytes, lewati_daftar_pustaka=True)
    assert len(temuan) >= 3  # aktifitas, resiko, apotik

    hasil_bytes, ringkasan = terapkan_komentar_docx(docx_bytes, temuan)
    assert ringkasan.jumlah_diterapkan == len(temuan)
    assert ringkasan.jumlah_dilewati == 0

    # Buka ulang dokumen hasil komentar
    doc_hasil = Document(io.BytesIO(hasil_bytes))
    paragraf_sesudah = baca_docx(hasil_bytes)

    # Teks tidak boleh berubah sedikit pun pada Mode A
    assert [p.teks for p in paragraf_sesudah] == [p.teks for p in paragraf_awal]

    # Komentar Word tersimpan di comments.xml dengan author "Cekdeh"
    komentar = list(doc_hasil.comments)
    assert len(komentar) == len(temuan)
    assert all(k.author == "Cekdeh" for k in komentar)
    isi_gabungan = "\n".join(k.text for k in komentar)
    assert "aktivitas" in isi_gabungan
    assert "risiko" in isi_gabungan
    assert "apotek" in isi_gabungan

    # Penanda commentRangeStart/End terpasang di XML paragraf dan tabel
    xml_body = doc_hasil.element.body.xml
    assert "w:commentRangeStart" in xml_body
    assert "w:commentRangeEnd" in xml_body

    # Format, gambar, tabel, header, footer, dan field PAGE tetap utuh
    assert doc_hasil.paragraphs[0].style.name == "Heading 1"
    assert doc_hasil.paragraphs[2].runs[1].italic is True
    assert len(doc_hasil.inline_shapes) == 1
    assert len(doc_hasil.tables) == 1
    assert doc_hasil.sections[0].header.paragraphs[0].text == "Tugas Akhir - Fakultas Teknik"
    assert "PAGE" in doc_hasil.sections[0].footer.paragraphs[0]._p.xml


def test_mode_perbaikan_tangani_kata_terpecah_dan_format_utuh():
    docx_bytes = _buat_docx_uji()
    _, temuan = periksa_docx_lapis1(docx_bytes, lewati_daftar_pustaka=True)

    # Terima hanya "aktifitas" dan "apotik", tolak "resiko" untuk memverifikasi seleksi
    diterima = [t for t in temuan if t.teks_asli in {"aktifitas", "apotik"}]
    assert len(diterima) == 2

    hasil_bytes, ringkasan = terapkan_perbaikan_docx(docx_bytes, diterima)
    assert ringkasan.jumlah_diterapkan == 2
    assert ringkasan.jumlah_dilewati == 0

    doc_hasil = Document(io.BytesIO(hasil_bytes))
    p2 = doc_hasil.paragraphs[1]
    assert p2.text == "Penelitian ini mengamati aktivitas mahasiswa di kampus."
    # Format bold dan warna pada run pertama kata terpecah harus tetap terjaga
    assert p2.runs[1].bold is True
    assert p2.runs[1].font.color.rgb == RGBColor(0x11, 0x44, 0x88)

    # "resiko" tidak diterima, jadi harus tetap seperti aslinya; huruf miring "survey" tetap miring
    p3 = doc_hasil.paragraphs[2]
    assert "resiko" in p3.text
    assert p3.runs[1].italic is True

    # Perbaikan di dalam sel tabel berhasil diterapkan
    assert doc_hasil.tables[0].cell(1, 1).text == "Diambil di apotek pusat."

    # Gambar, header, footer, dan nomor halaman tetap utuh
    assert len(doc_hasil.inline_shapes) == 1
    assert doc_hasil.sections[0].header.paragraphs[0].text == "Tugas Akhir - Fakultas Teknik"
    assert "PAGE" in doc_hasil.sections[0].footer.paragraphs[0]._p.xml


def test_mode_perbaikan_banyak_edit_satu_paragraf_tanpa_geser_offset():
    doc = Document()
    doc.add_paragraph("Analisa  resiko di jual di apotik,juga.")
    buf = io.BytesIO()
    doc.save(buf)
    awal = buf.getvalue()

    _, temuan = periksa_docx_lapis1(awal)
    assert len(temuan) == 6

    hasil_bytes, ringkasan = terapkan_perbaikan_docx(awal, temuan)
    assert ringkasan.jumlah_diterapkan == 6
    doc_hasil = Document(io.BytesIO(hasil_bytes))
    assert doc_hasil.paragraphs[0].text == "Analisis risiko dijual di apotek, juga."


def test_docx_hormati_huruf_miring_dan_daftar_pustaka():
    docx_bytes = _buat_docx_uji()
    _, temuan_skip = periksa_docx_lapis1(docx_bytes, lewati_daftar_pustaka=True)
    kata_skip = {t.teks_asli for t in temuan_skip}
    assert "survey" not in kata_skip
    assert "Analisa" not in kata_skip

    _, temuan_semua = periksa_docx_lapis1(docx_bytes, lewati_daftar_pustaka=False)
    kata_semua = {t.teks_asli for t in temuan_semua}
    assert "Analisa" in kata_semua


def test_ekspor_temuan_csv_utf8_sig():
    temuan = periksa_paragraf_lapis1("Aktifitas di apotik perlu ijin.")
    csv_bytes = ekspor_temuan_csv(temuan, status_per_indeks={0: "diterima", 1: "ditolak"})
    assert csv_bytes.startswith(b"\xef\xbb\xbf")

    teks = csv_bytes.decode("utf-8-sig")
    baris = list(csv.DictReader(io.StringIO(teks)))
    assert len(baris) == len(temuan)
    assert baris[0]["teks_asli"] == "Aktifitas"
    assert baris[0]["teks_saran"] == "Aktivitas"
    assert baris[0]["status"] == "diterima"
    assert baris[1]["status"] == "ditolak"
