"""Komponen tampilan dashboard: CSS, kartu HTML, sparkline, dan gaya grafik."""

import base64
from html import escape

import plotly.graph_objects as go
import streamlit as st

# --- Palet (satu sumber kebenaran warna) -------------------------------------
AKSEN = "#6C8CFF"
UNGU = "#A78BFA"
TEAL = "#2DD4BF"
AMBER = "#FFB547"
WARNA_LEVEL = {"Tinggi": "#FF5C7A", "Sedang": "#FFB547", "Rendah": "#2ED3A0"}
TEKS = "#E6E9F2"
TEKS_REDUP = "#8B95B5"
GRID = "rgba(255,255,255,0.06)"
FONT = "Plus Jakarta Sans, Inter, system-ui, sans-serif"
PLOTLY_CONFIG = {"displayModeBar": False}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

.stApp {
  font-family: 'Plus Jakarta Sans', Inter, system-ui, sans-serif;
  background:
    radial-gradient(1100px 500px at 8% -10%, rgba(108,140,255,.16), transparent 60%),
    radial-gradient(900px 500px at 100% 0%, rgba(167,139,250,.12), transparent 55%),
    radial-gradient(800px 600px at 50% 120%, rgba(45,212,191,.06), transparent 60%),
    #0A0F1E;
}
.stApp p, .stApp label, .stApp input, .stApp textarea, .stApp h1, .stApp h2, .stApp h3,
.stApp h4, .stApp h5, .stApp li { font-family: 'Plus Jakarta Sans', Inter, system-ui, sans-serif; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stMainBlockContainer"], .block-container { padding-top: 1.6rem; max-width: 1440px; }

/* Sidebar */
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #0F1730 0%, #0B1124 100%);
  border-right: 1px solid rgba(255,255,255,.06);
}
.brand { display:flex; gap:12px; align-items:center; margin: 4px 0 18px; }
.brand-logo { width:42px; height:42px; border-radius:12px; display:grid; place-items:center;
  background: linear-gradient(135deg, #FF5C7A, #A78BFA); font-size:20px;
  box-shadow: 0 8px 24px rgba(255,92,122,.35); }
.brand-name { font-weight:800; font-size:15px; color:#fff; line-height:1.2; }
.brand-sub { font-size:12px; color:#8B95B5; }
.side-note { font-size:12px; color:#8B95B5; line-height:1.55; padding:12px 14px; border-radius:12px;
  background: rgba(255,181,71,.07); border:1px solid rgba(255,181,71,.18); }

/* Hero */
.hero { position:relative; overflow:hidden; border-radius:24px; padding:34px 36px 28px;
  background: linear-gradient(135deg, rgba(108,140,255,.18), rgba(167,139,250,.10) 45%, rgba(255,92,122,.10));
  border:1px solid rgba(255,255,255,.09); margin-bottom: 6px; animation: naik .5s ease both; }
.hero::after { content:""; position:absolute; right:-120px; top:-140px; width:420px; height:420px;
  border-radius:50%; background: radial-gradient(circle, rgba(255,92,122,.35), transparent 65%);
  filter: blur(10px); }
.hero-eyebrow { display:inline-flex; gap:8px; align-items:center; font-size:12px; font-weight:700;
  letter-spacing:.12em; text-transform:uppercase; color:#C7D2FE; padding:6px 12px; border-radius:999px;
  background: rgba(108,140,255,.14); border:1px solid rgba(108,140,255,.3); }
.hero-eyebrow .live { width:8px; height:8px; border-radius:50%; background:#2ED3A0;
  box-shadow:0 0 0 0 rgba(46,211,160,.7); animation: denyut 2s infinite; }
.hero h1 { font-size: clamp(28px, 4vw, 46px); line-height:1.08; font-weight:800; margin:16px 0 10px;
  color:#fff; letter-spacing:-.02em; padding:0; }
.hero h1 span { background: linear-gradient(90deg, #FF8FA3, #A78BFA 55%, #6C8CFF);
  -webkit-background-clip:text; background-clip:text; color:transparent; }
.hero p { color:#B4BDD8; max-width:760px; font-size:15px; margin:0 0 18px; position:relative; z-index:1; }
.hero-meta { display:flex; flex-wrap:wrap; gap:8px; position:relative; z-index:1; }
.pill { font-size:12.5px; color:#DDE3F5; padding:6px 12px; border-radius:999px;
  background: rgba(255,255,255,.06); border:1px solid rgba(255,255,255,.1); }

/* KPI */
.kpi-grid { display:grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap:14px; }
.kpi { position:relative; overflow:hidden; border-radius:18px; padding:18px 18px 10px;
  background: linear-gradient(180deg, rgba(255,255,255,.05), rgba(255,255,255,.015));
  border:1px solid rgba(255,255,255,.08); transition: transform .2s ease, border-color .2s ease;
  animation: naik .5s ease both; }
.kpi:hover { transform: translateY(-3px); border-color: color-mix(in srgb, var(--c) 55%, transparent); }
.kpi::before { content:""; position:absolute; inset:0 0 auto 0; height:3px;
  background: linear-gradient(90deg, var(--c), transparent); }
.kpi-top { display:flex; align-items:center; gap:10px; }
.kpi-ico { width:34px; height:34px; border-radius:10px; display:grid; place-items:center; font-size:17px;
  background: color-mix(in srgb, var(--c) 18%, transparent); }
.kpi-label { color:#AEB7D3; font-size:13px; font-weight:600; }
.kpi-info { margin-left:auto; color:#6B7699; font-size:13px; cursor:help; }
.kpi-val { font-size:32px; font-weight:800; color:#fff; margin:10px 0 2px; letter-spacing:-.02em; }
.kpi-val.kecil { font-size:18px; line-height:1.3; margin-top:12px; }
.kpi-sub { font-size:12.5px; color:#8B95B5; }
.kpi-sub b { color: var(--c); font-weight:700; }
.kpi .spark { display:block; width:100%; height:46px; margin-top:6px; }

/* Kartu konten (container ber-key "card...") */
[class*="st-key-card"] { border-radius:20px; padding:18px 20px 12px;
  background: linear-gradient(180deg, rgba(255,255,255,.045), rgba(255,255,255,.015));
  border:1px solid rgba(255,255,255,.08); animation: naik .5s ease both; }
.card-h { display:flex; align-items:center; gap:10px; font-weight:700; font-size:16px; color:#fff; }
.card-h .dot { width:10px; height:10px; border-radius:3px; }
.card-sub { color:#8B95B5; font-size:12.5px; margin:4px 0 2px; }
.sec-h { font-size:20px; font-weight:800; color:#fff; margin:8px 0 2px; letter-spacing:-.01em; }
.sec-sub { color:#8B95B5; font-size:13px; margin-bottom:6px; }

/* Sorotan */
.hl-grid { display:grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap:14px; }
.hl { position:relative; border-radius:18px; padding:16px 16px 14px; overflow:hidden;
  background: linear-gradient(160deg, color-mix(in srgb, var(--c) 14%, transparent), rgba(255,255,255,.02) 55%);
  border:1px solid color-mix(in srgb, var(--c) 30%, rgba(255,255,255,.06));
  transition: transform .2s ease; animation: naik .5s ease both; }
.hl:hover { transform: translateY(-3px); }
.hl-top { display:flex; justify-content:space-between; align-items:center; }
.lv { font-size:11.5px; font-weight:700; padding:4px 10px; border-radius:999px; color:var(--c);
  background: color-mix(in srgb, var(--c) 16%, transparent); }
.sk { font-size:12px; color:#AEB7D3; }
.sk b { font-size:20px; color:#fff; }
.hl-title { color:#fff; font-weight:700; font-size:14.5px; line-height:1.35; margin:12px 0 6px;
  display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; }
.hl-meta { color:#8B95B5; font-size:12.5px; }
.hl-val { color:#fff; font-size:18px; font-weight:800; margin:10px 0 8px; }
.chips { display:flex; flex-wrap:wrap; gap:6px; }
.chip { font-size:11.5px; padding:4px 9px; border-radius:8px; color:#FFD0D8;
  background: rgba(255,92,122,.12); border:1px solid rgba(255,92,122,.25); }
.chip.ok { color:#B9F5E2; background: rgba(46,211,160,.1); border-color: rgba(46,211,160,.25); }
.chip.na { color:#9AA3C0; background: rgba(255,255,255,.04); border-color: rgba(255,255,255,.1); }

/* Detail paket & metodologi */
.flag-grid { display:grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap:8px; }
.flag-row { display:flex; gap:12px; align-items:flex-start; padding:10px 12px; border-radius:12px;
  background: rgba(255,255,255,.03); border:1px solid rgba(255,255,255,.06); }
.flag-ico { font-size:18px; line-height:1.2; }
.flag-name { color:#fff; font-weight:700; font-size:13.5px; }
.flag-desc { color:#9AA3C0; font-size:12.5px; }
.flag-w { margin-left:auto; font-size:11.5px; color:#AEB7D3; white-space:nowrap; }
.ind-grid { display:grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap:14px; }
.ind { border-radius:18px; padding:16px; background: rgba(255,255,255,.035);
  border:1px solid rgba(255,255,255,.08); }
.ind-h { display:flex; justify-content:space-between; align-items:center; color:#fff; font-weight:700; }
.w { letter-spacing:2px; color:#FF8FA3; font-size:13px; }
.ind p { color:#9AA3C0; font-size:13px; margin:8px 0; }
.ind .amb { font-size:12px; color:#C7D2FE; background: rgba(108,140,255,.1); padding:6px 10px;
  border-radius:8px; display:inline-block; }
.bar { height:6px; border-radius:6px; background: rgba(255,255,255,.07); margin-top:12px; overflow:hidden; }
.bar > i { display:block; height:100%; border-radius:6px; }
.bar-l { display:flex; justify-content:space-between; font-size:11.5px; color:#8B95B5; margin-top:6px; }

/* Tabs gaya pill */
[data-testid="stTabs"] [role="tablist"] { gap:6px !important; background: rgba(255,255,255,.04) !important;
  padding:6px !important; border-radius:14px; border:1px solid rgba(255,255,255,.08) !important;
  width:fit-content; max-width:100%; overflow-x:auto; margin: 18px 0 10px; box-shadow:none !important; }
[data-testid="stTab"] { height:40px; padding:0 18px !important; border-radius:10px !important;
  background:transparent !important; border:none !important; transition: background .2s ease; }
[data-testid="stTab"]:hover { background: rgba(255,255,255,.06) !important; }
[data-testid="stTab"] p { font-weight:600; }
[data-testid="stTab"][aria-selected="true"] {
  background: linear-gradient(135deg, rgba(108,140,255,.38), rgba(167,139,250,.30)) !important;
  box-shadow: inset 0 0 0 1px rgba(167,139,250,.4); }
[data-testid="stTab"][aria-selected="true"] p { color:#fff !important; }
[data-testid="stTabs"] [role="tablist"] > :not([role="tab"]) { display:none !important; }

[data-testid="stExpander"] details { border-radius:14px; border-color: rgba(255,181,71,.25);
  background: rgba(255,181,71,.05); }
[data-testid="stDataFrame"] { border-radius:12px; overflow:hidden; }

@keyframes naik { from { opacity:0; transform: translateY(8px); } to { opacity:1; transform:none; } }
@keyframes denyut { 0% { box-shadow:0 0 0 0 rgba(46,211,160,.6); } 70% { box-shadow:0 0 0 8px rgba(46,211,160,0); } 100% { box-shadow:0 0 0 0 rgba(46,211,160,0); } }
@media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }
@media (max-width: 640px) {
  .hero { padding:22px 18px 18px; border-radius:18px; }
  .hero-eyebrow { font-size:10.5px; }
  .kpi-grid { grid-template-columns: 1fr 1fr; gap:10px; }
  .kpi { padding:14px 12px 8px; }
  .kpi-val { font-size:22px; }
  .kpi-label { font-size:12px; }
  .kpi-info, .kpi-ico { display:none; }
}
</style>
"""


def pasang_css():
    st.html(CSS)


def e(x) -> str:
    return escape("" if x is None else str(x))


def sparkline(nilai: list[float], warna: str, uid: str, w: int = 260, h: int = 46) -> str:
    """SVG garis + area kecil untuk kartu KPI."""
    if len(nilai) < 2:
        return ""
    lo, hi = min(nilai), max(nilai)
    rentang = (hi - lo) or 1
    step = w / (len(nilai) - 1)
    pts = [(i * step, h - 4 - (v - lo) / rentang * (h - 10)) for i, v in enumerate(nilai)]
    garis = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"M0,{h} L" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f" L{w},{h} Z"
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" preserveAspectRatio="none">'
           f'<defs><linearGradient id="g{uid}" x1="0" y1="0" x2="0" y2="1">'
           f'<stop offset="0" stop-color="{warna}" stop-opacity=".35"/>'
           f'<stop offset="1" stop-color="{warna}" stop-opacity="0"/></linearGradient></defs>'
           f'<path d="{area}" fill="url(#g{uid})"/>'
           f'<polyline points="{garis}" fill="none" stroke="{warna}" stroke-width="2" '
           f'stroke-linejoin="round" stroke-linecap="round" vector-effect="non-scaling-stroke"/></svg>')
    # st.html membuang <svg> inline, jadi kirim sebagai gambar data URI.
    data = base64.b64encode(svg.encode()).decode()
    return f'<img class="spark" alt="" src="data:image/svg+xml;base64,{data}">'


def kartu_kpi(items: list[dict]) -> str:
    out = []
    for i, k in enumerate(items):
        out.append(
            f'<div class="kpi" style="--c:{k["warna"]}; animation-delay:{i * 60}ms" title="{e(k["help"])}">'
            f'<div class="kpi-top"><span class="kpi-ico">{k["ikon"]}</span>'
            f'<span class="kpi-label">{e(k["label"])}</span><span class="kpi-info">ⓘ</span></div>'
            f'<div class="kpi-val{" kecil" if k.get("kecil") else ""}">{e(k["nilai"])}</div>'
            f'<div class="kpi-sub">{k["sub"]}</div>'
            f'{sparkline(k.get("tren", []), k["warna"], str(i))}</div>')
    return f'<div class="kpi-grid">{"".join(out)}</div>'


def judul_kartu(teks: str, sub: str = "", warna: str = AKSEN):
    st.html(f'<div class="card-h"><span class="dot" style="background:{warna}"></span>{e(teks)}</div>'
            + (f'<div class="card-sub">{e(sub)}</div>' if sub else ""))


def judul_seksi(teks: str, sub: str = ""):
    st.html(f'<div class="sec-h">{e(teks)}</div>' + (f'<div class="sec-sub">{e(sub)}</div>' if sub else ""))


def gaya(fig: go.Figure, tinggi: int = 340, legenda: bool = False) -> go.Figure:
    fig.update_layout(
        height=tinggi, margin=dict(l=4, r=12, t=10, b=4), showlegend=legenda,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT, color="#C9D1E8", size=12),
        hoverlabel=dict(bgcolor="#151E3A", bordercolor="#2E3A66", font=dict(family=FONT, color="#fff"),
                        align="left"),
        legend=dict(orientation="h", y=1.08, x=0, title=None, bgcolor="rgba(0,0,0,0)"),
        bargap=0.28,
    )
    fig.update_xaxes(automargin=True, gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont=dict(color=TEKS_REDUP))
    fig.update_yaxes(automargin=True, gridcolor=GRID, zeroline=False, linecolor=GRID, tickfont=dict(color=TEKS_REDUP))
    return fig


def tampil_grafik(fig: go.Figure, **kw):
    st.plotly_chart(fig, theme=None, config=PLOTLY_CONFIG, **kw)
