# Cekdeh - Cek Tulisanmu Dulu, Deh

Cekdeh adalah aplikasi web lokal berbahasa Indonesia untuk memeriksa ejaan dan penulisan naskah `.docx` atau teks mahasiswa berdasarkan **EYD Edisi V** (Keputusan Kepala Badan Pengembangan dan Pembinaan Bahasa No. 0424/I/BS.00.01/2022) serta kamus kata baku lokal.

Prinsip utama Cekdeh bersifat konservatif: **lebih baik melewatkan satu kesalahan yang meragukan daripada mengubah tulisan yang sebenarnya sudah benar.** Setiap temuan menyertakan ID aturan, rujukan EYD V atau KBBI, penjelasan singkat, dan tingkat keyakinan agar penulis selalu memegang kendali penuh.

## Fitur Utama

- **Pemeriksaan Dua Lapis:**
  - **Lapis 1 (Aturan Pasti, Offline):** Berjalan cepat dan deterministik tanpa koneksi internet untuk spasi ganda, spasi tanda baca, huruf kapital awal kalimat dan kata *Anda*, kata tidak baku dari kamus lokal (562 pasangan), pola kata depan `di`/`ke`/`dari` dan awalan `di-` yang jelas, bentuk ulang tanpa tanda hubung, penulisan persen dan satuan, serta angka di awal kalimat.
  - **Lapis 2 (Konteks LLM, Opsional):** Mengirim teks per paragraf ke Gemini API sambil menyertakan aturan relevan dari `data/aturan/*.json` saja untuk hal kontekstual (koma, titik koma, titik dua, huruf miring istilah asing/ilmiah, huruf kapital entitas, `di-`/`ke-` ambigu, serta saran kalimat efektif terpisah).
- **Mode Offline dan Transparansi Privasi:** Opsi **"Hanya lapis aturan (offline)"** aktif secara bawaan sehingga nol data dikirim keluar komputer. Saat Lapis 2 diaktifkan, tersedia peringatan privasi, progres per paragraf, pembatasan laju (4,2 detik/paragraf), dan *retry backoff* untuk HTTP 429.
- **Perlindungan Teks Otomatis:** Tidak mengubah kutipan langsung dalam tanda petik, URL, alamat email, sitasi seperti `(Nama, 2020)`, nama orang/lembaga, kode/rumus, teks yang sudah bergaya miring di `.docx`, serta Daftar Pustaka (opsi **"Lewati daftar pustaka"** aktif secara bawaan).
- **Dua Mode Unduh `.docx` dan Laporan `.csv`:**
  - **Mode A (Komentar saja):** Menyematkan seluruh temuan sebagai komentar Word tanpa mengubah satu huruf pun di naskah asli.
  - **Mode B (Saran diterima diterapkan):** Mengubah teks langsung pada tingkat *run* (menangani kata yang terpecah di beberapa *run*) sambil mempertahankan format tebal, miring, warna, judul, tabel, gambar, header, footer, dan nomor halaman.
  - **Laporan `.csv`:** Berformat UTF-8 BOM agar rapi dibuka di Microsoft Excel.
- **Integrasi KBBI per Kata yang Sopan:** Memeriksa kamus dan cache lokal (`data/cache/kbbi_cache.json`) serta menyediakan tombol tautan langsung ke entri KBBI Daring (`https://kbbi.kemendikdasmen.go.id/entri/<kata>`). Cekdeh tidak melakukan *scraping* otomatis karena `robots.txt` KBBI Daring melarang `python-requests` (`Disallow: /`) dan `*bot*`.

## Cara Instalasi

Pastikan Python **3.10 ke atas** sudah terpasang di komputer Anda.

1. Masuk ke folder proyek Cekdeh:
   ```powershell
   cd C:\Users\isnai\.gemini\antigravity\scratch\cekdeh
   ```
2. Buat virtual environment (lewati jika `.venv` sudah ada):
   ```powershell
   python -m venv .venv
   ```
3. Aktifkan virtual environment:
   - **Windows PowerShell:**
     ```powershell
     .\.venv\Scripts\Activate.ps1
     ```
   - **Windows CMD:**
     ```cmd
     .venv\Scripts\activate.bat
     ```
   - **macOS / Linux:**
     ```bash
     source .venv/bin/activate
     ```
4. Pasang dependensi:
   ```powershell
   pip install -r requirements.txt
   ```

## Konfigurasi API Key Gemini (Opsional untuk Lapis 2)

Jika Anda hanya memakai **mode offline (Lapis 1)**, Anda tidak perlu mengisi API key sama sekali. Jika ingin mengaktifkan pemeriksaan kontekstual **Lapis 2**:

1. Salin berkas `.env.example` menjadi `.env`:
   ```powershell
   Copy-Item .env.example .env
   ```
2. Buka `.env` dan isi kunci API Gemini serta nama modelnya:
   ```env
   GEMINI_API_KEY=isi_api_key_asli_anda_di_sini
   GEMINI_MODEL=gemini-2.5-flash
   ```
3. Jangan pernah membagikan atau mengunggah berkas `.env` (sudah terdaftar di `.gitignore`).

## Cara Menjalankan dan Menggunakan Cekdeh

Jalankan server web lokal Streamlit:

```powershell
streamlit run app.py
```

Setelah terbuka di browser:
1. Di bilah samping kiri, tentukan apakah ingin memakai **Hanya lapis aturan (offline)** atau mengaktifkan **Lapis 2 (LLM)** beserta kategori yang diinginkan.
2. Pilih tab **Unggah berkas .docx** atau **Tempel teks**, lalu klik **Periksa berkas .docx** / **Periksa teks**.
3. Tinjau hasil di tabel dan kartu tinjauan. Anda bisa menyaring per kategori/keyakinan/status, memakai **Terima** / **Tolak**, **Terima semua yang yakin tinggi** (khusus temuan utama yang aman), atau mengecek kata lewat tombol **Cek di KBBI**.
4. Unduh hasil sebagai **`.docx` (Komentar saja)**, **`.docx` (Saran diterima diterapkan)**, atau **laporan `.csv`**.

Catatan: Temuan berkeyakinan **rendah**, **Saran Kalimat Efektif**, dan **Kata Perlu Dicek** dipisahkan pada tab tersendiri dan tidak pernah diterapkan otomatis oleh aksi massal.

## Cara Menambah Kata Baku Sendiri

Anda dapat memperluas kosakata pemeriksa kapan saja tanpa menyentuh kode Python:

1. **Pasangan kata tidak baku -> baku (`data/kamus/kata_baku.json`):**
   Tambahkan entri di bawah kunci `"pasangan"` dengan kata tidak baku (huruf kecil) sebagai kunci:
   ```json
   "resiko": {
     "baku": "risiko",
     "kategori": "serapan",
     "rujukan": "KBBI / EYD V"
   }
   ```
   Hindari menambahkan kata homonim yang sah pada konteks lain (seperti *massa* vs *masa*, atau *sanksi* vs *sangsi*) ke daftar ganti otomatis Lapis 1.
2. **Daftar kata baku yang dikenal (`data/kamus/kata_dasar.txt`):**
   Tambahkan satu kata baku per baris (huruf kecil) agar tidak ditandai sebagai "perlu dicek" ketika opsi tersebut aktif.

## Pengujian dan Evaluasi Akurasi

Jalankan seluruh unit test dengan `pytest`:

```powershell
pytest -v
```

Jalankan evaluasi presisi dan recall Lapis 1 pada set uji di `tests/data_uji_lapis1.json`:

```powershell
python scripts/evaluasi_lapis1.py
```

## Struktur Proyek

```text
cekdeh/
├── app.py                     # Antarmuka web Streamlit
├── requirements.txt           # Daftar dependensi Python
├── .env.example               # Contoh konfigurasi GEMINI_API_KEY & GEMINI_MODEL
├── .streamlit/config.toml     # Tema kertas naskah untuk Streamlit
├── checker/
│   ├── __init__.py            # Ekspor API publik paket checker
│   ├── models.py              # Dataclass SpanTerlindungi dan Temuan
│   ├── protect.py             # Perlindungan kutipan, URL, sitasi, kode, daftar pustaka
│   ├── rules.py               # Mesin pemeriksa Lapis 1 (aturan pasti + kamus)
│   ├── docx_io.py             # Baca/tulis .docx tingkat run (Mode A, Mode B, CSV)
│   ├── llm_provider.py        # Modul provider Gemini API (rate limit + backoff 429)
│   ├── llm.py                 # Mesin pemeriksa Lapis 2 kontekstual per paragraf
│   ├── kbbi.py                # Pemeriksaan KBBI lokal, cache, robots.txt, tautan browser
│   └── ui_helpers.py          # Fungsi pembantu UI yang dapat diuji terpisah
├── data/
│   ├── aturan/                # 275 aturan EYD V & tambahan dalam 5 berkas JSON
│   ├── cache/                 # Cache lokal hasil cek KBBI
│   └── kamus/                 # kata_baku.json dan kata_dasar.txt
├── docs/
│   ├── CAKUPAN.md             # Peta cakupan aturan dan batasan jujur
│   ├── ui_cekdeh.figcraft     # Rancangan tata letak UI di FigCraft
│   └── ui_cekdeh.png          # Pratinjau visual tata letak dari FigCraft
├── scripts/
│   └── evaluasi_lapis1.py     # Skrip pengukur presisi, recall, dan F1 Lapis 1
└── tests/                     # Set uji pytest untuk rules, protect, docx_io, llm, kbbi, ui
```

Detail pemetaan seluruh 275 aturan EYD Edisi V dan batasannya tercatat jujur di [docs/CAKUPAN.md](docs/CAKUPAN.md).
