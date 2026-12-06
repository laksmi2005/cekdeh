# Cakupan Basis Aturan Cekdeh (EYD Edisi V)

Dokumen ini mencatat secara jujur peta cakupan aturan yang telah diekstrak dari sumber resmi ke dalam basis aturan terstruktur di `data/aturan/`, rencana pemeriksaan otomatis (Lapis 1 deterministik dan Lapis 2 kontekstual LLM), status implementasi saat ini, batasan sistem, serta poin-poin ambigu yang memerlukan konfirmasi pengguna.

## 1. Sumber Resmi & Ringkasan Basis Aturan

- **Sumber utama:** Keputusan Kepala Badan Pengembangan dan Pembinaan Bahasa, Kementerian Pendidikan, Kebudayaan, Riset, dan Teknologi **Nomor 0424/I/BS.00.01/2022** tentang *Ejaan Bahasa Indonesia yang Disempurnakan* (EYD Edisi V, ditetapkan 16 Agustus 2022) — berkas [SK_EYD_Edisi_V_16082022.pdf](file:///C:/Users/isnai/.gemini/antigravity/scratch/cekdeh/docs/SK_EYD_Edisi_V_16082022.pdf) (75 halaman).
- **Tambahan di luar EYD V:** Kaidah kalimat efektif dan kebakuan kata (Kelompok E, seluruhnya bertingkat keparahan `saran`).

| Berkas JSON | Kelompok | Rujukan EYD V | Jumlah Aturan | `penuh` | `sebagian` | `belum_otomatis` |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| [A_penggunaan_huruf.json](file:///C:/Users/isnai/.gemini/antigravity/scratch/cekdeh/data/aturan/A_penggunaan_huruf.json) | A. Penggunaan Huruf | Bab I (hlm. 4–16) | 38 | 2 | 27 | 9 |
| [B_penulisan_kata.json](file:///C:/Users/isnai/.gemini/antigravity/scratch/cekdeh/data/aturan/B_penulisan_kata.json) | B. Penulisan Kata | Bab II (hlm. 17–34) | 58 | 5 | 30 | 23 |
| [C_unsur_serapan.json](file:///C:/Users/isnai/.gemini/antigravity/scratch/cekdeh/data/aturan/C_unsur_serapan.json) | C. Penulisan Unsur Serapan | Bab IV (hlm. 56–75) | 100 | 0 | 75 | 25 |
| [D_tanda_baca.json](file:///C:/Users/isnai/.gemini/antigravity/scratch/cekdeh/data/aturan/D_tanda_baca.json) | D. Pemakaian Tanda Baca | Bab III (hlm. 35–55) + tipografi | 73 | 4 | 34 | 35 |
| [E_tambahan_non_ejaan.json](file:///C:/Users/isnai/.gemini/antigravity/scratch/cekdeh/data/aturan/E_tambahan_non_ejaan.json) | E. Tambahan di Luar Ejaan | Tata bahasa & KBBI | 6 | 0 | 6 | 0 |
| **Total** | **5 Kelompok** | — | **275** | **11** | **172** | **92** |

## 2. Status Implementasi (Tahap 5 Selesai)

> [!NOTE]
> - **Tahap 1 (Selesai):** Mesin pemeriksa deterministik **Lapis 1** (`checker/rules.py`), modul perlindungan teks (`checker/protect.py`), kamus lokal (`data/kamus/kata_baku.json` berisi **562 pasangan** dan `data/kamus/kata_dasar.txt` berisi **5.545 kata**), serta skrip evaluasi (`scripts/evaluasi_lapis1.py`).
> - **Tahap 2 (Selesai):** Modul baca/tulis `.docx` tingkat *run* (`checker/docx_io.py`) untuk mode komentar (`terapkan_komentar_docx`), mode perbaikan (`terapkan_perbaikan_docx`), dan ekspor CSV (`ekspor_temuan_csv`).
> - **Tahap 3 (Selesai):** Modul provider LLM terpisah (`checker/llm_provider.py` untuk Gemini API dengan `.env`, batas laju, dan *retry backoff* 429) serta pemeriksa kontekstual **Lapis 2** per paragraf (`checker/llm.py`) dengan pengiriman aturan relevan saja, validasi JSON + coba ulang 1x, penyaringan span terlindungi/halusinasi, serta pemisahan temuan keyakinan rendah dan saran kalimat efektif.
> - **Tahap 4 (Selesai):** Modul pengecekan KBBI per kata (`checker/kbbi.py`) dengan cache lokal (`data/cache/kbbi_cache.json`), pembatas laju (`>= 2` detik), dan pemeriksaan `robots.txt`. Karena `https://kbbi.kemendikdasmen.go.id/robots.txt` secara eksplisit melarang perayapan oleh `python-requests` dan `*bot*` (`Disallow: /`, `Crawl-delay: 100000`), mode daring berjalan sebagai **tautan langsung ke browser** (`https://kbbi.kemendikdasmen.go.id/entri/<kata>`) tanpa *scraping*.
> - **Tahap 5 (Selesai):** Perancangan tata letak antarmuka di FigCraft (`docs/ui_cekdeh.figcraft`, pratinjau `docs/ui_cekdeh.png`) dengan pedoman `antislop` dan kontras WCAG AA, tema Streamlit (`.streamlit/config.toml`), fungsi pembantu UI (`checker/ui_helpers.py`), aplikasi web Streamlit (`app.py`), serta panduan pengguna (`README.md`).
> - **Ringkasan status aturan di `data/aturan/*.json` (total 275 aturan):**
>   - `diimplementasikan_lapis_1`: **10** aturan
>   - `sebagian_lapis_1`: **11** aturan
>   - `sebagian_lapis_1_dan_2`: **4** aturan (`EYD5-II-B-1a`, `EYD5-II-D`, `EYD5-II-E-02`, `EYD5-II-E-03`)
>   - `diimplementasikan_lapis_2`: **50** aturan
>   - `belum_diimplementasikan`: **200** aturan (terutama aturan referensi/tata letak baris dan bagian yang mengandalkan kamus)

## 3. Matriks Cakupan Otomatis per Kelompok

### A. Penggunaan Huruf (Bab I — 38 aturan)

| ID / Rentang | Rujukan EYD V | Jenis Pemeriksaan | Rencana Cakupan Otomatis | Status Saat Ini | Batasan Jujur |
| --- | --- | --- | --- | --- | --- |
| `EYD5-I-A` s.d. `EYD5-I-E` (6 aturan) | Bab I.A–E (hlm. 4–7) | `referensi` | Belum bisa otomatis / Referensi | Terpetakan — belum diimplementasikan | Berisi inventaris abjad, vokal (plus diakritik opsional `ê`), konsonan, monoftong `eu`, diftong, dan digraf konsonan; tidak bisa diperiksa langsung tanpa kamus/fonetik. |
| `EYD5-I-F-01`, `EYD5-I-F-23a` | Bab I.F.1 & F.23 Catatan a (hlm. 7, 13) | `pasti` | Penuh — Lapis 1 | **Sudah — Lapis 1** | Huruf kapital awal kalimat dan kata *Anda*. Tetap mengecualikan singkatan bertitik (`a.n.`, `S.E.`, `dkk.`), angka desimal, URL, dan kutipan. |
| `EYD5-I-F-03`, `05`, `06`, `07`, `11`, `12`, `13`, `18`, `22`, `23c` | Bab I.F (hlm. 8–14) | `pasti_dan_konteks` | Sebagian — Lapis 1 + 2 | **Sudah — Lapis 2** (`06`, `07`, `11`, `13`, `18`, `23c`) | Pola tertutup (nama bulan/hari, satuan ukuran, nama agama, kekerabatan diikuti kata milik) bisa dicek; kasus ambigu ditangani Lapis 2. |
| `EYD5-I-F-02`, `04`, `08`, `09`, `10`, `14`–`17`, `19`–`21`, `23`, `23b` | Bab I.F (hlm. 7–14) | `konteks` | Kontekstual — Lapis 2 | **Sudah — Lapis 2** | Memerlukan pengenalan entitas bernama (nama orang, jabatan yang diikuti nama, sapaan, peristiwa sejarah, nama geografi, lembaga, judul). Nama orang dan lembaga dilindungi agar tidak diubah sepihak. |
| `EYD5-I-G-01`, `03`, `03a` | Bab I.G.1, G.3, G.3.a (hlm. 14–15) | `konteks` | Sebagian — Lapis 2 (+ inspeksi gaya `.docx`) | **Sudah — Lapis 2** | Pada `.docx`, gaya miring (`run.italic`) dibaca dan dihormati sebagai penanda istilah asing/judul. Pada teks polos tanpa format, hanya bisa memberi peringatan/saran. |
| `EYD5-I-G-02`, `EYD5-I-H-01`, `02` | Bab I.G.2, H.1–2 (hlm. 14–16) | `referensi` | Belum bisa otomatis / Referensi | Terpetakan — belum diimplementasikan | Penegasan huruf miring atau tebal adalah pilihan retoris penulis dan tata letak bab/subbab; tidak diubah otomatis. |

### B. Penulisan Kata (Bab II — 58 aturan)

| ID / Rentang | Rujukan EYD V | Jenis Pemeriksaan | Rencana Cakupan Otomatis | Status Saat Ini | Batasan Jujur |
| --- | --- | --- | --- | --- | --- |
| `EYD5-II-A` | Bab II.A (hlm. 17) | `referensi` | Belum bisa otomatis / Referensi | Terpetakan — belum diimplementasikan | Kaidah umum kata dasar ditulis mandiri. |
| `EYD5-II-E-01`, `F-04a`, `F-04b`, `G-08a`, `G-09`, `G-10` | Bab II.E.1, F.4a–b, G.8a, G.9–10 (hlm. 26–33) | `pasti` | Penuh — Lapis 1 (kecuali `G-08a` sebagian) | **Sudah — Lapis 1** (kecuali `G-08a` belum) | Partikel `-lah/-kah/-tah`, singkatan `dkk.`/`dll.`/`a.n.`/`s.d.`, bilangan tingkat (`ke-VII`, `ke 7`), angka + `-an` (`2000an`), dan gabungan angka huruf dasar (`duabelas`). |
| `EYD5-II-B-1a`–`1c`, `1e`, `2a`, `3a`, `3c`–`3e`, `D`, `E-02`–`04`, `F-01`, `03`, `04c`, `05`–`07`, `G-03`, `04`, `08b`, `H-01`, `I-01` | Bab II (hlm. 17–34) | `pasti_dan_konteks` | Sebagian — Lapis 1 + 2 | **Sudah — Lapis 1 + 2** (`1a`, `D`, `E-02`, `E-03`) & **Lapis 2** (`H-01`) | Pola jelas diperiksa deterministik di Lapis 1 (mis. `di jual`, `dimana`, `kekantor`, `dari pada`, `meski pun`, `apapun`, `Rp. 5.000`, `5 %`, angka di awal kalimat). Kasus homonim/ambigu (mis. `keluar` verba vs `ke luar`, `sekali pun` vs `sekalipun`) ditangani Lapis 2. |
| `EYD5-II-B-1d`, `2b`, `3b`, `F-02`, `G-02`, `H-02`, `I-02` | Bab II (hlm. 18–34) | `konteks` | Kontekstual — Lapis 2 (kecuali `3b`, `F-02` referensi) | **Sudah — Lapis 2** (`H-02`) | Membutuhkan analisis frasa/klausa (mis. *kau* mandiri vs terikat). |
| `EYD5-II-C-1a` s.d. `C-5` (14 aturan) & `G-01`, `05`–`07`, `11`, `12` | Bab II.C (hlm. 21–25) & II.G | `referensi` | Belum bisa otomatis / Referensi | Terpetakan — belum diimplementasikan | Pemenggalan kata pada akhir baris bergantung pada tata letak halaman cetak, bukan teks mengalir `.docx`/teks polos. |

### C. Penulisan Unsur Serapan (Bab IV — 100 aturan)

| ID / Rentang | Rujukan EYD V | Jenis Pemeriksaan | Rencana Cakupan Otomatis | Status Saat Ini | Batasan Jujur |
| --- | --- | --- | --- | --- | --- |
| `EYD5-IV-00` | Bab IV Pengantar (hlm. 56) | `konteks` | Sebagian — Lapis 2 | **Sudah — Lapis 2** | Membedakan unsur asing yang belum diserap (wajib miring) dan yang sudah diserap. Kaidah imbuhan serapan (`-is, -isasi, -ik, -if, -al, -tas, -asi`) dirujuk ke PUPI dan tidak ada di teks SK EYD V. |
| 37 aturan `pasti` (mis. `A-27`, `28`, `33`, `34`, `36`, `38`–`40`, `42`, `44`, `45`, `48`, `49`, `52`, `55`, `56`, `62`, `63`, `65`, `72`, `73`, `79`–`85`, `87`, `89`, `91`, `93`–`95`, `B-01`, `B-02`, `B-04`) | Bab IV.A & IV.B (hlm. 56–75) | `pasti` | Sebagian — Lapis 1 (berbasis kamus) | Terpetakan — belum diimplementasikan | Aturan konversi huruf serapan tidak boleh dijalankan sebagai *regex* buta karena berisiko merusak kata asli atau nama diri; pemeriksaannya dilakukan melalui pasangan terverifikasi di `data/kamus/kata_baku.json`. |
| 37 aturan `pasti_dan_konteks` (mis. `A-01`–`06`, `08`, `09`, `11`–`21`, `23`–`26`, `35`, `43`, `50`, `53`, `57`, `64`, `66`–`69`, `71`, `76`, `88`, `B-03`) | Bab IV.A & IV.B (hlm. 56–75) | `pasti_dan_konteks` | Sebagian — Lapis 1 + 2 | Terpetakan — belum diimplementasikan | Pasangan jelas masuk kamus lokal; kata teknis baru/serapan kontekstual (seperti pembedaan *massa* vs *masa*, atau istilah asing yang belum diserap) ditangani Lapis 2 atau ditandai *perlu dicek* lewat KBBI. |
| 25 aturan `referensi` (`A-07`, `10`, `22`, `29`–`32`, `37`, `41`, `46`, `47`, `51`, `54`, `58`–`61`, `70`, `74`, `75`, `77`, `78`, `86`, `90`, `92`) | Bab IV.A (hlm. 58–73) | `referensi` | Belum bisa otomatis / Referensi | Terpetakan — belum diimplementasikan | Kaidah retensi bentuk huruf/gugus konsonan (seperti `f tetap f`, `bl tetap bl`, `eu tetap eu`) dan padanan historis Arab/Sanskerta tanpa pola salah yang seragam. |

### D. Pemakaian Tanda Baca (Bab III + Tipografi — 73 aturan)

| ID / Rentang | Rujukan EYD V | Jenis Pemeriksaan | Rencana Cakupan Otomatis | Status Saat Ini | Batasan Jujur |
| --- | --- | --- | --- | --- | --- |
| `EYD5-III-A-05`, `TIPO-SPASI-01`, `02`, `03` | Bab III.A.5 (hlm. 37) & konvensi tipografi | `pasti` | Penuh — Lapis 1 | **Sudah — Lapis 1** (`TIPO-SPASI-01`–`03`) | Spasi ganda, spasi sebelum tanda baca penutup, tidak ada spasi sesudah tanda baca (mengecualikan desimal, ribuan, rasio, waktu, singkatan bertitik, URL/email), serta pola `1.)`/`a.)`. |
| 15 aturan `pasti_dan_konteks` (`A-01`, `04`, `06`, `09`, `10`; `B-02`, `05`, `08`, `11`; `E-02`, `05`, `07`; `F-03`; `I-01`; `J-01`) | Bab III (hlm. 35–51) | `pasti_dan_konteks` | Sebagian — Lapis 1 + 2 | **Sudah — Lapis 2** (`B-02`, `05`, `08`, `11`) | Pola koma di atas ditangani di Lapis 2; sisanya akan diperluas sesuai kebutuhan. |
| 22 aturan `konteks` (`A-02`, `08`, `11`; `B-01`, `03`, `04`, `06`, `07`, `09`, `10`, `12`–`14`; `C-01`–`03`; `D-01`, `02`; `G-01`; `H-01`; `J-02`; `O-01`) | Bab III (hlm. 35–55) | `konteks` | Kontekstual — Lapis 2 (sebagian besar `sebagian`, 3 opsional `belum_otomatis`) | **Sudah — Lapis 2** (`A-02`, `B-01`, `03`, `04`, `06`, `07`, `09`, `10`, `12`–`14`, `C-02`, `03`, `D-01`, `02`) | Pemakaian koma sebelum `dan`/`atau`, anak kalimat mendahului induk, keterangan aposisi vs pewatas, titik dua sesudah `meliputi:`/`yaitu:`, dan titik koma perincian kompleks ditangani Lapis 2. |
| 32 aturan `referensi` (`A-03`, `07`; `C-04`; `D-03`–`07`; `E-01`, `03`, `04`, `06`, `08`, `09`; `F-01`, `02`; `G-02`; `I-02`–`04`; `J-03`; `K-01`–`02`; `L-01`–`04`; `M-01`–`02`; `N-01`–`03`) | Bab III (hlm. 36–55) | `referensi` | Belum bisa otomatis / Referensi | Terpetakan — belum diimplementasikan | Bersifat opsional (`dapat digunakan`), tata letak baris, format daftar/drama/surat/hukum, atau berada di dalam rentang sitasi yang dilindungi. |

### E. Tambahan di Luar Ejaan (6 aturan — seluruhnya `saran`)

| ID | Deskripsi Singkat | Jenis Pemeriksaan | Rencana Cakupan Otomatis | Status Saat Ini | Batasan Jujur |
| --- | --- | --- | --- | --- | --- |
| `EXT-E-01` | Subjek ganda / subjek terhalang preposisi | `konteks` | Sebagian — Lapis 2 (`saran`) | **Sudah — Lapis 2** (`saran`) | Hanya berupa saran terpisah; tidak pernah diterapkan otomatis. |
| `EXT-E-02` | Kata mubazir / pleonasme | `pasti_dan_konteks` | Sebagian — Lapis 1 + 2 (`saran`) | **Sudah — Lapis 2** (`saran`) | Saran terpisah dari Lapis 2; tidak pernah diterapkan otomatis. |
| `EXT-E-03` | Ketidakparalelan unsur perincian | `konteks` | Sebagian — Lapis 2 (`saran`) | **Sudah — Lapis 2** (`saran`) | Saran terpisah dari Lapis 2; tidak pernah diterapkan otomatis. |
| `EXT-E-04` | Pemakaian *di mana* dan *yang mana* sebagai kata sambung | `pasti_dan_konteks` | Sebagian — Lapis 1 + 2 (`saran`) | **Sudah — Lapis 2** (`saran`) | Mengecualikan kalimat tanya langsung/tak langsung yang sah. |
| `EXT-E-05` | Pemakaian *daripada* vs *dari pada* | `pasti_dan_konteks` | Sebagian — Lapis 1 + 2 (`saran`) | **Sudah — Lapis 2** (`saran`) | *Dari pada* terpisah juga ditangani di Lapis 1 (`EYD5-II-B-3e`); pemakaian *daripada* untuk penanda milik disarankan perbaikannya tanpa paksaan. |
| `EXT-E-06` | Kata tidak baku (kamus lokal & KBBI) | `pasti` | Sebagian — Lapis 1 (`saran`, terkonfirmasi) | **Sebagian — Lapis 1** | Kata yang tidak ada di kamus lokal tidak otomatis dianggap salah (melainkan ditandai `perlu_dicek` bila opsi diaktifkan). |

## 4. Batasan Sistem yang Disengaja (Prinsip Konservatif)

Untuk menjaga akurasi dan tidak merusak isi atau gaya penulis:
1. **Perlindungan Teks (*Protected Spans*):** Kutipan langsung dalam tanda petik, URL, alamat email, sitasi akademik seperti `(Nama, 2020)`, nama orang dan lembaga, kode atau rumus, serta daftar pustaka (opsi *lewati daftar pustaka* aktif secara bawaan) tidak akan diubah isinya.
2. **Penghormatan Gaya Miring:** Teks yang sudah berformat miring di `.docx` dihormati sebagai penanda istilah asing/daerah atau judul karya.
3. **Keyakinan Rendah & Saran Kalimat Efektif:** Temuan LLM dengan `tingkat_yakin: "rendah"` dan saran kalimat efektif (`EXT-E-01` s.d. `EXT-E-05`) ditampilkan terpisah dan tidak pernah diterapkan otomatis.
4. **Kata Tak Dikenal:** Kata di luar kamus lokal tidak langsung divonis salah karena bisa berupa nama orang, istilah teknis bidang ilmu, atau serapan baru.

## 5. Keputusan Pengguna atas Poin Ambigu EYD V (Terkonfirmasi)

Enam poin dari membaca langsung [SK_EYD_Edisi_V_16082022.pdf](file:///C:/Users/isnai/.gemini/antigravity/scratch/cekdeh/docs/SK_EYD_Edisi_V_16082022.pdf) telah dikonfirmasi pengguna dan diterapkan pada Tahap 1:

1. **Akhiran unsur serapan (`-is`, `-isasi`, `-ik`, `-if`, `-al`, `-tas`, `-asi`):** Ditangani lewat Bab IV EYD V + pasangan terkurasi di `data/kamus/kata_baku.json`.
2. **Penulisan waktu (`01.35.20` vs `01:35:20`):** Keduanya dibiarkan sah sesuai EYD V (III.A.7 dan III.D.6) tanpa memicu peringatan.
3. **Bentuk terikat `maha-` untuk Tuhan:** Mengikuti EYD V Bab II.B.1.e secara ketat — ditulis terpisah dengan huruf awal kapital (*Yang Maha Esa*, *Tuhan Yang Maha Kuasa*).
4. **Anomali cetak di PDF sumber:** Mengikuti bunyi kaidah resmi (`S.I.P.` bertitik) dan mencatat salah cetak `rumus Phytagoras` serta `S.I.P` di basis aturan.
5. **Tanda pisah pada rentang angka/tahun (`2019-2022`):** Dilewati di Lapis 1 agar tidak menimbulkan kebisingan berlebih pada naskah mahasiswa.
6. **Tingkat keparahan kata tidak baku (`EXT-E-06`):** Tetap bertingkat `saran` (dengan `tingkat_yakin: "tinggi"` di Lapis 1).
