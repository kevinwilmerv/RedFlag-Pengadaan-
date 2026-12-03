"""Langkah 4: dashboard Streamlit.

Jalankan:  streamlit run app.py

Desain antarmuka mengikuti 8 Golden Rules (Shneiderman):
 1. Konsisten      - satu palet warna risiko, satu format Rupiah, pola filter yang sama.
 2. Universal      - tooltip & panduan untuk pemula, pencarian/urutan untuk pengguna mahir.
 3. Umpan balik    - ringkasan filter aktif, jumlah hasil, peringatan kelengkapan data.
 4. Penutupan      - alur pilih baris -> detail, unduh -> notifikasi selesai.
 5. Cegah error    - filter kosong = "semua", hasil kosong ditangani, tombol nonaktif bila tak relevan.
 6. Mudah dibatalkan - tombol Reset filter, chip filter bisa dihapus satu-satu.
 7. Kendali pengguna - pengguna memilih urutan, jumlah baris, dan paket yang dilihat.
 8. Kurangi beban ingatan - label singkat + penjelasan di hover, filter aktif selalu terlihat.
Komponen visual (CSS, kartu, gaya grafik) ada di tampilan.py.
"""

from datetime import date

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import config
import tampilan as ui
from src.redflags import PENJELASAN
from tampilan import AKSEN, AMBER, TEAL, UNGU, WARNA_LEVEL, e

st.set_page_config(page_title="Red Flag Pengadaan", page_icon="🚩", layout="wide")
ui.pasang_css()

# --- Konstanta (Rule 1: konsisten) -------------------------------------------
FLAGS = list(config.BOBOT)
LABEL_FLAG = {
    "rf_harga_mepet_hps": "Harga mepet HPS",
    "rf_metode_tertutup": "Metode tertutup",
    "rf_masa_tender_pendek": "Masa tender pendek",
    "rf_vendor_dominan": "Vendor dominan",
    "rf_mepet_ambang": "Mepet ambang PL",
    "rf_tender_ulang": "Tender ulang / gagal",
    "rf_pemenang_baru_nilai_besar": "Pemenang baru, nilai besar",
}
LEVEL = ["Tinggi", "Sedang", "Rendah"]
IKON_LEVEL = {"Tinggi": "🔴", "Sedang": "🟠", "Rendah": "🟢"}
KATEGORI = {"goods": "Barang", "works": "Pekerjaan konstruksi", "services": "Jasa lainnya",
            "consultingServices": "Jasa konsultansi"}
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


# --- Data -------------------------------------------------------------------
def versi_data() -> float:
    """Waktu ubah file data; cache otomatis diperbarui setelah ETL dijalankan ulang."""
    paths = [config.PROCESSED_DIR / f"paket_redflag.{x}" for x in ("parquet", "csv")]
    return max((p.stat().st_mtime for p in paths if p.exists()), default=0.0)


@st.cache_data
def load(versi: float = 0.0) -> pd.DataFrame:
    for ext, reader in [("parquet", pd.read_parquet), ("csv", pd.read_csv)]:
        path = config.PROCESSED_DIR / f"paket_redflag.{ext}"
        if path.exists():
            df = reader(path)
            df["tanggal"] = pd.to_datetime(df["tanggal"], errors="coerce")
            df["level_risiko"] = df["level_risiko"].astype(str)
            for c in ["nilai_menang", "hps", "pagu"]:  # Rupiah tanpa sen
                df[c] = df[c].round().astype("Int64")
            df["kategori_label"] = df["kategori"].map(KATEGORI).fillna(df["kategori"])
            return df
    return pd.DataFrame()


def data_tersedia(df: pd.DataFrame) -> pd.DataFrame:
    """Apakah data yang dibutuhkan tiap indikator tersedia, per paket."""
    ada = lambda c: df[c].notna() if c in df else pd.Series(False, index=df.index)  # noqa: E731
    menang = ada("pemenang") & ada("nilai_menang")
    return pd.DataFrame({
        "rf_harga_mepet_hps": ada("rasio_menang_hps"),
        "rf_metode_tertutup": ada("metode") | ada("metode_detail"),
        "rf_masa_tender_pendek": ada("durasi_tender_hari"),
        "rf_vendor_dominan": menang,
        "rf_mepet_ambang": (ada("hps") | ada("pagu")) & ada("kategori"),
        "rf_tender_ulang": ada("judul"),
        "rf_pemenang_baru_nilai_besar": menang,
    })


def angka(x: float, desimal: int = 0) -> str:
    """Format angka gaya Indonesia: 1.234,5"""
    s = f"{x:,.{desimal}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def rupiah(x) -> str:
    if pd.isna(x):
        return "–"
    for batas, akhiran in [(1e12, " T"), (1e9, " M"), (1e6, " jt")]:
        if abs(x) >= batas:
            return f"Rp{angka(x / batas, 1)}{akhiran}"
    return f"Rp{angka(x)}"


def persen(x: float) -> str:
    return "–" if pd.isna(x) else f"{angka(x * 100, 1)}%"


def bulan_tahun(t) -> str:
    return "–" if pd.isna(t) else f"{BULAN[t.month - 1]} {t.year}"


def isi(x, kosong: str = "–") -> str:
    return kosong if pd.isna(x) else str(x)


def label_level(lv: str) -> str:
    return f"{IKON_LEVEL.get(lv, '')} {lv}"


def per_bulan(d: pd.DataFrame, semua_bulan: pd.DatetimeIndex) -> pd.DataFrame:
    b = d.dropna(subset=["tanggal"]).assign(bulan=lambda x: x["tanggal"].dt.to_period("M").dt.to_timestamp())
    g = b.groupby("bulan").agg(paket=("ocid", "nunique"), nilai=("nilai_menang", "sum"),
                               rf=("jumlah_redflag", lambda x: (x > 0).sum()),
                               perlu=("level_risiko", lambda x: x.isin(["Sedang", "Tinggi"]).sum()))
    return g.reindex(semua_bulan, fill_value=0)


df = load(versi_data())

# --- Sidebar: brand + filter (Rule 5 & 6: kosong = semua, bisa di-reset) -------
with st.sidebar:
    st.html('<div class="brand"><div class="brand-logo">🚩</div><div>'
            '<div class="brand-name">Red Flag Monitor</div>'
            '<div class="brand-sub">Pengadaan barang/jasa pemerintah</div></div></div>')

if df.empty:
    st.html('<div class="hero"><div class="hero-eyebrow">Belum ada data</div>'
            '<h1>Siapkan data dulu, <span>lalu kembali ke sini.</span></h1>'
            '<p>Jalankan tiga langkah di bawah secara berurutan dari folder proyek.</p></div>')
    st.code("python -m src.download\npython -m src.etl\npython -m src.redflags", language="bash")
    st.stop()

DEFAULT = {"f_tahun": [], "f_instansi": [], "f_kategori": [], "f_level": [],
           "f_skor": 0, "f_hanya_rf": False}
for k, v in DEFAULT.items():
    st.session_state.setdefault(k, v)


def reset_filter():
    for k, v in DEFAULT.items():
        st.session_state[k] = v
    st.toast("Filter dikembalikan ke semula", icon=":material/restart_alt:")


filter_aktif = any(st.session_state[k] != v for k, v in DEFAULT.items())

with st.sidebar:
    st.markdown("**Filter**")
    st.caption("Kosongkan pilihan untuk menampilkan semua.")
    st.multiselect("Tahun", sorted(df["tahun"].dropna().astype(int).unique()),
                   key="f_tahun", placeholder="Semua tahun")
    st.multiselect("Instansi", sorted(df["instansi"].dropna().unique()),
                   key="f_instansi", placeholder="Semua instansi")
    st.multiselect("Kategori pengadaan", sorted(df["kategori"].dropna().unique()),
                   key="f_kategori", placeholder="Semua kategori",
                   format_func=lambda k: KATEGORI.get(k, k))
    st.pills("Tingkat risiko", LEVEL, selection_mode="multi", key="f_level",
             format_func=label_level, help="Rendah: skor ≤ 20 · Sedang: 21–45 · Tinggi: > 45")
    st.slider("Skor risiko minimum", 0, 100, step=5, key="f_skor",
              help="Skor 0–100 dari jumlah berbobot red flag yang terpenuhi.")
    st.toggle("Hanya paket yang punya red flag", key="f_hanya_rf")
    st.button("Reset filter", icon=":material/restart_alt:", on_click=reset_filter,
              disabled=not filter_aktif, width="stretch")
    st.html('<div class="side-note">⚠️ Red flag adalah <b>sinyal awal</b> untuk ditelusuri, '
            'bukan bukti korupsi atau pelanggaran.<br><br>Sumber: Opentender.net (ICW), '
            'format OCDS, lisensi ODbL.</div>')

s = st.session_state
f = df
if s.f_tahun:
    f = f[f["tahun"].isin(s.f_tahun)]
if s.f_instansi:
    f = f[f["instansi"].isin(s.f_instansi)]
if s.f_kategori:
    f = f[f["kategori"].isin(s.f_kategori)]
if s.f_level:
    f = f[f["level_risiko"].isin(s.f_level)]
if s.f_skor:
    f = f[f["skor_risiko"] >= s.f_skor]
if s.f_hanya_rf:
    f = f[f["jumlah_redflag"] > 0]

# --- Hero -------------------------------------------------------------------------
wilayah = ", ".join(k.title() for k in config.BUYER_KEYWORDS) or "Seluruh Indonesia"
st.html(
    f'<div class="hero"><div class="hero-eyebrow"><span class="live"></span>Red Flag Monitor · {e(wilayah)}</div>'
    '<h1>Pengadaan pemerintah,<br><span>di bawah kaca pembesar.</span></h1>'
    '<p>Setiap paket tender diperiksa dengan 7 indikator risiko. Gunakan dashboard ini untuk '
    'menemukan pola yang layak ditelusuri, bukan untuk menuduh.</p>'
    f'<div class="hero-meta"><span class="pill">📅 {bulan_tahun(df["tanggal"].min())} – '
    f'{bulan_tahun(df["tanggal"].max())}</span>'
    f'<span class="pill">🏛️ {angka(df["instansi"].nunique())} instansi</span>'
    f'<span class="pill">🏢 {angka(df["pemenang"].nunique())} vendor</span>'
    f'<span class="pill">📦 {angka(len(df))} paket</span></div></div>')

with st.container(horizontal=True, vertical_alignment="center"):
    # --- Umpan balik filter (Rule 3 & 8) ---
    def chip(teks: str) -> str:
        return f":violet-badge[{teks.replace('[', '(').replace(']', ')')}]"

    chips = []
    if s.f_tahun:
        chips.append(chip("Tahun: " + ", ".join(map(str, s.f_tahun))))
    if s.f_instansi:
        chips.append(chip(f"Instansi: {len(s.f_instansi)} dipilih"))
    if s.f_kategori:
        chips.append(chip("Kategori: " + ", ".join(KATEGORI.get(k, k) for k in s.f_kategori)))
    if s.f_level:
        chips.append(chip("Risiko: " + ", ".join(s.f_level)))
    if s.f_skor:
        chips.append(chip(f"Skor ≥ {s.f_skor}"))
    if s.f_hanya_rf:
        chips.append(chip("Hanya ber-red flag"))
    st.markdown(f"Menampilkan **{angka(len(f))}** dari {angka(len(df))} paket"
                + (" · " + " ".join(chips) if chips else " · tanpa filter"), width="stretch")
    with st.popover("Cara membaca", icon=":material/help:"):
        st.markdown(
            "**Red flag adalah sinyal untuk ditelusuri, bukan bukti pelanggaran.**\n\n"
            "1. Persempit data lewat **Filter** di panel kiri.\n"
            "2. **Ringkasan** menunjukkan sorotan dan pola umum.\n"
            "3. **Paket berisiko**: klik satu baris untuk melihat alasan lengkapnya.\n"
            "4. **Profil vendor**: telusuri riwayat satu pemenang.\n"
            "5. **Metodologi** menjelaskan setiap indikator dan bobotnya.\n\n"
            "Arahkan kursor ke ikon ⓘ atau ke grafik untuk penjelasan.")

if f.empty:
    st.info("Tidak ada paket yang cocok dengan kombinasi filter ini. "
            "Longgarkan salah satu filter atau kembalikan ke semula.",
            icon=":material/filter_alt_off:")
    st.button("Reset filter", icon=":material/restart_alt:", on_click=reset_filter,
              key="reset_kosong")
    st.stop()

# --- Peringatan kelengkapan data (Rule 3) ------------------------------------
tersedia = data_tersedia(df)
cakupan = tersedia.mean()
tak_terhitung = [fl for fl in FLAGS if cakupan[fl] == 0]
if tak_terhitung:
    with st.expander(f"{len(tak_terhitung)} dari {len(FLAGS)} indikator tidak bisa dihitung "
                     "karena data sumbernya kosong. Skor risiko kemungkinan terlalu rendah.",
                     icon=":material/warning:"):
        st.markdown("\n".join(f"- **{LABEL_FLAG[fl]}**: {PENJELASAN[fl]}" for fl in tak_terhitung))
        st.caption("Data Opentender tidak memuat metode pemilihan maupun tanggal akhir tender. "
                   "Rincian kelengkapan per indikator ada di tab Metodologi.")

# --- KPI dengan sparkline -------------------------------------------------------
n = len(f)
n_rf = int((f["jumlah_redflag"] > 0).sum())
n_perlu = int(f["level_risiko"].isin(["Sedang", "Tinggi"]).sum())
n_menang = int(f["nilai_menang"].notna().sum())
semua_bulan = pd.date_range(df["tanggal"].min().to_period("M").to_timestamp(),
                            df["tanggal"].max().to_period("M").to_timestamp(), freq="MS")
bln = per_bulan(f, semua_bulan)
st.html(ui.kartu_kpi([
    dict(label="Jumlah paket", nilai=angka(f["ocid"].nunique()), ikon="📦", warna=AKSEN,
         sub=f"<b>{angka(f['pemenang'].nunique())}</b> vendor pemenang",
         help="Jumlah paket pengadaan unik (OCID) sesuai filter. Garis: paket per bulan.",
         tren=bln["paket"].tolist()),
    dict(label="Total nilai kontrak", nilai=rupiah(f["nilai_menang"].sum()), ikon="💰", warna=UNGU,
         sub=f"median <b>{rupiah(f['nilai_menang'].median())}</b> per paket",
         help=f"Jumlah nilai kontrak pemenang ({angka(n_menang)} dari {angka(n)} paket punya "
              "pemenang). Garis: nilai per bulan.",
         tren=bln["nilai"].astype(float).tolist()),
    dict(label="Paket dengan red flag", nilai=angka(n_rf), ikon="🚩", warna=AMBER,
         sub=f"<b>{persen(n_rf / n)}</b> dari seluruh paket",
         help="Paket yang memenuhi minimal satu indikator red flag. Garis: per bulan.",
         tren=bln["rf"].tolist()),
    dict(label="Perlu ditelusuri", nilai=angka(n_perlu), ikon="🔍", warna=WARNA_LEVEL["Tinggi"],
         sub=f"<b>{persen(n_perlu / n)}</b> berisiko sedang/tinggi",
         help="Paket dengan skor risiko > 20 (tingkat Sedang atau Tinggi). Garis: per bulan.",
         tren=bln["perlu"].tolist()),
]))

tab1, tab2, tab3, tab4 = st.tabs([":material/insights: Ringkasan",
                                  ":material/flag: Paket berisiko",
                                  ":material/storefront: Profil vendor",
                                  ":material/menu_book: Metodologi"])

# --- Tab 1: Ringkasan -----------------------------------------------------------
with tab1:
    # Sorotan: paket yang paling layak ditelusuri lebih dulu
    sorot = (f[f["jumlah_redflag"] > 0]
             .sort_values(["skor_risiko", "nilai_menang"], ascending=False).head(6))
    if not sorot.empty:
        ui.judul_seksi("Sorotan: telusuri yang ini dulu",
                       "Paket dengan skor risiko tertinggi; jika sama, nilai kontrak terbesar.")
        kartu = []
        for i, (_, p) in enumerate(sorot.iterrows()):
            c = WARNA_LEVEL.get(p["level_risiko"], AKSEN)
            flags = "".join(f'<span class="chip">{e(LABEL_FLAG[fl])}</span>' for fl in FLAGS if p[fl])
            kartu.append(
                f'<div class="hl" style="--c:{c}; animation-delay:{i * 70}ms">'
                f'<div class="hl-top"><span class="lv">{IKON_LEVEL[p["level_risiko"]]} '
                f'{e(p["level_risiko"])}</span><span class="sk">skor <b>{p["skor_risiko"]:.0f}</b></span></div>'
                f'<div class="hl-title" title="{e(p["judul"])}">{e(p["judul"])}</div>'
                f'<div class="hl-meta">{e(isi(p["pemenang"]))} · {e(p["tahun"])}</div>'
                f'<div class="hl-val">{rupiah(p["nilai_menang"])}</div>'
                f'<div class="chips">{flags}</div></div>')
        st.html(f'<div class="hl-grid">{"".join(kartu)}</div>')

    ui.judul_seksi("Pola umum", "Arahkan kursor ke grafik untuk detail.")
    c1, c2 = st.columns([3, 2])
    with c1.container(key="card_flag"):
        ui.judul_kartu("Red flag yang paling sering muncul",
                       "Warna batang menunjukkan bobot indikator dalam skor risiko.", AMBER)
        hitung = pd.DataFrame({
            "label": [LABEL_FLAG[fl] + ("  *" if cakupan[fl] == 0 else "") for fl in FLAGS],
            "jumlah": [int(f[fl].sum()) for fl in FLAGS],
            "bobot": [config.BOBOT[fl] for fl in FLAGS],
            "penjelasan": [PENJELASAN[fl] for fl in FLAGS],
        }).sort_values("jumlah")
        fig = px.bar(hitung, x="jumlah", y="label", orientation="h", text="jumlah", color="bobot",
                     custom_data=["penjelasan", "bobot"],
                     color_continuous_scale=[[0, AKSEN], [0.5, UNGU], [1, WARNA_LEVEL["Tinggi"]]])
        fig.update_traces(textposition="outside", cliponaxis=False, marker_line_width=0,
                          hovertemplate="<b>%{y}</b><br>%{customdata[0]}<br>"
                                        "%{x} paket · bobot %{customdata[1]}<extra></extra>")
        fig.update_layout(coloraxis_showscale=False)
        fig.update_xaxes(title=None, rangemode="tozero")
        fig.update_yaxes(title=None, showgrid=False)
        ui.tampil_grafik(ui.gaya(fig, 320))
        if tak_terhitung:
            st.caption("\\* Tidak bisa dihitung, data sumber kosong.")

    with c2.container(key="card_level"):
        ui.judul_kartu("Komposisi tingkat risiko", "Rendah ≤ 20 · Sedang 21–45 · Tinggi > 45",
                       WARNA_LEVEL["Rendah"])
        lv = f["level_risiko"].value_counts().reindex(LEVEL[::-1], fill_value=0)
        fig = go.Figure(go.Pie(
            labels=lv.index, values=lv.values, hole=0.72, sort=False, direction="clockwise",
            marker=dict(colors=[WARNA_LEVEL[x] for x in lv.index], line=dict(color="#0A0F1E", width=3)),
            textinfo="none", hovertemplate="%{label}: %{value} paket (%{percent})<extra></extra>"))
        fig.add_annotation(text=f"<b style='font-size:30px'>{persen(n_rf / n)}</b>"
                                "<br><span style='color:#8B95B5'>paket ber-red flag</span>",
                           showarrow=False, font=dict(color="#fff", size=13))
        fig = ui.gaya(fig, 320, legenda=True)
        fig.update_layout(legend=dict(orientation="h", y=-0.05, x=0.5, xanchor="center"))
        ui.tampil_grafik(fig)

    c3, c4 = st.columns(2)
    with c3.container(key="card_tren"):
        ui.judul_kartu("Tren paket per bulan",
                       "Batang: jumlah paket per tingkat risiko · Garis: % ber-red flag, rata-rata 3 bulan.", AKSEN)
        tren = (f.dropna(subset=["tanggal"])
                .assign(bulan=lambda d: d["tanggal"].dt.to_period("M").dt.to_timestamp()))
        fig = go.Figure()
        for lv_ in LEVEL[::-1]:
            y = tren[tren["level_risiko"] == lv_].groupby("bulan").size().reindex(semua_bulan, fill_value=0)
            fig.add_bar(x=semua_bulan, y=y, name=lv_, marker_color=WARNA_LEVEL[lv_],
                        marker_line_width=0, opacity=0.9,
                        hovertemplate=f"{lv_}: %{{y}} paket<extra></extra>")
        # Rata-rata bergulir 3 bulan agar bulan dengan sedikit paket tidak membuat garis melonjak
        paket_3 = bln["paket"].astype(float).rolling(3, min_periods=1).sum()
        rate = bln["rf"].astype(float).rolling(3, min_periods=1).sum() / paket_3.where(paket_3 > 0)
        fig.add_scatter(x=semua_bulan, y=rate, name="% ber-red flag (3 bln)", yaxis="y2", mode="lines",
                        line=dict(color=AMBER, width=2.5), connectgaps=True,
                        hovertemplate="%{y:.0%} ber-red flag (rata-rata 3 bln)<extra></extra>")
        fig.update_layout(barmode="stack", hovermode="x unified",
                          yaxis2=dict(overlaying="y", side="right", tickformat=".0%", showgrid=False,
                                      rangemode="tozero", tickfont=dict(color=AMBER)))
        fig.update_xaxes(tickformat="%b %y", showgrid=False)
        ui.tampil_grafik(ui.gaya(fig, 340, legenda=True))

    with c4.container(key="card_rasio"):
        ui.judul_kartu("Seberapa dekat harga menang dengan HPS?",
                       "Makin dekat ke 100%, makin kecil persaingan harganya.", WARNA_LEVEL["Tinggi"])
        rasio = f["rasio_menang_hps"].dropna()
        rasio = rasio[(rasio > 0.5) & (rasio <= 1.05)]
        if rasio.empty:
            st.info("Belum bisa ditampilkan: tidak ada paket yang punya nilai menang **dan** "
                    "HPS/pagu sekaligus.", icon=":material/hide_source:")
        else:
            fig = go.Figure(go.Histogram(
                x=rasio, xbins=dict(start=0.5, end=1.05, size=0.01), marker_color=AKSEN,
                marker_line_width=0, opacity=0.9,
                hovertemplate="%{x:.0%}: %{y} paket<extra></extra>"))
            fig.add_vrect(x0=config.RF_HARGA_MEPET_HPS, x1=1.01, fillcolor=WARNA_LEVEL["Tinggi"],
                          opacity=0.16, line_width=0, annotation_text="zona red flag",
                          annotation_position="top left",
                          annotation_font=dict(color=WARNA_LEVEL["Tinggi"], size=11))
            fig.add_vline(x=0.8, line_dash="dot", line_color=AMBER, line_width=1.5,
                          annotation_text="80% HPS", annotation_position="top right",
                          annotation_font=dict(color=AMBER, size=11))
            fig.update_xaxes(tickformat=".0%", showgrid=False, range=[0.5, 1.05])
            ui.tampil_grafik(ui.gaya(fig, 300))
            pas80 = (rasio.between(0.795, 0.805)).mean()
            st.caption(f"Median {persen(rasio.median())}. {persen(pas80)} pemenang menawar tepat ±80% "
                       "HPS, batas bawah sebelum wajib klarifikasi kewajaran harga.")

    c5, c6 = st.columns(2)
    with c5.container(key="card_peta"):
        ui.judul_kartu("Peta risiko paket",
                       "Tiap titik satu paket. Kanan = nilai besar, atas = harga mepet HPS.", UNGU)
        pt = f.dropna(subset=["nilai_menang", "rasio_menang_hps"])
        pt = pt[pt["rasio_menang_hps"].between(0.5, 1.05)].copy()
        if pt.empty:
            st.caption("Belum ada paket dengan nilai menang dan HPS.")
        else:
            pt["ukuran"] = pt["jumlah_redflag"] * 6 + 3
            pt["nilai_f"] = pt["nilai_menang"].astype(float)
            pt["pemenang"] = pt["pemenang"].fillna("–")
            fig = px.scatter(pt, x="nilai_f", y="rasio_menang_hps", color="level_risiko", size="ukuran",
                             size_max=16, log_x=True, color_discrete_map=WARNA_LEVEL,
                             category_orders={"level_risiko": LEVEL},
                             custom_data=["judul", "pemenang", "skor_risiko"])
            fig.update_traces(marker=dict(opacity=0.75, line=dict(width=1, color="#0A0F1E")),
                              hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<br>"
                                            "Nilai Rp%{x:,.0f} · %{y:.1%} HPS · skor %{customdata[2]:.0f}"
                                            "<extra></extra>")
            fig.add_hrect(y0=config.RF_HARGA_MEPET_HPS, y1=1.01, fillcolor=WARNA_LEVEL["Tinggi"],
                          opacity=0.12, line_width=0)
            fig.update_yaxes(tickformat=".0%", title=None)
            fig.update_xaxes(title="Nilai kontrak (skala log)")
            fig = ui.gaya(fig, 340, legenda=True)
            fig.update_layout(legend_title_text="")
            ui.tampil_grafik(fig)

    with c6.container(key="card_kategori"):
        ui.judul_kartu("Ke mana uangnya mengalir?",
                       "Luas kotak = nilai kontrak · Warna = persentase paket ber-red flag.", TEAL)
        tm = (f.dropna(subset=["nilai_menang", "kategori_label"])
              .groupby(["kategori_label", "tahun"])
              .agg(nilai=("nilai_menang", "sum"), paket=("ocid", "nunique"),
                   rf=("jumlah_redflag", lambda x: (x > 0).mean()))
              .reset_index())
        if tm.empty:
            st.caption("Belum ada nilai kontrak pada filter ini.")
        else:
            tm["tahun"] = tm["tahun"].astype(str)
            tm["nilai"] = tm["nilai"].astype(float)
            tm["nilai_txt"] = tm["nilai"].map(rupiah)
            fig = px.treemap(tm, path=[px.Constant("Semua kategori"), "kategori_label", "tahun"],
                             values="nilai", color="rf", range_color=[0, max(0.3, tm["rf"].max())],
                             color_continuous_scale=[[0, "#1B2550"], [0.5, UNGU], [1, WARNA_LEVEL["Tinggi"]]],
                             custom_data=["paket", "nilai_txt"])
            fig.update_traces(marker=dict(cornerradius=6, line=dict(color="#0A0F1E", width=2)),
                              texttemplate="<b>%{label}</b><br>%{percentRoot:.0%}",
                              hovertemplate="<b>%{label}</b><br>Nilai %{value:,.0f}<br>"
                                            "Ber-red flag %{color:.0%}<extra></extra>",
                              root_color="rgba(0,0,0,0)")
            fig.update_layout(coloraxis_showscale=False)
            ui.tampil_grafik(ui.gaya(fig, 340))

    per_instansi = (f.groupby("instansi")
                    .agg(paket=("ocid", "nunique"),
                         paket_rf=("jumlah_redflag", lambda x: (x > 0).sum()),
                         skor=("skor_risiko", "mean"), nilai=("nilai_menang", "sum"))
                    .query("paket >= 5").sort_values("skor", ascending=False).head(15).reset_index())
    if len(per_instansi) > 1:
        with st.container(key="card_instansi"):
            ui.judul_kartu("Instansi dengan rata-rata skor risiko tertinggi",
                           "Hanya instansi dengan minimal 5 paket, agar rata-rata tidak menyesatkan.")
            st.dataframe(per_instansi, hide_index=True, column_config={
                "instansi": st.column_config.TextColumn("Instansi", width="large"),
                "paket": st.column_config.NumberColumn("Paket"),
                "paket_rf": st.column_config.NumberColumn("Paket ber-red flag"),
                "skor": st.column_config.ProgressColumn("Skor rata-rata", min_value=0,
                                                        max_value=100, format="%.1f"),
                "nilai": st.column_config.NumberColumn("Total nilai (Rp)", format="localized"),
            })

# --- Tab 2: Paket berisiko ----------------------------------------------------
with tab2:
    a, b, c = st.columns([3, 2, 2], vertical_alignment="bottom")
    cari = a.text_input("Cari", placeholder="Judul paket, pemenang, atau OCID",
                        icon=":material/search:")
    URUTAN = {"Skor risiko tertinggi": "skor_risiko", "Nilai kontrak terbesar": "nilai_menang",
              "Tanggal terbaru": "tanggal"}
    urut = b.selectbox("Urutkan", list(URUTAN))
    batas = c.segmented_control("Tampilkan", [50, 200, "Semua"], default=50,
                                format_func=lambda v: f"{v} baris" if v != "Semua" else v)

    t = f
    if cari:
        q = cari.strip().lower()
        t = t[t["judul"].fillna("").str.lower().str.contains(q, regex=False)
              | t["pemenang"].fillna("").str.lower().str.contains(q, regex=False)
              | t["ocid"].str.lower().str.contains(q, regex=False)]
    t = t.sort_values([URUTAN[urut], "skor_risiko"], ascending=False, na_position="last")
    if batas not in (None, "Semua"):
        t = t.head(batas)
    t = t.reset_index(drop=True)

    if t.empty:
        st.info(f"Tidak ada paket yang cocok dengan pencarian “{cari}”.", icon=":material/search_off:")
    else:
        st.caption(f"{angka(len(t))} paket ditampilkan. **Klik satu baris** untuk melihat rinciannya.")
        tampil = t.assign(level=t["level_risiko"].map(label_level), alasan=t["alasan"].replace("", "–"))
        pilihan = st.dataframe(
            tampil, hide_index=True, on_select="rerun", selection_mode="single-row",
            key="tabel_paket", height=420,
            column_order=["skor_risiko", "level", "judul", "pemenang", "nilai_menang",
                          "kategori_label", "tanggal", "alasan"],
            column_config={
                "skor_risiko": st.column_config.ProgressColumn("Skor", min_value=0, max_value=100,
                                                               format="%.0f"),
                "level": st.column_config.TextColumn("Risiko"),
                "judul": st.column_config.TextColumn("Judul paket", width="large"),
                "pemenang": st.column_config.TextColumn("Pemenang"),
                "nilai_menang": st.column_config.NumberColumn("Nilai menang (Rp)", format="localized"),
                "kategori_label": st.column_config.TextColumn("Kategori"),
                "tanggal": st.column_config.DateColumn("Tanggal", format="D MMM YYYY"),
                "alasan": st.column_config.TextColumn("Red flag", width="large"),
            })

        baris = pilihan.selection.rows
        if baris:
            p = t.iloc[baris[0]]
            ok = data_tersedia(t.iloc[[baris[0]]]).iloc[0]
            warna = WARNA_LEVEL.get(p["level_risiko"], AKSEN)
            with st.container(key="card_detail"):
                st.html(
                    f'<div class="hl-top"><span class="lv" style="--c:{warna}">'
                    f'{IKON_LEVEL[p["level_risiko"]]} Risiko {e(p["level_risiko"])}</span>'
                    f'<span class="sk">OCID {e(p["ocid"])}</span></div>'
                    f'<div class="sec-h" style="margin-top:12px">{e(p["judul"])}</div>'
                    f'<div class="sec-sub">{e(p["instansi"])} · {e(isi(p["kategori_label"], "Kategori –"))}'
                    f' · {bulan_tahun(p["tanggal"])}</div>')
                st.html(ui.kartu_kpi([
                    dict(label="Skor risiko", nilai=f"{p['skor_risiko']:.0f} / 100", ikon="🎯",
                         warna=warna, sub=f"<b>{int(p['jumlah_redflag'])}</b> red flag terpenuhi",
                         help="Jumlah bobot red flag terpenuhi ÷ total bobot × 100."),
                    dict(label="Nilai menang", nilai=rupiah(p["nilai_menang"]), ikon="💰", warna=UNGU,
                         sub=f"HPS <b>{rupiah(p['hps'])}</b>", help="Nilai kontrak pemenang."),
                    dict(label="Menang / HPS", nilai=persen(p["rasio_menang_hps"]), ikon="📐",
                         warna=AMBER, sub=f"red flag bila ≥ <b>{persen(config.RF_HARGA_MEPET_HPS)}</b>",
                         help="Rasio nilai menang terhadap HPS/pagu."),
                    dict(label="Pemenang", nilai=isi(p["pemenang"]), ikon="🏢", warna=TEAL, kecil=True,
                         sub=f"<b>{int((f['pemenang'] == p['pemenang']).sum())}</b> paket dimenangkan",
                         help=isi(p["pemenang"])),
                ]))
                baris_flag = []
                for fl in FLAGS:
                    if not ok[fl]:
                        ikon, ket = "⚪", "Data tidak tersedia"
                    elif p[fl]:
                        ikon, ket = "🚩", PENJELASAN[fl]
                    else:
                        ikon, ket = "✅", "Tidak terindikasi"
                    baris_flag.append(
                        f'<div class="flag-row"><span class="flag-ico">{ikon}</span><div>'
                        f'<div class="flag-name">{e(LABEL_FLAG[fl])}</div>'
                        f'<div class="flag-desc">{e(ket)}</div></div>'
                        f'<span class="flag-w">bobot {config.BOBOT[fl]}</span></div>')
                st.html('<div class="card-h" style="margin:14px 0 10px">Pemeriksaan indikator</div>'
                        + '<div class="flag-grid">' + "".join(baris_flag) + "</div>")
        else:
            st.caption("Belum ada baris dipilih.")

        st.download_button(
            f"Unduh {angka(len(t))} paket (CSV)",
            t.drop(columns=["kategori_label"]).to_csv(index=False).encode("utf-8-sig"),
            f"paket_berisiko_{date.today():%Y%m%d}.csv", mime="text/csv", type="primary",
            icon=":material/download:",
            on_click=lambda: st.toast("File CSV sedang diunduh", icon=":material/check:"))

# --- Tab 3: Profil vendor ---------------------------------------------------------
with tab3:
    vendor = (f.dropna(subset=["pemenang"]).groupby("pemenang")
              .agg(paket=("ocid", "nunique"), nilai=("nilai_menang", "sum"),
                   instansi=("instansi", "nunique"), skor=("skor_risiko", "mean"),
                   paket_rf=("jumlah_redflag", lambda x: (x > 0).sum()))
              .sort_values("nilai", ascending=False))
    if vendor.empty:
        st.info("Tidak ada paket dengan pemenang pada filter ini.", icon=":material/person_off:")
    else:
        pilih = st.selectbox(
            "Pilih vendor", vendor.index, index=None,
            placeholder=f"Ketik untuk mencari di antara {angka(len(vendor))} vendor…",
            format_func=lambda v: f"{v}  ({vendor.at[v, 'paket']} paket)")
        if not pilih:
            with st.container(key="card_vendor_top"):
                ui.judul_kartu("10 vendor dengan total nilai kontrak terbesar",
                               "Warna = skor risiko rata-rata. Pilih vendor di atas untuk melihat profilnya.",
                               UNGU)
                top = vendor.head(10).reset_index().iloc[::-1]
                top["nilai_f"] = top["nilai"].astype(float)
                top["nilai_txt"] = top["nilai"].map(rupiah)
                fig = px.bar(top, x="nilai_f", y="pemenang", orientation="h", color="skor",
                             text="nilai_txt", range_color=[0, max(20, top["skor"].max())],
                             color_continuous_scale=[[0, AKSEN], [0.5, UNGU], [1, WARNA_LEVEL["Tinggi"]]],
                             custom_data=["paket", "paket_rf", "skor"])
                fig.update_traces(textposition="outside", cliponaxis=False, marker_line_width=0,
                                  hovertemplate="<b>%{y}</b><br>%{text} · %{customdata[0]} paket<br>"
                                                "%{customdata[1]} ber-red flag · skor rata-rata "
                                                "%{customdata[2]:.1f}<extra></extra>")
                fig.update_layout(coloraxis_showscale=False)
                fig.update_xaxes(title=None, showticklabels=False, showgrid=False)
                fig.update_yaxes(title=None)
                ui.tampil_grafik(ui.gaya(fig, 400))
        else:
            v = f[f["pemenang"] == pilih]
            n_rf_v = int((v["jumlah_redflag"] > 0).sum())
            st.html(
                f'<div class="hero" style="padding:24px 28px"><div class="hero-eyebrow">Profil vendor</div>'
                f'<h1 style="font-size:30px">{e(pilih)}</h1>'
                f'<p>Aktif {bulan_tahun(v["tanggal"].min())} – {bulan_tahun(v["tanggal"].max())} · '
                f'menang di {angka(v["instansi"].nunique())} instansi</p></div>')
            st.html(ui.kartu_kpi([
                dict(label="Paket dimenangkan", nilai=angka(v["ocid"].nunique()), ikon="🏆", warna=AKSEN,
                     sub=f"peringkat <b>#{list(vendor.index).index(pilih) + 1}</b> menurut nilai",
                     help="Jumlah paket yang dimenangkan vendor ini (sesuai filter)."),
                dict(label="Total nilai", nilai=rupiah(v["nilai_menang"].sum()), ikon="💰", warna=UNGU,
                     sub=f"<b>{persen(v['nilai_menang'].sum() / f['nilai_menang'].sum())}</b> "
                         "dari total nilai", help="Total nilai kontrak yang dimenangkan."),
                dict(label="Paket ber-red flag", nilai=angka(n_rf_v), ikon="🚩", warna=AMBER,
                     sub=f"<b>{persen(n_rf_v / len(v))}</b> dari paketnya",
                     help="Paket vendor ini yang memenuhi minimal satu red flag."),
                dict(label="Skor rata-rata", nilai=f"{v['skor_risiko'].mean():.1f}", ikon="🎯",
                     warna=WARNA_LEVEL["Tinggi"], sub="skala <b>0–100</b>",
                     help="Rata-rata skor risiko paket vendor ini."),
            ]))
            with st.container(key="card_vendor_wkt"):
                ui.judul_kartu("Riwayat kemenangan", "Tiap titik satu paket; warna = tingkat risiko.")
                vv = v.dropna(subset=["tanggal", "nilai_menang"]).copy()
                vv["nilai_f"] = vv["nilai_menang"].astype(float)
                fig = px.scatter(vv, x="tanggal", y="nilai_f", color="level_risiko",
                                 color_discrete_map=WARNA_LEVEL, custom_data=["judul", "skor_risiko"])
                fig.update_traces(marker=dict(size=14, line=dict(width=2, color="#0A0F1E")),
                                  hovertemplate="<b>%{customdata[0]}</b><br>%{x|%d %b %Y} · "
                                                "Rp%{y:,.0f} · skor %{customdata[1]:.0f}<extra></extra>")
                fig.update_xaxes(title=None)
                fig.update_yaxes(title=None, rangemode="tozero")
                fig = ui.gaya(fig, 260, legenda=True)
                fig.update_layout(legend_title_text="")
                ui.tampil_grafik(fig)
            st.dataframe(
                v.sort_values("tanggal", ascending=False)
                 .assign(level=lambda d: d["level_risiko"].map(label_level),
                         alasan=lambda d: d["alasan"].replace("", "–")),
                hide_index=True,
                column_order=["tanggal", "judul", "instansi", "nilai_menang", "skor_risiko",
                              "level", "alasan"],
                column_config={
                    "tanggal": st.column_config.DateColumn("Tanggal", format="D MMM YYYY"),
                    "judul": st.column_config.TextColumn("Judul paket", width="large"),
                    "instansi": "Instansi",
                    "nilai_menang": st.column_config.NumberColumn("Nilai (Rp)", format="localized"),
                    "skor_risiko": st.column_config.ProgressColumn("Skor", min_value=0, max_value=100,
                                                                   format="%.0f"),
                    "level": "Risiko",
                    "alasan": st.column_config.TextColumn("Red flag", width="large"),
                })

# --- Tab 4: Metodologi (Rule 2 & 8) ------------------------------------------------
with tab4:
    ui.judul_seksi("Bagaimana skor risiko dihitung?",
                   "Skor = jumlah bobot indikator yang terpenuhi ÷ total bobot × 100. "
                   "Rendah ≤ 20 · Sedang 21–45 · Tinggi > 45.")
    ambang = {
        "rf_harga_mepet_hps": f"Nilai menang ≥ {persen(config.RF_HARGA_MEPET_HPS)} HPS/pagu",
        "rf_metode_tertutup": "Penunjukan langsung / tender terbatas",
        "rf_masa_tender_pendek": f"Masa tender < {config.RF_MASA_TENDER_PENDEK_HARI} hari",
        "rf_vendor_dominan": f"≥ {persen(config.RF_VENDOR_DOMINAN_PORSI)} nilai instansi/tahun, "
                             f"min. {config.RF_VENDOR_DOMINAN_MIN_PAKET} paket",
        "rf_mepet_ambang": f"{persen(config.RF_MEPET_AMBANG_BAWAH)}–100% ambang pengadaan langsung",
        "rf_tender_ulang": "Kata “ulang” di judul atau status gagal/batal",
        "rf_pemenang_baru_nilai_besar": "Kemenangan pertama & nilai di 10% teratas",
    }
    kartu = []
    for fl in FLAGS:
        cov = cakupan[fl]
        warna_cov = WARNA_LEVEL["Rendah"] if cov >= 0.8 else AMBER if cov > 0 else WARNA_LEVEL["Tinggi"]
        kartu.append(
            f'<div class="ind"><div class="ind-h"><span>{e(LABEL_FLAG[fl])}</span>'
            f'<span class="w" title="Bobot {config.BOBOT[fl]}">{"●" * config.BOBOT[fl]}'
            f'<span style="opacity:.25">{"●" * (3 - config.BOBOT[fl])}</span></span></div>'
            f'<p>{e(PENJELASAN[fl])}</p><span class="amb">{e(ambang[fl])}</span>'
            f'<div class="bar"><i style="width:{cov * 100:.0f}%; background:{warna_cov}"></i></div>'
            f'<div class="bar-l"><span>Kelengkapan data</span><span style="color:{warna_cov}">'
            f'{persen(cov)}</span></div></div>')
    st.html(f'<div class="ind-grid">{"".join(kartu)}</div>')
    st.caption("● = bobot indikator dalam skor. Ambang dan bobot bisa diubah di `config.py`. "
               "Cek ulang ambang pengadaan langsung ke Perpres terbaru sebelum dipakai.")
