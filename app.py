"""Antarmuka web lokal Cekdeh - Cek Tulisanmu Dulu, Deh."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any

import streamlit as st

from checker import (
    ALASAN_MODE_TAUTAN,
    KATEGORI_LAPIS2,
    HasilCekKBBI,
    HasilLapis2,
    LLMConfigError,
    LLMError,
    LLMRateLimitError,
    LLMRequestError,
    ParagrafDocx,
    Temuan,
    buat_provider_default,
    cek_kata_kbbi,
    ekspor_temuan_csv,
    periksa_docx_lapis1,
    periksa_dokumen_lapis1,
    periksa_dokumen_lapis2,
    simpan_hasil_manual_kbbi,
    terapkan_komentar_docx,
    terapkan_perbaikan_docx,
)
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

_CONTOH_TEKS_MAHASISWA = (
    "Bab 1 Pendahuluan\n"
    "Penelitian ini menggunakan analisa kuantitatif untuk mengukur resiko pembelajaran daring di kampus. "
    "Data dikumpulkan dari dua belas responden,namun hasil awal masih perlu di periksa ulang  secara berkala.\n"
    "Selain itu, mahasiswa diharapkan mampu mengaplikasikan metode tersebut dengan tingkat keberhasilan 80 %. "
    "Untuk informasi lebih lanjut silakan lihat \"data aktifitas kampus\" atau kunjungi https://contoh.ac.id/panduan."
)

_HALAMAN_PER_TAB = 15


def _suntik_css() -> None:
    """Suntikkan gaya editorial kertas naskah dan tinta koreksi dengan kontras WCAG AA."""
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;600&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,600;8..60,700&display=swap');

        :root {
            --cekdeh-kertas: #FBF9F4;
            --cekdeh-panel: #F3EFE6;
            --cekdeh-kartu: #FFFFFF;
            --cekdeh-tinta: #1A2226;
            --cekdeh-sekunder: #4C575E;
            --cekdeh-aksen: #B33A2B;
            --cekdeh-aksen-hover: #8F2D21;
            --cekdeh-garis: #D9D2C5;
            --cekdeh-garis-kontrol: #7D766A;
            --cekdeh-hijau-teks: #1B5E3A;
            --cekdeh-hijau-latar: #EAF5EE;
            --cekdeh-hijau-garis: #B7DFC6;
            --cekdeh-kuning-teks: #7A4F01;
            --cekdeh-kuning-latar: #FDF4E3;
            --cekdeh-kuning-garis: #EBD19E;
            --cekdeh-merah-teks: #9E2A1E;
            --cekdeh-merah-latar: #FCEEEB;
            --cekdeh-merah-garis: #E8B8B0;
            --cekdeh-biru-teks: #1F4E78;
            --cekdeh-biru-latar: #EEF4FA;
            --cekdeh-biru-garis: #C3D8EC;
        }

        html, body, .stApp {
            background-color: var(--cekdeh-kertas);
            color: var(--cekdeh-tinta);
            font-family: "Plus Jakarta Sans", "Segoe UI", system-ui, sans-serif;
            overflow-x: hidden;
        }

        [data-testid="stSidebar"] {
            background-color: var(--cekdeh-panel);
            border-right: 1px solid var(--cekdeh-garis);
        }

        .cekdeh-masthead {
            border-left: 4px solid var(--cekdeh-aksen);
            padding: 0.25rem 0 0.5rem 1rem;
            margin-bottom: 1.25rem;
        }

        .cekdeh-masthead h1 {
            font-family: "Source Serif 4", Georgia, serif;
            font-weight: 700;
            font-size: 2.1rem;
            line-height: 1.15;
            color: var(--cekdeh-tinta);
            margin: 0 0 0.25rem 0;
        }

        .cekdeh-subjudul {
            color: var(--cekdeh-sekunder);
            font-size: 0.98rem;
            margin: 0 0 0.5rem 0;
        }

        .cekdeh-status-pill {
            display: inline-block;
            font-size: 0.82rem;
            font-weight: 600;
            padding: 0.25rem 0.65rem;
            border-radius: 4px;
            border: 1px solid var(--cekdeh-garis-kontrol);
            background-color: var(--cekdeh-kartu);
            color: var(--cekdeh-tinta);
        }

        .cekdeh-status-pill.lapis2 {
            background-color: var(--cekdeh-biru-latar);
            border-color: var(--cekdeh-biru-garis);
            color: var(--cekdeh-biru-teks);
        }

        .cekdeh-privasi-box {
            background-color: var(--cekdeh-kartu);
            border: 1px solid var(--cekdeh-garis);
            border-left: 3px solid var(--cekdeh-aksen);
            border-radius: 6px;
            padding: 0.85rem 0.95rem;
            margin-bottom: 0.9rem;
        }

        .cekdeh-privasi-box h3 {
            font-size: 0.92rem;
            font-weight: 700;
            color: var(--cekdeh-tinta);
            margin: 0 0 0.35rem 0;
        }

        .cekdeh-privasi-box p {
            font-size: 0.84rem;
            line-height: 1.45;
            color: var(--cekdeh-sekunder);
            margin: 0;
        }

        .cekdeh-panduan-box {
            background-color: var(--cekdeh-kartu);
            border: 1px solid var(--cekdeh-garis);
            border-radius: 8px;
            padding: 1.25rem 1.35rem;
            margin-top: 1rem;
        }

        .cekdeh-panduan-box h2 {
            font-family: "Source Serif 4", Georgia, serif;
            font-size: 1.25rem;
            color: var(--cekdeh-tinta);
            margin: 0 0 0.5rem 0;
        }

        .cekdeh-panduan-box p, .cekdeh-panduan-box li {
            color: var(--cekdeh-sekunder);
            font-size: 0.94rem;
            line-height: 1.55;
        }

        .cekdeh-metrik-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 0.75rem;
            margin: 0.75rem 0 1rem 0;
        }

        .cekdeh-metrik-kartu {
            background-color: var(--cekdeh-kartu);
            border: 1px solid var(--cekdeh-garis);
            border-radius: 6px;
            padding: 0.85rem 1rem;
        }

        .cekdeh-metrik-label {
            font-size: 0.8rem;
            font-weight: 600;
            color: var(--cekdeh-sekunder);
            margin-bottom: 0.25rem;
        }

        .cekdeh-metrik-nilai {
            font-family: "Source Serif 4", Georgia, serif;
            font-size: 1.55rem;
            font-weight: 700;
            color: var(--cekdeh-tinta);
            line-height: 1.1;
        }

        .cekdeh-metrik-nilai.hijau { color: var(--cekdeh-hijau-teks); }
        .cekdeh-metrik-nilai.kuning { color: var(--cekdeh-kuning-teks); }

        .cekdeh-kartu-temuan {
            background-color: var(--cekdeh-kartu);
            border: 1px solid var(--cekdeh-garis);
            border-radius: 6px;
            padding: 1rem 1.1rem;
            margin-bottom: 0.65rem;
        }

        .cekdeh-kartu-meta {
            display: flex;
            flex-wrap: wrap;
            gap: 0.45rem;
            align-items: center;
            margin-bottom: 0.55rem;
            font-size: 0.82rem;
            color: var(--cekdeh-sekunder);
        }

        .cekdeh-lencana {
            display: inline-block;
            padding: 0.16rem 0.52rem;
            border-radius: 4px;
            font-size: 0.78rem;
            font-weight: 600;
            border: 1px solid transparent;
        }

        .lencana-tinggi, .lencana-diterima {
            background-color: var(--cekdeh-hijau-latar);
            color: var(--cekdeh-hijau-teks);
            border-color: var(--cekdeh-hijau-garis);
        }

        .lencana-sedang, .lencana-menunggu, .lencana-perlu-dicek {
            background-color: var(--cekdeh-kuning-latar);
            color: var(--cekdeh-kuning-teks);
            border-color: var(--cekdeh-kuning-garis);
        }

        .lencana-rendah, .lencana-ditolak {
            background-color: var(--cekdeh-merah-latar);
            color: var(--cekdeh-merah-teks);
            border-color: var(--cekdeh-merah-garis);
        }

        .lencana-lapis {
            background-color: var(--cekdeh-biru-latar);
            color: var(--cekdeh-biru-teks);
            border-color: var(--cekdeh-biru-garis);
        }

        .cekdeh-kalimat {
            font-family: "Source Serif 4", Georgia, serif;
            font-size: 1rem;
            line-height: 1.55;
            color: var(--cekdeh-tinta);
            margin-bottom: 0.55rem;
            word-break: break-word;
        }

        .cekdeh-diff-baris {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.5rem;
            margin-bottom: 0.5rem;
        }

        .cekdeh-del {
            font-family: "JetBrains Mono", Consolas, monospace;
            font-size: 0.88rem;
            font-weight: 600;
            background-color: var(--cekdeh-merah-latar);
            color: var(--cekdeh-merah-teks);
            border: 1px solid var(--cekdeh-merah-garis);
            border-radius: 4px;
            padding: 0.22rem 0.55rem;
            text-decoration: line-through;
        }

        .cekdeh-add {
            font-family: "JetBrains Mono", Consolas, monospace;
            font-size: 0.88rem;
            font-weight: 600;
            background-color: var(--cekdeh-hijau-latar);
            color: var(--cekdeh-hijau-teks);
            border: 1px solid var(--cekdeh-hijau-garis);
            border-radius: 4px;
            padding: 0.22rem 0.55rem;
        }

        .cekdeh-panah {
            color: var(--cekdeh-sekunder);
            font-weight: 600;
        }

        .cekdeh-penjelasan {
            font-size: 0.9rem;
            line-height: 1.45;
            color: var(--cekdeh-tinta);
            margin-bottom: 0.3rem;
        }

        .cekdeh-rujukan {
            font-size: 0.82rem;
            color: var(--cekdeh-sekunder);
        }

        .stButton > button, .stDownloadButton > button, .stLinkButton > a {
            min-height: 44px;
            cursor: pointer;
            border-radius: 6px;
            font-weight: 600;
        }

        .stButton > button[kind="primary"] {
            background-color: var(--cekdeh-aksen);
            border-color: var(--cekdeh-aksen);
            color: #FFFFFF;
        }

        .stButton > button[kind="primary"]:hover {
            background-color: var(--cekdeh-aksen-hover);
            border-color: var(--cekdeh-aksen-hover);
        }

        button:focus-visible, a:focus-visible, input:focus-visible, textarea:focus-visible, select:focus-visible {
            outline: 2px solid var(--cekdeh-aksen) !important;
            outline-offset: 2px !important;
        }

        @media (max-width: 768px) {
            .cekdeh-metrik-grid {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .cekdeh-masthead h1 {
                font-size: 1.65rem;
            }
        }

        @media (prefers-reduced-motion: reduce) {
            *, *::before, *::after {
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _isi_contoh_teks() -> None:
    """Isi kotak teks dengan contoh paragraf mahasiswa yang memiliki kesalahan EYD V."""
    st.session_state["input_teks"] = _CONTOH_TEKS_MAHASISWA


def _inisialisasi_state() -> None:
    """Pastikan seluruh kunci session_state dasar tersedia."""
    defaults: dict[str, Any] = {
        "hasil_cek": None,
        "status_temuan": {},
        "kbbi_aktif_idx": None,
        "kbbi_aktif_hasil": None,
        "kbbi_sidebar_hasil": None,
        "galat_pemeriksaan": "",
    }
    for kunci, nilai in defaults.items():
        if kunci not in st.session_state:
            st.session_state[kunci] = nilai


def _kelas_lencana_keyakinan(tingkat: str) -> str:
    if tingkat == "tinggi":
        return "lencana-tinggi"
    if tingkat == "sedang":
        return "lencana-sedang"
    return "lencana-rendah"


def _kelas_lencana_status(status: str, keparahan: str) -> tuple[str, str]:
    if status == "diterima":
        return "lencana-diterima", "Diterima"
    if status == "ditolak":
        return "lencana-ditolak", "Ditolak / Diabaikan"
    if keparahan == "perlu_dicek":
        return "lencana-perlu-dicek", "Perlu dicek"
    return "lencana-menunggu", "Menunggu tinjauan"


def _jalankan_pemeriksaan(
    *,
    jenis_sumber: str,
    nama_berkas: str,
    bytes_docx: bytes | None,
    paragraf_teks: list[str],
    mode_offline: bool,
    lewati_dapus: bool,
    sertakan_perlu_dicek: bool,
    kategori_lapis2: list[str],
) -> None:
    """Jalankan pemeriksaan Lapis 1 (dan Lapis 2 bila aktif) lalu simpan hasilnya."""
    st.session_state["galat_pemeriksaan"] = ""
    st.session_state["kbbi_aktif_idx"] = None
    st.session_state["kbbi_aktif_hasil"] = None

    rentang_miring_map: dict[int, list[tuple[int, int]]] = {}
    rentang_tautan_map: dict[int, list[tuple[int, int, str]]] = {}
    paragraf_docx_obj: list[ParagrafDocx] = []

    with st.spinner("Menjalankan Lapis 1 (aturan pasti dan kamus lokal)..."):
        if jenis_sumber == "docx":
            assert bytes_docx is not None
            paragraf_docx_obj, temuan_l1 = periksa_docx_lapis1(
                bytes_docx,
                lewati_daftar_pustaka=lewati_dapus,
                sertakan_perlu_dicek=sertakan_perlu_dicek,
            )
            paragraf_list = [p.teks for p in paragraf_docx_obj]
            rentang_miring_map = {
                p.paragraf_id: p.rentang_miring for p in paragraf_docx_obj if p.rentang_miring
            }
            rentang_tautan_map = {
                p.paragraf_id: [(s, e, "tautan") for s, e in p.rentang_tautan]
                for p in paragraf_docx_obj
                if p.rentang_tautan
            }
        else:
            paragraf_list = list(paragraf_teks)
            temuan_l1 = periksa_dokumen_lapis1(
                paragraf_list,
                lewati_daftar_pustaka=lewati_dapus,
                sertakan_perlu_dicek=sertakan_perlu_dicek,
            )

    hasil_l2: HasilLapis2 | None = None
    galat_l2 = ""

    if not mode_offline:
        if not kategori_lapis2:
            galat_l2 = (
                "Tidak ada kategori Lapis 2 yang dipilih. Hanya hasil Lapis 1 yang ditampilkan."
            )
        else:
            progress_bar = st.progress(0.0)
            status_box = st.empty()
            try:
                provider = buat_provider_default()

                def _update_progres(selesai: int, total: int, pesan: str) -> None:
                    rasio = (selesai / total) if total > 0 else 1.0
                    progress_bar.progress(min(max(rasio, 0.0), 1.0))
                    status_box.caption(pesan)

                hasil_l2 = periksa_dokumen_lapis2(
                    paragraf_list=paragraf_list,
                    provider=provider,
                    kategori_dipilih=kategori_lapis2,
                    lewati_daftar_pustaka=lewati_dapus,
                    rentang_miring_per_paragraf=rentang_miring_map or None,
                    rentang_tambahan_per_paragraf=rentang_tautan_map or None,
                    temuan_lapis1=temuan_l1,
                    progress_callback=_update_progres,
                )
            except LLMConfigError as exc:
                galat_l2 = (
                    f"{exc} Untuk sementara, Cekdeh tetap menampilkan temuan Lapis 1 (offline)."
                )
            except LLMRateLimitError as exc:
                galat_l2 = (
                    f"Batas laju layanan LLM tercapai: {exc} "
                    "Temuan Lapis 1 tetap tersedia di bawah."
                )
            except (LLMRequestError, LLMError) as exc:
                galat_l2 = (
                    f"Lapis 2 gagal menghubungi layanan LLM: {exc} "
                    "Temuan Lapis 1 tetap tersedia di bawah."
                )
            finally:
                progress_bar.empty()
                status_box.empty()

    kelompok = kelompokkan_temuan(temuan_l1, hasil_l2)
    semua_temuan: list[Temuan] = kelompok["semua_temuan"]

    st.session_state["hasil_cek"] = {
        "jenis_sumber": jenis_sumber,
        "nama_berkas": nama_berkas,
        "bytes_docx": bytes_docx,
        "paragraf_list": paragraf_list,
        "jumlah_paragraf": len(paragraf_list),
        "mode_offline": mode_offline,
        "hasil_l2": hasil_l2,
        "galat_l2": galat_l2,
        "semua_temuan": semua_temuan,
        "indeks_utama": kelompok["indeks_utama"],
        "indeks_rendah": kelompok["indeks_rendah"],
        "indeks_efektif": kelompok["indeks_efektif"],
        "indeks_perlu_dicek": kelompok["indeks_perlu_dicek"],
    }
    st.session_state["status_temuan"] = {i: "menunggu" for i in range(len(semua_temuan))}


def _render_sidebar() -> tuple[bool, bool, bool, list[str]]:
    """Bangun sidebar pengaturan, peringatan privasi, opsi perlindungan, dan cek KBBI."""
    with st.sidebar:
        st.subheader("Pengaturan Pemeriksaan")

        st.markdown(
            """
            <div class="cekdeh-privasi-box">
                <h3>Peringatan Privasi</h3>
                <p>
                    Saat pemeriksaan Lapis 2 (LLM) aktif, teks tiap paragraf dikirim ke
                    layanan Gemini API sesuai berkas <code>.env</code>. Aktifkan opsi di
                    bawah jika ingin memeriksa sepenuhnya di komputer lokal tanpa mengirim
                    data ke luar.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        mode_offline = st.toggle(
            "Hanya lapis aturan (offline)",
            value=True,
            key="mode_offline",
            help="Menjalankan pemeriksaan deterministik EYD V dan kamus lokal tanpa koneksi LLM.",
        )

        kategori_lapis2: list[str] = []
        if not mode_offline:
            env_siap, model_aktif = cek_status_env_gemini()
            if env_siap:
                st.success(f"Konfigurasi Gemini siap (model: {model_aktif}).")
            else:
                st.warning(
                    "GEMINI_API_KEY di .env belum diisi. Salin .env.example menjadi .env "
                    "lalu isi API key Gemini Anda."
                )

            kategori_lapis2 = st.multiselect(
                "Kategori Lapis 2 (konteks LLM)",
                options=list(KATEGORI_LAPIS2.keys()),
                default=list(KATEGORI_LAPIS2.keys()),
                format_func=lambda k: KATEGORI_LAPIS2[k]["label"],
                key="kategori_lapis2",
            )
            st.caption(
                "Pengiriman dilakukan per paragraf dengan jeda minimal 4,2 detik dan "
                "coba ulang otomatis bila terjadi galat 429."
            )

        st.divider()
        st.subheader("Perlindungan & Kamus")
        lewati_dapus = st.toggle(
            "Lewati daftar pustaka",
            value=True,
            key="lewati_dapus",
            help="Bagian Daftar Pustaka atau Referensi tidak akan diubah isinya.",
        )
        sertakan_perlu_dicek = st.toggle(
            "Tandai kata tak dikenal (perlu dicek)",
            value=False,
            key="sertakan_perlu_dicek",
            help="Kata di luar kamus lokal ditandai terpisah sebagai perlu dicek, bukan kesalahan.",
        )

        st.divider()
        with st.expander("Cek kata di KBBI"):
            kata_input = st.text_input(
                "Masukkan satu kata",
                key="kbbi_sidebar_input",
                placeholder="mis. risiko atau analisa",
            )
            if st.button("Periksa kata", key="btn_kbbi_sidebar", use_container_width=True):
                if not kata_input.strip():
                    st.warning("Tulis satu kata lebih dulu sebelum memeriksa.")
                else:
                    st.session_state["kbbi_sidebar_hasil"] = cek_kata_kbbi(kata_input)

            hasil_sb: HasilCekKBBI | None = st.session_state.get("kbbi_sidebar_hasil")
            if hasil_sb is not None:
                st.caption(
                    f"Status lokal: `{hasil_sb.status_lokal}` | "
                    f"Sumber: {'cache' if hasil_sb.dari_cache else 'kamus lokal'}"
                )
                st.write(hasil_sb.catatan)
                st.link_button(
                    f"Buka '{hasil_sb.kata}' di KBBI Daring",
                    hasil_sb.tautan_kbbi,
                    use_container_width=True,
                )
                st.caption(hasil_sb.alasan_mode)

    return mode_offline, lewati_dapus, sertakan_perlu_dicek, kategori_lapis2


def _render_kartu_temuan(
    idx: int,
    t: Temuan,
    status_map: dict[int, str],
    kelompok: str,
) -> None:
    """Tampilkan satu kartu temuan lengkap dengan diff, rujukan, dan tombol aksi."""
    kelas_yak = _kelas_lencana_keyakinan(t.tingkat_yakin)
    status_sekarang = status_map.get(idx, "menunggu")
    kelas_sta, label_sta = _kelas_lencana_status(status_sekarang, t.tingkat_keparahan)

    sumber_label = "Lapis 1 (Aturan Pasti)"
    if t.sumber_lapis == "lapis_2":
        sumber_label = "Lapis 2 (Konteks LLM)"
    elif t.sumber_lapis == "kamus_cek":
        sumber_label = "Kamus Lokal"

    kalimat_aman = html.escape(t.kalimat_asli)
    asli_aman = html.escape(t.teks_asli)
    penjelasan_aman = html.escape(t.penjelasan)
    rujukan_aman = html.escape(f"{t.id_aturan} | {t.rujukan}")
    kategori_aman = html.escape(t.kategori)

    if t.teks_saran:
        saran_aman = html.escape(t.teks_saran)
        diff_html = (
            f'<div class="cekdeh-diff-baris">'
            f'<span class="cekdeh-del">{asli_aman}</span>'
            f'<span class="cekdeh-panah">-&gt;</span>'
            f'<span class="cekdeh-add">{saran_aman}</span>'
            f"</div>"
        )
    else:
        diff_html = (
            f'<div class="cekdeh-diff-baris">'
            f'<span class="cekdeh-lencana lencana-perlu-dicek">Kata: {asli_aman}</span>'
            f"</div>"
        )

    st.markdown(
        f"""
        <div class="cekdeh-kartu-temuan">
            <div class="cekdeh-kartu-meta">
                <span><strong>Paragraf {t.paragraf_id}</strong></span>
                <span>|</span>
                <span>{kategori_aman}</span>
                <span class="cekdeh-lencana lencana-lapis">{html.escape(sumber_label)}</span>
                <span class="cekdeh-lencana {kelas_yak}">Keyakinan: {html.escape(t.tingkat_yakin)}</span>
                <span class="cekdeh-lencana {kelas_sta}">{html.escape(label_sta)}</span>
            </div>
            <div class="cekdeh-kalimat">{kalimat_aman}</div>
            {diff_html}
            <div class="cekdeh-penjelasan">{penjelasan_aman}</div>
            <div class="cekdeh-rujukan">Rujukan: {rujukan_aman}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_a, col_b, col_c, _ = st.columns([1.2, 1.2, 1.5, 4.1])
    if kelompok in ("utama", "rendah"):
        with col_a:
            if st.button("Terima", key=f"terima_{idx}", use_container_width=True):
                st.session_state["status_temuan"][idx] = "diterima"
                st.rerun()
        with col_b:
            if st.button("Tolak", key=f"tolak_{idx}", use_container_width=True):
                st.session_state["status_temuan"][idx] = "ditolak"
                st.rerun()
    elif kelompok == "efektif":
        with col_a:
            if st.button("Tandai dibaca", key=f"terima_{idx}", use_container_width=True):
                st.session_state["status_temuan"][idx] = "diterima"
                st.rerun()
        with col_b:
            if st.button("Abaikan", key=f"tolak_{idx}", use_container_width=True):
                st.session_state["status_temuan"][idx] = "ditolak"
                st.rerun()
    else:
        with col_a:
            if st.button("Tandai aman", key=f"tolak_{idx}", use_container_width=True):
                st.session_state["status_temuan"][idx] = "ditolak"
                st.rerun()

    with col_c:
        if st.button("Cek di KBBI", key=f"kbbi_{idx}", use_container_width=True):
            kata_cek = ekstrak_kata_untuk_kbbi(t.teks_asli)
            st.session_state["kbbi_aktif_idx"] = idx
            st.session_state["kbbi_aktif_hasil"] = cek_kata_kbbi(kata_cek)

    if st.session_state.get("kbbi_aktif_idx") == idx:
        hasil_kbbi: HasilCekKBBI | None = st.session_state.get("kbbi_aktif_hasil")
        if hasil_kbbi is not None:
            with st.container(border=True):
                st.markdown(f"**Pemeriksaan KBBI untuk kata `{hasil_kbbi.kata}`**")
                st.write(hasil_kbbi.catatan)
                st.caption(
                    f"Status lokal: `{hasil_kbbi.status_lokal}` | "
                    f"Rujukan: {hasil_kbbi.rujukan_lokal}"
                )
                c1, c2 = st.columns([2, 3])
                with c1:
                    st.link_button(
                        f"Buka '{hasil_kbbi.kata}' di KBBI Daring",
                        hasil_kbbi.tautan_kbbi,
                        use_container_width=True,
                    )
                with c2:
                    if st.button(
                        "Simpan sebagai sudah dicek di browser",
                        key=f"simpan_manual_kbbi_{idx}",
                        use_container_width=True,
                    ):
                        diperbarui = simpan_hasil_manual_kbbi(
                            hasil_kbbi.kata,
                            status="terverifikasi_manual",
                            saran_baku=hasil_kbbi.saran_baku,
                            catatan="Sudah diperiksa langsung di KBBI Daring oleh penulis.",
                        )
                        st.session_state["kbbi_aktif_hasil"] = diperbarui
                        st.success("Catatan verifikasi disimpan ke cache lokal.")
                st.caption(ALASAN_MODE_TAUTAN)


def _render_daftar_terpaginasi(
    daftar_indeks: list[int],
    semua_temuan: list[Temuan],
    status_map: dict[int, str],
    kelompok: str,
) -> None:
    """Tampilkan daftar kartu temuan dengan paginasi agar dokumen panjang tetap ringan."""
    if not daftar_indeks:
        st.info("Tidak ada temuan yang cocok dengan filter saat ini pada bagian ini.")
        return

    total = len(daftar_indeks)
    total_halaman = max(1, (total + _HALAMAN_PER_TAB - 1) // _HALAMAN_PER_TAB)
    halaman = 1
    if total_halaman > 1:
        halaman = int(
            st.number_input(
                f"Halaman tinjauan ({total} temuan)",
                min_value=1,
                max_value=total_halaman,
                value=1,
                step=1,
                key=f"halaman_{kelompok}",
            )
        )

    awal = (halaman - 1) * _HALAMAN_PER_TAB
    akhir = awal + _HALAMAN_PER_TAB
    for idx in daftar_indeks[awal:akhir]:
        _render_kartu_temuan(idx, semua_temuan[idx], status_map, kelompok)


def _render_bagian_unduh(hasil_cek: dict[str, Any], status_map: dict[int, str]) -> None:
    """Tampilkan area ekspor dan unduhan untuk sumber .docx maupun teks tempelan."""
    st.divider()
    st.subheader("Unduh Hasil Pemeriksaan")

    semua_temuan: list[Temuan] = hasil_cek["semua_temuan"]
    indeks_utama: list[int] = hasil_cek["indeks_utama"]
    indeks_rendah: list[int] = hasil_cek["indeks_rendah"]
    jenis_sumber: str = hasil_cek["jenis_sumber"]
    nama_berkas: str = hasil_cek["nama_berkas"]
    stem = Path(nama_berkas).stem or "naskah"

    # Saran kalimat efektif dan kata perlu_dicek tidak pernah diterapkan otomatis ke perbaikan teks.
    indeks_boleh_diterapkan = set(indeks_utama) | set(indeks_rendah)
    temuan_diterima_untuk_edit = [
        semua_temuan[i]
        for i in range(len(semua_temuan))
        if i in indeks_boleh_diterapkan
        and status_map.get(i) == "diterima"
        and bool(semua_temuan[i].teks_saran)
        and semua_temuan[i].teks_saran != semua_temuan[i].teks_asli
    ]

    csv_bytes = ekspor_temuan_csv(semua_temuan, status_map)

    if jenis_sumber == "docx":
        bytes_docx: bytes = hasil_cek["bytes_docx"]
        sertakan_terpisah_komentar = st.checkbox(
            "Sertakan temuan keyakinan rendah, saran kalimat efektif, dan kata perlu dicek ke dalam komentar Word",
            value=True,
            key="komentar_sertakan_terpisah",
        )
        if sertakan_terpisah_komentar:
            daftar_komentar = semua_temuan
        else:
            daftar_komentar = [semua_temuan[i] for i in indeks_utama]

        docx_komentar, ringkasan_a = terapkan_komentar_docx(bytes_docx, daftar_komentar)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.download_button(
                "Unduh .docx (Komentar saja)",
                data=docx_komentar,
                file_name=f"{stem}_komentar.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True,
            )
            st.caption(
                f"Mode A: {ringkasan_a.jumlah_diterapkan} komentar disematkan tanpa mengubah isi asli."
            )

        with col2:
            if temuan_diterima_untuk_edit:
                docx_perbaikan, ringkasan_b = terapkan_perbaikan_docx(
                    bytes_docx,
                    temuan_diterima_untuk_edit,
                )
                st.download_button(
                    "Unduh .docx (Saran diterima diterapkan)",
                    data=docx_perbaikan,
                    file_name=f"{stem}_diperbaiki.docx",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    use_container_width=True,
                )
                st.caption(
                    f"Mode B: {ringkasan_b.jumlah_diterapkan} perbaikan diterapkan di tingkat run; "
                    f"{ringkasan_b.jumlah_dilewati} dilewati."
                )
            else:
                st.button(
                    "Unduh .docx (Saran diterima diterapkan)",
                    disabled=True,
                    use_container_width=True,
                    key="btn_dl_b_disabled",
                )
                st.caption("Pilih Terima pada minimal satu temuan untuk mengaktifkan Mode B.")

        with col3:
            st.download_button(
                "Unduh laporan .csv",
                data=csv_bytes,
                file_name=f"{stem}_laporan_cekdeh.csv",
                mime="text/csv",
                use_container_width=True,
            )
            st.caption(f"Berisi {len(semua_temuan)} baris temuan beserta status tinjauanmu.")
    else:
        paragraf_list: list[str] = hasil_cek["paragraf_list"]
        teks_hasil, jml_edit, jml_skip = terapkan_perbaikan_teks_polos(
            paragraf_list,
            temuan_diterima_untuk_edit,
        )
        with st.expander("Pratinjau teks setelah saran diterima diterapkan", expanded=bool(jml_edit)):
            st.text_area(
                "Hasil teks",
                value=teks_hasil,
                height=180,
                disabled=True,
                key="pratinjau_teks_hasil",
            )
            st.caption(f"{jml_edit} perbaikan diterapkan, {jml_skip} dilewati.")

        col1, col2 = st.columns(2)
        with col1:
            st.download_button(
                "Unduh teks hasil (.txt)",
                data=teks_hasil.encode("utf-8"),
                file_name=f"{stem}_diperbaiki.txt",
                mime="text/plain",
                use_container_width=True,
            )
        with col2:
            st.download_button(
                "Unduh laporan .csv",
                data=csv_bytes,
                file_name=f"{stem}_laporan_cekdeh.csv",
                mime="text/csv",
                use_container_width=True,
            )


def _render_hasil(hasil_cek: dict[str, Any]) -> None:
    """Tampilkan ringkasan angka nyata, filter, tabel, kartu tinjauan, dan unduhan."""
    semua_temuan: list[Temuan] = hasil_cek["semua_temuan"]
    indeks_utama: list[int] = hasil_cek["indeks_utama"]
    indeks_rendah: list[int] = hasil_cek["indeks_rendah"]
    indeks_efektif: list[int] = hasil_cek["indeks_efektif"]
    indeks_perlu_dicek: list[int] = hasil_cek["indeks_perlu_dicek"]
    status_map: dict[int, str] = st.session_state["status_temuan"]

    if hasil_cek.get("galat_l2"):
        st.error(hasil_cek["galat_l2"])

    hasil_l2: HasilLapis2 | None = hasil_cek.get("hasil_l2")
    if hasil_l2 is not None and hasil_l2.paragraf_dilewati:
        daftar_lewat = "; ".join(
            f"Paragraf {item['paragraf_id']}: {item['alasan']}"
            for item in hasil_l2.paragraf_dilewati
        )
        st.warning(f"Sebagian paragraf dilewati pada Lapis 2: {daftar_lewat}")

    if not semua_temuan:
        st.success(
            f"Selesai memeriksa {hasil_cek['jumlah_paragraf']} paragraf dari "
            f"'{hasil_cek['nama_berkas']}'. Tidak ada kesalahan ejaan atau catatan yang ditemukan."
        )
        return

    layak_tinggi = indeks_layak_terima_yakin_tinggi(semua_temuan, indeks_utama)
    jumlah_diterima = sum(1 for v in status_map.values() if v == "diterima")
    jumlah_terpisah = len(indeks_rendah) + len(indeks_efektif) + len(indeks_perlu_dicek)

    st.markdown(
        f"""
        <div class="cekdeh-metrik-grid">
            <div class="cekdeh-metrik-kartu">
                <div class="cekdeh-metrik-label">Temuan Utama</div>
                <div class="cekdeh-metrik-nilai">{len(indeks_utama)}</div>
            </div>
            <div class="cekdeh-metrik-kartu">
                <div class="cekdeh-metrik-label">Yakin Tinggi (Siap Otomatis)</div>
                <div class="cekdeh-metrik-nilai">{len(layak_tinggi)}</div>
            </div>
            <div class="cekdeh-metrik-kartu">
                <div class="cekdeh-metrik-label">Saran Diterima</div>
                <div class="cekdeh-metrik-nilai hijau">{jumlah_diterima}</div>
            </div>
            <div class="cekdeh-metrik-kartu">
                <div class="cekdeh-metrik-label">Catatan Terpisah</div>
                <div class="cekdeh-metrik-nilai kuning">{jumlah_terpisah}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_bulk1, col_bulk2, _ = st.columns([2.2, 1.6, 4.2])
    with col_bulk1:
        if st.button(
            "Terima semua yang yakin tinggi",
            key="btn_terima_semua_tinggi",
            disabled=(len(layak_tinggi) == 0),
            use_container_width=True,
        ):
            for idx in layak_tinggi:
                st.session_state["status_temuan"][idx] = "diterima"
            st.rerun()
    with col_bulk2:
        if st.button("Atur ulang pilihan", key="btn_reset_status", use_container_width=True):
            for idx in range(len(semua_temuan)):
                st.session_state["status_temuan"][idx] = "menunggu"
            st.rerun()

    semua_kategori = sorted({t.kategori for t in semua_temuan})
    f1, f2, f3 = st.columns(3)
    with f1:
        filter_kategori = st.multiselect(
            "Filter kategori",
            options=semua_kategori,
            default=semua_kategori,
            key="filter_kategori",
        )
    with f2:
        filter_keyakinan = st.multiselect(
            "Filter tingkat keyakinan",
            options=["tinggi", "sedang", "rendah"],
            default=["tinggi", "sedang", "rendah"],
            key="filter_keyakinan",
        )
    with f3:
        filter_status = st.multiselect(
            "Filter status",
            options=["menunggu", "diterima", "ditolak"],
            default=["menunggu", "diterima", "ditolak"],
            key="filter_status",
        )

    utama_tersaring = saring_indeks_temuan(
        indeks_utama,
        semua_temuan,
        status_map,
        kategori_dipilih=filter_kategori,
        keyakinan_dipilih=filter_keyakinan,
        status_dipilih=filter_status,
    )
    rendah_tersaring = saring_indeks_temuan(
        indeks_rendah,
        semua_temuan,
        status_map,
        kategori_dipilih=filter_kategori,
        keyakinan_dipilih=filter_keyakinan,
        status_dipilih=filter_status,
    )
    efektif_tersaring = saring_indeks_temuan(
        indeks_efektif,
        semua_temuan,
        status_map,
        kategori_dipilih=filter_kategori,
        keyakinan_dipilih=filter_keyakinan,
        status_dipilih=filter_status,
    )
    dicek_tersaring = saring_indeks_temuan(
        indeks_perlu_dicek,
        semua_temuan,
        status_map,
        kategori_dipilih=filter_kategori,
        keyakinan_dipilih=filter_keyakinan,
        status_dipilih=filter_status,
    )

    with st.expander("Tabel ringkasan temuan", expanded=True):
        semua_tersaring = saring_indeks_temuan(
            list(range(len(semua_temuan))),
            semua_temuan,
            status_map,
            kategori_dipilih=filter_kategori,
            keyakinan_dipilih=filter_keyakinan,
            status_dipilih=filter_status,
        )
        baris_tabel = bangun_baris_tabel(semua_tersaring, semua_temuan, status_map)
        if baris_tabel:
            st.dataframe(baris_tabel, use_container_width=True, hide_index=True)
        else:
            st.info("Tidak ada baris tabel yang sesuai dengan filter pilihanmu.")

    tab_utama, tab_rendah, tab_efektif, tab_dicek = st.tabs(
        [
            f"Temuan Utama ({len(utama_tersaring)})",
            f"Keyakinan Rendah ({len(rendah_tersaring)})",
            f"Saran Kalimat Efektif ({len(efektif_tersaring)})",
            f"Kata Perlu Dicek ({len(dicek_tersaring)})",
        ]
    )

    with tab_utama:
        _render_daftar_terpaginasi(utama_tersaring, semua_temuan, status_map, "utama")

    with tab_rendah:
        st.info(
            "Temuan berkeyakinan rendah dipisahkan dan tidak pernah diterapkan otomatis oleh tombol massal. "
            "Tinjau satu per satu sebelum menerima."
        )
        _render_daftar_terpaginasi(rendah_tersaring, semua_temuan, status_map, "rendah")

    with tab_efektif:
        st.info(
            "Saran kalimat efektif berada di luar aturan ejaan dan bersifat pilihan gaya penulisan. "
            "Saran ini tidak pernah diterapkan otomatis ke berkas perbaikan."
        )
        _render_daftar_terpaginasi(efektif_tersaring, semua_temuan, status_map, "efektif")

    with tab_dicek:
        st.info(
            "Kata-kata ini belum tercatat di kamus lokal (bisa berupa istilah teknis, nama tempat, "
            "atau kata serapan baru), jadi tidak dianggap salah."
        )
        _render_daftar_terpaginasi(dicek_tersaring, semua_temuan, status_map, "dicek")

    _render_bagian_unduh(hasil_cek, status_map)


def main() -> None:
    """Titik masuk utama antarmuka web Cekdeh."""
    st.set_page_config(
        page_title="Cekdeh - Cek Tulisanmu Dulu, Deh",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _suntik_css()
    _inisialisasi_state()

    mode_offline, lewati_dapus, sertakan_perlu_dicek, kategori_lapis2 = _render_sidebar()

    if mode_offline:
        pill_html = '<span class="cekdeh-status-pill">Mode Aktif: Lapis 1 Saja (Offline)</span>'
    else:
        pill_html = '<span class="cekdeh-status-pill lapis2">Mode Aktif: Lapis 1 + Lapis 2 (LLM)</span>'

    st.markdown(
        f"""
        <header class="cekdeh-masthead">
            <h1>Cekdeh</h1>
            <p class="cekdeh-subjudul">
                Cek Tulisanmu Dulu, Deh - Pemeriksa ejaan dan penulisan bahasa Indonesia berbasis EYD Edisi V (2022) dan kamus baku.
            </p>
            {pill_html}
        </header>
        """,
        unsafe_allow_html=True,
    )

    tab_docx, tab_teks = st.tabs(["Unggah berkas .docx", "Tempel teks"])

    with tab_docx:
        berkas = st.file_uploader(
            "Pilih berkas naskah (.docx)",
            type=["docx"],
            key="upload_docx",
            help="Format asli, gaya miring, tebal, tabel, gambar, header, dan footer tetap dipertahankan.",
        )
        if st.button("Periksa berkas .docx", type="primary", key="btn_periksa_docx"):
            if berkas is None:
                st.session_state["galat_pemeriksaan"] = (
                    "Belum ada berkas .docx yang dipilih. Unggah berkas .docx lebih dulu lalu tekan Periksa berkas .docx."
                )
            else:
                try:
                    data_bytes = berkas.getvalue()
                    _jalankan_pemeriksaan(
                        jenis_sumber="docx",
                        nama_berkas=berkas.name,
                        bytes_docx=data_bytes,
                        paragraf_teks=[],
                        mode_offline=mode_offline,
                        lewati_dapus=lewati_dapus,
                        sertakan_perlu_dicek=sertakan_perlu_dicek,
                        kategori_lapis2=kategori_lapis2,
                    )
                except Exception as exc:
                    st.session_state["galat_pemeriksaan"] = (
                        f"Berkas .docx '{berkas.name}' tidak dapat dibaca ({exc}). "
                        "Pastikan berkas merupakan dokumen Word .docx yang tidak rusak atau terenkripsi."
                    )

    with tab_teks:
        teks_masukan = st.text_area(
            "Tempel atau tulis teks naskah di sini",
            height=220,
            key="input_teks",
            placeholder="Tempel paragraf tugasmu di sini. Setiap baris baru diperlakukan sebagai satu paragraf.",
        )
        c_btn1, c_btn2, _ = st.columns([1.4, 1.4, 4.2])
        with c_btn1:
            klik_periksa_teks = st.button(
                "Periksa teks",
                type="primary",
                key="btn_periksa_teks",
                use_container_width=True,
            )
        with c_btn2:
            st.button(
                "Isi contoh teks",
                key="btn_contoh_teks",
                on_click=_isi_contoh_teks,
                use_container_width=True,
            )

        if klik_periksa_teks:
            paragraf_list = pecah_paragraf_teks(teks_masukan)
            if not paragraf_list:
                st.session_state["galat_pemeriksaan"] = (
                    "Kotak teks masih kosong. Tempel tulisanmu atau klik Isi contoh teks lebih dulu."
                )
            else:
                _jalankan_pemeriksaan(
                    jenis_sumber="teks",
                    nama_berkas="teks_tempelan.txt",
                    bytes_docx=None,
                    paragraf_teks=paragraf_list,
                    mode_offline=mode_offline,
                    lewati_dapus=lewati_dapus,
                    sertakan_perlu_dicek=sertakan_perlu_dicek,
                    kategori_lapis2=kategori_lapis2,
                )

    if st.session_state.get("galat_pemeriksaan"):
        st.error(st.session_state["galat_pemeriksaan"])

    hasil_cek = st.session_state.get("hasil_cek")
    if hasil_cek is None:
        st.markdown(
            """
            <div class="cekdeh-panduan-box">
                <h2>Siap Memeriksa Naskah</h2>
                <p>
                    Unggah berkas <code>.docx</code> atau tempel teks di atas, lalu tekan tombol
                    <strong>Periksa</strong>. Cekdeh menjaga tulisanmu tetap aman:
                </p>
                <ul>
                    <li><strong>Teks terlindungi tidak diubah:</strong> kutipan langsung bertanda petik, URL, alamat email, sitasi seperti <code>(Nama, 2020)</code>, kode atau rumus, teks yang sudah berformat miring di Word, serta Daftar Pustaka (bawaan aktif).</li>
                    <li><strong>Semua temuan bisa ditelusuri:</strong> tiap catatan menyertakan ID aturan dan rujukan bab/butir EYD Edisi V (2022) atau kamus baku.</li>
                    <li><strong>Kendali penuh di tanganmu:</strong> tinjau tiap temuan dengan tombol Terima/Tolak sebelum mengunduh dokumen <code>.docx</code> komentar saja atau perbaikan langsung.</li>
                </ul>
            </div>
            """,
            unsafe_allow_html=True,
        )
    else:
        _render_hasil(hasil_cek)


if __name__ == "__main__":
    main()
