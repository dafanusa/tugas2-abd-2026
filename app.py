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
    page_title="Pantura Flood — Dashboard Analitik Historis",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("🌊 Pantura Flood — Pemantauan Historis Potensi Banjir (2015–2024)")
st.markdown(
    "Dashboard eksplorasi spasio-temporal indikator potensi banjir, curah hujan, "
    "dan debit sungai pada 324 kecamatan di wilayah Pantai Utara Jawa."
)
st.caption(
    "Catatan: `flood_label` merupakan indikator historis berbasis ambang debit sungai, "
    "bukan konfirmasi kejadian banjir aktual dan bukan sistem peringatan dini real-time."
)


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
# Sidebar Filter Interaktif
# ---------------------------------------------------------------------------
opsi = get_filter_options()
daftar_tahun = opsi["years"] or []
daftar_bulan = opsi["months"] or []
daftar_kecamatan = opsi["district_ids"] or []

min_year = int(min(daftar_tahun)) if daftar_tahun else 2015
max_year = int(max(daftar_tahun)) if daftar_tahun else 2024

st.sidebar.header("🔍 Filter Analisis")

if "filter_year_range" not in st.session_state:
    st.session_state["filter_year_range"] = (min_year, max_year)
if "filter_months" not in st.session_state:
    st.session_state["filter_months"] = []
if "filter_districts" not in st.session_state:
    st.session_state["filter_districts"] = []
if "filter_coastal" not in st.session_state:
    st.session_state["filter_coastal"] = "Semua"


def reset_filters() -> None:
    """Mengembalikan seluruh filter sidebar ke kondisi awal."""
    st.session_state["filter_year_range"] = (min_year, max_year)
    st.session_state["filter_months"] = []
    st.session_state["filter_districts"] = []
    st.session_state["filter_coastal"] = "Semua"


st.sidebar.button("🔄 Reset Filter", on_click=reset_filters, use_container_width=True)

rentang_tahun = st.sidebar.slider(
    "Rentang Tahun:",
    min_value=min_year,
    max_value=max_year,
    key="filter_year_range",
)
tahun_terpilih = tuple(y for y in daftar_tahun if rentang_tahun[0] <= y <= rentang_tahun[1])

bulan_terpilih = tuple(
    st.sidebar.multiselect(
        "Bulan (kosong = semua):",
        options=daftar_bulan,
        format_func=label_bulan,
        key="filter_months",
    )
)

kecamatan_terpilih = tuple(
    st.sidebar.multiselect(
        "Kecamatan / district_id (kosong = semua):",
        options=daftar_kecamatan,
        key="filter_districts",
    )
)

pilihan_pesisir = st.sidebar.radio(
    "Kategori Wilayah Pesisir (`coastal`):",
    options=["Semua", "Pesisir (1)", "Non-Pesisir (0)"],
    key="filter_coastal",
)
coastal_filter = (
    1 if pilihan_pesisir == "Pesisir (1)" else (0 if pilihan_pesisir == "Non-Pesisir (0)" else None)
)

st.sidebar.divider()
st.sidebar.caption(f"Rentang data tersedia: {opsi['tgl_min']} s.d. {opsi['tgl_max']}")

# ---------------------------------------------------------------------------
# KPI Metric Cards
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
# Panel Visualisasi Utama (4 Tab sesuai Rancangan Arsitektur)
# ---------------------------------------------------------------------------
tab1, tab2, tab3, tab4 = st.tabs(
    [
        "📈 Tren Temporal",
        "🌧️ Curah Hujan & Debit Sungai",
        "🗺️ Perbandingan Wilayah",
        "📋 Tabel Data Detail",
    ]
)

with tab1:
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
        st.plotly_chart(fig_tren, use_container_width=True)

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
            st.plotly_chart(fig_yoy, use_container_width=True)

with tab2:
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
            st.plotly_chart(fig_rain, use_container_width=True)

        with c_disc:
            fig_disc = px.line(
                pd_hidro,
                x="periode",
                y=["rata_disc_now", "rata_disc_7d_mean", "rata_disc_change_3d"],
                template="plotly_white",
                title="Debit Sungai Saat Ini, Rata-rata 7 Hari & Perubahan 3 Hari",
                labels={"value": "Debit Sungai", "periode": "Periode", "variable": "Indikator"},
            )
            st.plotly_chart(fig_disc, use_container_width=True)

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
        st.plotly_chart(fig_scatter, use_container_width=True)

with tab3:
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
        st.plotly_chart(fig_top, use_container_width=True)
        st.dataframe(df_wilayah.to_pandas(), use_container_width=True)

with tab4:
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
