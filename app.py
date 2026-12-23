"""Frontend Streamlit untuk Dashboard Pantura Flood (2015-2024).

Seluruh agregasi dan penyaringan data dijalankan di DuckDB melalui `src/queries.py`.
Koneksi DuckDB di-cache dengan `@st.cache_resource`, sedangkan hasil kueri
di-cache dengan `@st.cache_data`.
"""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import polars as pl
import streamlit as st

from src.queries import (
    bangun_filter,
    buat_koneksi,
    hitung_moving_average_polars,
    opsi_filter,
    query_kpi,
    query_perbandingan_tahunan,
    query_profil_hidrologi,
    query_ringkasan_wilayah,
    query_sampel,
    query_scatter_hidrologi,
    query_tren_temporal,
)
from src.utils import (
    format_angka_ringkas,
    format_persen,
    label_bulan,
    label_pesisir,
)

# ---------------------------------------------------------------------------
# Konfigurasi Halaman
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Pantura Flood | Dashboard Analitik",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
    :root { color-scheme: light; }
    .stApp { background: #f3f8fb; color: #123047; }
    [data-testid="stSidebar"], [data-testid="collapsedControl"] { display: none; }
    .block-container { max-width: 1240px; padding-top: 4.5rem; padding-bottom: 3rem; }
    header[data-testid="stHeader"] { background: #f3f8fb; }
    .site-nav { display: flex; align-items: center; height: 62px; color: #073b52; }
    .site-brand { display: flex; align-items: center; gap: .7rem; font-weight: 800;
        font-size: 1.15rem; letter-spacing: -.02em; }
    .site-logo { display: inline-grid; place-items: center; width: 2.2rem; height: 2.2rem;
        border-radius: 10px; background: #087f8c; color: white; font-size: 1.2rem; }
    .site-tag { color: #577384; font-size: .82rem; font-weight: 600; }
    .landing { display: grid; grid-template-columns: 1.1fr .9fr; align-items: center;
        min-height: 480px; gap: 2rem; padding: 3.2rem 1rem; margin-bottom: 1rem;
        background: radial-gradient(circle at 74% 44%, #d8f5f3, transparent 38%),
                    linear-gradient(125deg, #ffffff 25%, #ecf9f9 75%, #e9f0ff);
        border-radius: 24px; border: 1px solid #e1edef; overflow: hidden; }
    .landing-copy { padding-left: 2rem; position: relative; z-index: 1; }
    .landing-kicker { display: inline-block; color: #087f8c; background: #e0f5f2;
        border: 1px solid #b9e8e1; border-radius: 100px; padding: .5rem .9rem;
        font-size: .85rem; font-weight: 700; margin-bottom: 1.5rem; }
    .landing h1 { color: #102338; font-size: clamp(2.7rem, 5vw, 4.4rem);
        line-height: 1.1; letter-spacing: -.055em; margin: 0 0 1.2rem; }
    .landing h1 em { color: #0a948e; font-style: normal; }
    .landing p { color: #506679; font-size: 1.13rem; line-height: 1.75;
        max-width: 570px; margin: 0; }
    .landing-art { width: min(410px, 95%); aspect-ratio: 1; border-radius: 50%;
        margin: auto; display: grid; place-items: center; position: relative;
        background: radial-gradient(circle, #d8f7f1 0 45%, #b6e7e4 46% 48%,
            transparent 49% 57%, #a5ddda 58% 59%, transparent 60%);
        box-shadow: 0 0 0 1px #c3e8e5; }
    .landing-art:before { content: ""; width: 68%; height: 68%; border-radius: 50%;
        background: linear-gradient(155deg, #0a5b72, #0ba49c); box-shadow: 0 20px 45px #0b797c33; }
    .landing-art span { position: absolute; font-size: 6.5rem; filter: drop-shadow(0 10px 12px #053c5544); }
    .landing-art small { position: absolute; bottom: 7%; right: -3%; background: white;
        color: #123047; padding: .8rem 1rem; border-radius: 13px;
        box-shadow: 0 12px 30px #073b5220; font-weight: 700; }
    @media(max-width: 800px) { .landing { grid-template-columns: 1fr; padding: 2rem 1rem; }
        .landing-copy { padding-left: .5rem; } .landing-art { width: 250px; } }
    .hero { position: relative; overflow: hidden;
        background: linear-gradient(110deg, #073b52 0%, #075b70 62%, #087f8c 100%);
        border-radius: 24px; padding: 2.5rem 2.7rem; color: white; margin-bottom: 1rem;
        box-shadow: 0 16px 34px rgba(7, 59, 82, .14); }
    .hero:after { content: ""; position: absolute; width: 410px; height: 410px;
        right: -70px; top: -200px; border-radius: 50%; border: 65px solid rgba(255,255,255,.07); }
    .hero .eyebrow { text-transform: uppercase; letter-spacing: .16em; font-size: .75rem;
        font-weight: 700; color: #a9e9eb; margin-bottom: .6rem; }
    .hero h1 { color: white; font-size: clamp(2rem, 4vw, 3.2rem); margin: 0 0 .5rem; }
    .hero p { color: #e5f7f8; max-width: 690px; font-size: 1.06rem; line-height: 1.65; margin: 0; }
    .hero-pill { display: inline-block; margin-top: 1.4rem; padding: .4rem .8rem;
        border-radius: 100px; color: #e5f7f8; background: rgba(255,255,255,.13);
        border: 1px solid rgba(255,255,255,.2); font-size: .8rem; }
    [data-testid="stMetric"] { background: white; border: 1px solid #d9e9ee;
        border-radius: 16px; padding: 1.25rem; min-height: 118px;
        box-shadow: 0 5px 18px rgba(7, 59, 82, .05); }
    [data-testid="stMetricLabel"] { color: #496a7a; }
    [data-testid="stMetricValue"] { color: #075b70; }
    [class*="st-key-nav_"] button { border: 0; background: transparent;
        color: #506679; font-weight: 650; box-shadow: none; border-radius: 0;
        white-space: nowrap; min-height: 2.8rem; }
    [class*="st-key-nav_"] button:hover { background: #edf8f7; color: #087f8c; }
    .st-key-nav_cta button { background: #0a948e !important; color: #fff !important;
        border: 1px solid #0a948e !important; border-radius: 10px !important;
        min-height: 2.8rem; font-weight: 700; box-shadow: 0 8px 18px #0a948e30 !important; }
    .st-key-nav_cta button:hover { background: #087f8c !important;
        border-color: #087f8c !important; color: #fff !important; }
    [data-testid="stPlotlyChart"] { background: white; border: 1px solid #d9e9ee;
        border-radius: 16px; padding: .6rem; box-shadow: 0 4px 18px rgba(7,59,82,.04); }
    h3 { color: #123047; letter-spacing: -.025em; }
    .note { background: #e5f5f5; border-left: 4px solid #0b8d96; border-radius: 8px;
        padding: .8rem 1rem; color: #245164; margin: 1rem 0; }
    .footer { border-top: 1px solid #c9e1e9; padding-top: 1rem; margin-top: 2rem;
        color: #496a7a; font-size: .9rem; }
    [data-testid="stVerticalBlockBorderWrapper"]:has([data-testid="stMultiSelect"]) {
        background: white; border: 1px solid #d9e9ee; border-radius: 16px;
        padding: 1rem 1.25rem; margin: .8rem 0 1rem;
    }
</style>
""", unsafe_allow_html=True)

def buka_halaman(tujuan: str) -> None:
    st.session_state["main_nav"] = tujuan

if "main_nav" not in st.session_state:
    st.session_state["main_nav"] = "Beranda"
halaman = st.session_state["main_nav"]
nav_items = [
    ("Beranda", "beranda"),
    ("Tren Temporal", "tren"),
    ("Hujan & Debit", "hidro"),
    ("Perbandingan Wilayah", "wilayah"),
    ("Data Detail", "data"),
]
active_key = next(key for label, key in nav_items if label == halaman)
st.markdown(
    f"<style>.st-key-nav_{active_key} button {{color:#087f8c !important; "
    "border-bottom:3px solid #0a948e !important;}}</style>",
    unsafe_allow_html=True,
)

brand_col, menu_col, action_col = st.columns([1.25, 3.7, 1.2], vertical_alignment="center")
with brand_col:
    st.markdown("""<div class="site-nav"><div class="site-brand">
    <span class="site-logo">≈</span>Pantura Flood</div></div>""", unsafe_allow_html=True)
with menu_col:
    menu_columns = st.columns(5, gap="small")
    for column, (label, key) in zip(menu_columns, nav_items):
        with column:
            st.button(label, key=f"nav_{key}", use_container_width=True,
                      on_click=buka_halaman, args=(label,))
with action_col:
    st.button("Mulai Analisis →", type="primary", use_container_width=True,
              key="nav_cta", on_click=buka_halaman, args=("Tren Temporal",))
st.divider()

if halaman == "Beranda":
    st.markdown("""
<div class="landing">
  <div class="landing-copy">
    <span class="landing-kicker">✦ EKSPLORASI DATA PANTURA JAWA</span>
    <h1>Memahami pola <em>potensi banjir</em> di Pantura Jawa</h1>
    <p>Jelajahi perubahan curah hujan, debit sungai, dan indikator potensi banjir
    pada 324 kecamatan sepanjang 2015–2024.</p>
  </div>
  <div class="landing-art"><span>🌊</span><small>2015–2024 · 324 kecamatan</small></div>
</div>
""", unsafe_allow_html=True)
    cta1, cta2, _ = st.columns([1.3, 1.3, 4])
    with cta1:
        st.button("Mulai Analisis →", type="primary", use_container_width=True,
                  on_click=buka_halaman, args=("Tren Temporal",))
    with cta2:
        st.button("Lihat Wilayah", use_container_width=True,
                  on_click=buka_halaman, args=("Perbandingan Wilayah",))
else:
    st.markdown("""
<div class="hero">
  <div class="eyebrow">Pantura Flood · Dashboard Analitik</div>
  <h1>Analisis Pantura Jawa</h1>
  <p>Eksplorasi data historis curah hujan, debit sungai, dan indikator potensi banjir.</p>
</div>
""", unsafe_allow_html=True)
st.markdown("""<div class="note">Data ini menunjukkan indikator historis berdasarkan ambang debit sungai.
Label positif bukan kejadian banjir terverifikasi atau peringatan dini real-time.</div>""",
    unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Caching Koneksi (@st.cache_resource) & Hasil Kueri (@st.cache_data)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Menghubungkan DuckDB ke dataset Parquet Pantura Flood...")
def get_connection():
    """Menyimpan koneksi DuckDB + VIEW `flood` sekali per proses aplikasi."""
    return buat_koneksi()


@st.cache_data(show_spinner=False)
def get_filter_options() -> dict:
    """Mengambil daftar pilihan filter unik dari Parquet."""
    con = get_connection()
    return opsi_filter(con)


@st.cache_data(show_spinner=False)
def get_kpi(
    years: tuple[int, ...],
    months: tuple[int, ...],
    districts: tuple[str, ...],
    coastal: int | None,
) -> dict:
    con = get_connection()
    where, params = bangun_filter(
        years=years,
        months=months,
        district_ids=districts,
        coastal=coastal,
    )
    return query_kpi(con, where, params)


@st.cache_data(show_spinner=False)
def get_tren_temporal(
    years: tuple[int, ...],
    months: tuple[int, ...],
    districts: tuple[str, ...],
    coastal: int | None,
    granularitas: str,
) -> pl.DataFrame:
    con = get_connection()
    where, params = bangun_filter(
        years=years,
        months=months,
        district_ids=districts,
        coastal=coastal,
    )
    df = query_tren_temporal(con, where, params, granularitas=granularitas)
    if df.height >= 3:
        df = hitung_moving_average_polars(df, col_name="rata_rain_1d", window_size=3)
    return df


@st.cache_data(show_spinner=False)
def get_perbandingan_tahunan(
    years: tuple[int, ...],
    months: tuple[int, ...],
    districts: tuple[str, ...],
    coastal: int | None,
) -> pl.DataFrame:
    con = get_connection()
    where, params = bangun_filter(
        years=years,
        months=months,
        district_ids=districts,
        coastal=coastal,
    )
    return query_perbandingan_tahunan(con, where, params)


@st.cache_data(show_spinner=False)
def get_profil_hidrologi(
    years: tuple[int, ...],
    months: tuple[int, ...],
    districts: tuple[str, ...],
    coastal: int | None,
    granularitas: str,
) -> pl.DataFrame:
    con = get_connection()
    where, params = bangun_filter(
        years=years,
        months=months,
        district_ids=districts,
        coastal=coastal,
    )
    return query_profil_hidrologi(con, where, params, granularitas=granularitas)


@st.cache_data(show_spinner=False)
def get_scatter_hidrologi(
    years: tuple[int, ...],
    months: tuple[int, ...],
    districts: tuple[str, ...],
    coastal: int | None,
    limit: int = 2500,
) -> pl.DataFrame:
    con = get_connection()
    where, params = bangun_filter(
        years=years,
        months=months,
        district_ids=districts,
        coastal=coastal,
    )
    return query_scatter_hidrologi(con, where, params, limit=limit)


@st.cache_data(show_spinner=False)
def get_ringkasan_wilayah(
    years: tuple[int, ...],
    months: tuple[int, ...],
    districts: tuple[str, ...],
    coastal: int | None,
) -> pl.DataFrame:
    con = get_connection()
    where, params = bangun_filter(
        years=years,
        months=months,
        district_ids=districts,
        coastal=coastal,
    )
    return query_ringkasan_wilayah(con, where, params)


@st.cache_data(show_spinner=False)
def get_sampel(
    years: tuple[int, ...],
    months: tuple[int, ...],
    districts: tuple[str, ...],
    coastal: int | None,
    limit: int = 500,
) -> pl.DataFrame:
    con = get_connection()
    where, params = bangun_filter(
        years=years,
        months=months,
        district_ids=districts,
        coastal=coastal,
    )
    return query_sampel(con, where, params, limit=limit)


# ---------------------------------------------------------------------------
# Filter interaktif di area utama
# ---------------------------------------------------------------------------
opsi = get_filter_options()
daftar_tahun = opsi["years"] or []
daftar_bulan = opsi["months"] or []
daftar_kecamatan = opsi["district_ids"] or []

min_year = int(min(daftar_tahun)) if daftar_tahun else 2015
max_year = int(max(daftar_tahun)) if daftar_tahun else 2024

if "filter_year_range" not in st.session_state:
    st.session_state["filter_year_range"] = (min_year, max_year)
if "filter_months" not in st.session_state:
    st.session_state["filter_months"] = []
if "filter_districts" not in st.session_state:
    st.session_state["filter_districts"] = []
if "filter_coastal" not in st.session_state:
    st.session_state["filter_coastal"] = "Semua"


def reset_filters() -> None:
    """Mengembalikan seluruh filter ke kondisi awal."""
    st.session_state["filter_year_range"] = (min_year, max_year)
    st.session_state["filter_months"] = []
    st.session_state["filter_districts"] = []
    st.session_state["filter_coastal"] = "Semua"


with st.container(border=True):
    title_col, reset_col = st.columns([5, 1])
    title_col.subheader("🔍 Filter Analisis")
    reset_col.button("🔄 Reset", on_click=reset_filters, use_container_width=True)

    year_col, month_col, district_col, coast_col = st.columns([1.25, 1, 1.5, 1])
    with year_col:
        rentang_tahun = st.slider(
            "Rentang Tahun", min_value=min_year, max_value=max_year,
            key="filter_year_range",
        )
    with month_col:
        bulan_terpilih = tuple(st.multiselect(
            "Bulan", options=daftar_bulan, format_func=label_bulan,
            key="filter_months", placeholder="Semua bulan",
        ))
    with district_col:
        kecamatan_terpilih = tuple(st.multiselect(
            "Kecamatan", options=daftar_kecamatan,
            key="filter_districts", placeholder="Semua kecamatan",
        ))
    with coast_col:
        pilihan_pesisir = st.selectbox(
            "Wilayah", options=["Semua", "Pesisir (1)", "Non-Pesisir (0)"],
            key="filter_coastal",
        )
    st.caption(f"Data tersedia: {opsi['tgl_min']} s.d. {opsi['tgl_max']}")

tahun_terpilih = tuple(y for y in daftar_tahun if rentang_tahun[0] <= y <= rentang_tahun[1])
coastal_filter = (
    1 if pilihan_pesisir == "Pesisir (1)" else (0 if pilihan_pesisir == "Non-Pesisir (0)" else None)
)

# ---------------------------------------------------------------------------
# KPI
# ---------------------------------------------------------------------------
kpi = get_kpi(tahun_terpilih, bulan_terpilih, kecamatan_terpilih, coastal_filter)

col1, col2, col3, col4 = st.columns(4)
col1.metric(
    "Total Catatan Pengamatan",
    f"{kpi['total_catatan']:,}",
    help="Jumlah baris pengamatan harian sesuai filter aktif.",
)
col2.metric(
    "Catatan Label Positif",
    format_angka_ringkas(kpi["catatan_positif"]),
    help="Jumlah catatan dengan flood_label = 1 (bukan jumlah kejadian banjir terverifikasi).",
)
col3.metric(
    "Proporsi Label Positif",
    format_persen(kpi["proporsi_positif_pct"]),
    help="Persentase catatan berlabel positif terhadap total catatan terfilter.",
)
col4.metric(
    "Rata-rata Curah Hujan Harian",
    f"{kpi['rata_rain_1d']:.2f} mm",
    help="Rata-rata akumulasi curah hujan 1 hari (rain_1d) pada data terfilter.",
)

if kpi["total_catatan"] == 0:
    st.warning("Tidak ada data yang cocok dengan kombinasi filter terpilih.")
    st.stop()

# ---------------------------------------------------------------------------
# Panel Visualisasi Utama
# ---------------------------------------------------------------------------
if halaman == "Beranda":
    st.subheader("Sekilas Pantura Flood")
    st.write(
        "Gunakan menu di atas untuk melihat tren waktu, hubungan hujan dan debit sungai, "
        "perbandingan kecamatan, serta cuplikan data. Filter di atas berlaku untuk semua halaman."
    )

if halaman == "Tren Temporal":
    st.subheader("Tren Historis Indikator Potensi Banjir")
    label_gran = {
        "Bulanan": "month",
        "Tahunan": "year",
        "Mingguan": "week",
        "Harian": "day",
    }
    gran_pilihan = st.radio(
        "Granularitas Waktu:",
        options=list(label_gran.keys()),
        horizontal=True,
        key="gran_tab1",
    )
    df_tren = get_tren_temporal(
        tahun_terpilih,
        bulan_terpilih,
        kecamatan_terpilih,
        coastal_filter,
        label_gran[gran_pilihan],
    )

    if not df_tren.is_empty():
        pd_tren = df_tren.to_pandas()
        fig_tren = go.Figure()
        fig_tren.add_trace(
            go.Bar(
                x=pd_tren["periode"],
                y=pd_tren["catatan_positif"],
                name="Catatan Label Positif",
                marker_color="#3b82f6",
                opacity=0.75,
            )
        )
        fig_tren.add_trace(
            go.Scatter(
                x=pd_tren["periode"],
                y=pd_tren["rata_rain_1d"],
                name="Rata-rata rain_1d (mm)",
                yaxis="y2",
                mode="lines",
                line=dict(color="#0ea5e9", width=2),
            )
        )
        if "ma_3" in pd_tren.columns:
            fig_tren.add_trace(
                go.Scatter(
                    x=pd_tren["periode"],
                    y=pd_tren["ma_3"],
                    name="Moving Avg rain_1d (3 periode)",
                    yaxis="y2",
                    mode="lines",
                    line=dict(color="#1d4ed8", width=2.5, dash="dash"),
                )
            )
        fig_tren.update_layout(
            template="plotly_white",
            hovermode="x unified",
            yaxis=dict(title="Jumlah Catatan Label Positif"),
            yaxis2=dict(title="Curah Hujan 1 Hari (mm)", overlaying="y", side="right"),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        )
        st.plotly_chart(fig_tren, use_container_width=True, theme=None)

        st.subheader("Perbandingan Pola Bulanan Antar-Tahun")
        df_yoy = get_perbandingan_tahunan(
            tahun_terpilih,
            bulan_terpilih,
            kecamatan_terpilih,
            coastal_filter,
        )
        if not df_yoy.is_empty():
            pd_yoy = df_yoy.with_columns(
                pl.col("year").cast(pl.Utf8).alias("tahun_str")
            ).to_pandas()
            fig_yoy = px.line(
                pd_yoy,
                x="month",
                y="proporsi_positif_pct",
                color="tahun_str",
                markers=True,
                template="plotly_white",
                labels={
                    "month": "Bulan (1–12)",
                    "proporsi_positif_pct": "Proporsi Label Positif (%)",
                    "tahun_str": "Tahun",
                },
            )
            fig_yoy.update_xaxes(dtick=1)
            st.plotly_chart(fig_yoy, use_container_width=True, theme=None)

if halaman == "Hujan & Debit":
    st.subheader("Profil Akumulasi Curah Hujan & Dinamika Debit Sungai")
    df_hidro = get_profil_hidrologi(
        tahun_terpilih,
        bulan_terpilih,
        kecamatan_terpilih,
        coastal_filter,
        "month",
    )
    if not df_hidro.is_empty():
        pd_hidro = df_hidro.to_pandas()
        c_rain, c_disc = st.columns(2)

        with c_rain:
            fig_rain = px.line(
                pd_hidro,
                x="periode",
                y=["rata_rain_1d", "rata_rain_3d", "rata_rain_7d", "rata_rain_30d"],
                template="plotly_white",
                title="Rata-rata Akumulasi Curah Hujan (1, 3, 7, 30 Hari)",
                labels={"value": "Curah Hujan (mm)", "periode": "Periode", "variable": "Jendela"},
            )
            st.plotly_chart(fig_rain, use_container_width=True, theme=None)

        with c_disc:
            fig_disc = px.line(
                pd_hidro,
                x="periode",
                y=["rata_disc_now", "rata_disc_7d_mean", "rata_disc_change_3d"],
                template="plotly_white",
                title="Debit Sungai Saat Ini, Rata-rata 7 Hari & Perubahan 3 Hari",
                labels={"value": "Debit Sungai", "periode": "Periode", "variable": "Indikator"},
            )
            st.plotly_chart(fig_disc, use_container_width=True, theme=None)

    st.subheader("Sebaran Curah Hujan 7 Hari vs Debit Sungai (Sampel Terfilter)")
    df_scatter = get_scatter_hidrologi(
        tahun_terpilih,
        bulan_terpilih,
        kecamatan_terpilih,
        coastal_filter,
        limit=2500,
    )
    if not df_scatter.is_empty():
        pd_scatter = df_scatter.with_columns(
            pl.when(pl.col("flood_label") == 1)
            .then(pl.lit("Positif (1)"))
            .otherwise(pl.lit("Negatif (0)"))
            .alias("status_label")
        ).to_pandas()
        fig_scatter = px.scatter(
            pd_scatter,
            x="rain_7d",
            y="disc_now",
            color="status_label",
            color_discrete_map={"Positif (1)": "#ef4444", "Negatif (0)": "#60a5fa"},
            opacity=0.65,
            hover_data=["district_id", "date", "rain_1d", "disc_change_3d"],
            template="plotly_white",
            labels={
                "rain_7d": "Akumulasi Hujan 7 Hari (mm)",
                "disc_now": "Debit Sungai (disc_now)",
                "status_label": "flood_label",
            },
        )
        st.plotly_chart(fig_scatter, use_container_width=True, theme=None)

if halaman == "Perbandingan Wilayah":
    st.subheader("Ranking & Ringkasan Indikator Potensi Banjir per Kecamatan")
    st.info(
        "Peta choropleth kecamatan akan ditampilkan setelah pencocokan geometri GeoJSON "
        "`district_id` tersedia (Phase 3). Sebagai alternatif analisis spasial, panel ini "
        "menampilkan peringkat kecamatan dan perbandingan wilayah pesisir vs non-pesisir."
    )
    df_wilayah = get_ringkasan_wilayah(
        tahun_terpilih,
        bulan_terpilih,
        kecamatan_terpilih,
        coastal_filter,
    )
    if not df_wilayah.is_empty():
        top_n = st.slider("Tampilkan Top-N Kecamatan:", min_value=5, max_value=30, value=15)
        pd_top = (
            df_wilayah.head(top_n)
            .with_columns(
                pl.col("coastal")
                .map_elements(label_pesisir, return_dtype=pl.Utf8)
                .alias("kategori_pesisir")
            )
            .to_pandas()
        )
        fig_top = px.bar(
            pd_top.sort_values("proporsi_positif_pct", ascending=True),
            x="proporsi_positif_pct",
            y="district_id",
            color="kategori_pesisir",
            orientation="h",
            template="plotly_white",
            hover_data=["catatan_positif", "total_catatan", "rata_rain_1d", "rata_disc_now"],
            labels={
                "proporsi_positif_pct": "Proporsi Label Positif (%)",
                "district_id": "Kode Kecamatan (district_id)",
                "kategori_pesisir": "Wilayah",
            },
        )
        st.plotly_chart(fig_top, use_container_width=True, theme=None)
        st.dataframe(df_wilayah.to_pandas(), use_container_width=True)

if halaman == "Data Detail":
    st.subheader("Cuplikan Data Terfilter (Maksimal 500 Baris Terbaru)")
    df_sampel = get_sampel(
        tahun_terpilih,
        bulan_terpilih,
        kecamatan_terpilih,
        coastal_filter,
        limit=500,
    )
    pd_sampel = df_sampel.to_pandas()
    st.dataframe(pd_sampel, use_container_width=True)

    csv_bytes = pd_sampel.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="⬇️ Unduh Cuplikan Data (CSV)",
        data=csv_bytes,
        file_name="pantura_flood_filtered_sample.csv",
        mime="text/csv",
    )

st.markdown("""
<div class="footer">Dikembangkan oleh <strong>Rizqullah Atsir Dafa Childyasa Nusa</strong>
dan <strong>Ayesha Fahrelia Ningrum</strong> · Pantura Flood</div>
""", unsafe_allow_html=True)
