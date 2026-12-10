"""Lapisan kueri (backend) dashboard Pantura Flood.

Semua kerja berat (filter, agregasi, sampling) dilakukan oleh DuckDB langsung
di atas file Parquet terurut (`data/processed/flood_sorted.parquet`).
Streamlit hanya menerima hasil ringkas (KPI, seri waktu, ringkasan kecamatan,
atau sampel terbatas), bukan 1,15 juta baris mentah sekaligus.

Modul ini sengaja tidak meng-import streamlit agar mudah diuji terpisah.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
import importlib.util
from pathlib import Path
import time

import duckdb
import polars as pl

ROOT_DIR = Path(__file__).resolve().parent.parent
PATH_PARQUET = ROOT_DIR / "data" / "processed" / "flood_sorted.parquet"
VIEW_NAME = "flood"


def _load_siapkan_data():
    module_path = ROOT_DIR / "data" / "download_data.py"
    spec = importlib.util.spec_from_file_location("download_data", module_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Tidak dapat memuat skrip data dari {module_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.siapkan_data


# ---------------------------------------------------------------------------
# 1. Koneksi DuckDB & VIEW di atas Parquet terurut
# ---------------------------------------------------------------------------
def buat_koneksi(path: Path = PATH_PARQUET) -> duckdb.DuckDBPyConnection:
    """Membuat koneksi DuckDB in-memory dengan VIEW `flood` di atas file Parquet.

    VIEW tidak menyalin data ke memori: setiap kueri memindai Parquet langsung
    (hanya kolom dan row group yang relevan dengan filter).
    """
    target = Path(path)
    if not target.exists() or target.stat().st_size == 0:
        siapkan_data = _load_siapkan_data()
        target = siapkan_data(target)

    con = duckdb.connect()
    con.execute(
        f"""
        CREATE OR REPLACE VIEW {VIEW_NAME} AS
        SELECT *
        FROM read_parquet('{target.as_posix()}')
        """
    )
    return con


def _jalankan(
    con: duckdb.DuckDBPyConnection,
    sql: str,
    params: list | None = None,
) -> pl.DataFrame:
    """Menjalankan kueri melalui cursor() terpisah agar aman lintas thread Streamlit."""
    cur = con.cursor()
    try:
        relation = cur.sql(sql, params=params or None)
        try:
            return relation.pl()
        except (AttributeError, Exception):
            return pl.from_arrow(relation.arrow())
    finally:
        cur.close()


# ---------------------------------------------------------------------------
# 2. Pembangun klausa WHERE berparameter (aman dari SQL injection)
# ---------------------------------------------------------------------------
def bangun_filter(
    years: Sequence[int] | None = None,
    months: Sequence[int] | None = None,
    district_ids: Sequence[str] | None = None,
    coastal: int | Sequence[int] | None = None,
    tgl_awal: date | None = None,
    tgl_akhir: date | None = None,
) -> tuple[str, list]:
    """Menyusun klausa WHERE berparameter beserta daftar nilai parameternya."""
    syarat: list[str] = []
    params: list = []

    if years:
        placeholders = ", ".join("?" * len(years))
        syarat.append(f"year IN ({placeholders})")
        params.extend(int(y) for y in years)

    if months:
        placeholders = ", ".join("?" * len(months))
        syarat.append(f"month IN ({placeholders})")
        params.extend(int(m) for m in months)

    if district_ids:
        placeholders = ", ".join("?" * len(district_ids))
        syarat.append(f"district_id IN ({placeholders})")
        params.extend(str(d) for d in district_ids)

    if coastal is not None:
        if isinstance(coastal, int) and not isinstance(coastal, bool):
            syarat.append("coastal = ?")
            params.append(int(coastal))
        elif isinstance(coastal, Sequence) and not isinstance(coastal, (str, bytes)) and coastal:
            placeholders = ", ".join("?" * len(coastal))
            syarat.append(f"coastal IN ({placeholders})")
            params.extend(int(c) for c in coastal)

    if tgl_awal is not None:
        syarat.append("date >= ?")
        params.append(tgl_awal)

    if tgl_akhir is not None:
        syarat.append("date <= ?")
        params.append(tgl_akhir)

    where = ("WHERE " + " AND ".join(syarat)) if syarat else ""
    return where, params


# ---------------------------------------------------------------------------
# 3. Kueri metadata filter & KPI dashboard
# ---------------------------------------------------------------------------
def opsi_filter(con: duckdb.DuckDBPyConnection) -> dict:
    """Mengambil daftar opsi filter unik dan rentang tanggal dari dataset."""
    df = _jalankan(
        con,
        f"""
        SELECT
            list(DISTINCT year ORDER BY year) AS years,
            list(DISTINCT month ORDER BY month) AS months,
            list(DISTINCT district_id ORDER BY district_id) AS district_ids,
            list(DISTINCT coastal ORDER BY coastal) AS coastal_values,
            MIN(date) AS tgl_min,
            MAX(date) AS tgl_max
        FROM {VIEW_NAME}
        """,
    )
    return df.row(0, named=True)


def query_kpi(con: duckdb.DuckDBPyConnection, where: str, params: list) -> dict:
    """Menghitung 4 metrik KPI utama sesuai filter aktif."""
    df = _jalankan(
        con,
        f"""
        SELECT
            COUNT(*) AS total_catatan,
            COALESCE(SUM(CASE WHEN flood_label = 1 THEN 1 ELSE 0 END), 0) AS catatan_positif,
            ROUND(COALESCE(AVG(CASE WHEN flood_label = 1 THEN 100.0 ELSE 0.0 END), 0.0), 2) AS proporsi_positif_pct,
            ROUND(COALESCE(AVG(rain_1d), 0.0), 2) AS rata_rain_1d,
            ROUND(COALESCE(AVG(disc_now), 0.0), 2) AS rata_disc_now
        FROM {VIEW_NAME} {where}
        """,
        params,
    )
    return df.row(0, named=True)


# ---------------------------------------------------------------------------
# 4. Kueri analitik per panel dashboard (hasil ringkas)
# ---------------------------------------------------------------------------
def query_tren_temporal(
    con: duckdb.DuckDBPyConnection,
    where: str,
    params: list,
    granularitas: str = "month",
) -> pl.DataFrame:
    """Agregasi deret waktu jumlah catatan positif, proporsi, curah hujan, dan debit."""
    if granularitas not in {"day", "week", "month", "year"}:
        raise ValueError("granularitas harus salah satu dari: day, week, month, year")

    return _jalankan(
        con,
        f"""
        SELECT
            date_trunc('{granularitas}', date) AS periode,
            COUNT(*) AS total_catatan,
            SUM(CASE WHEN flood_label = 1 THEN 1 ELSE 0 END) AS catatan_positif,
            ROUND(AVG(CASE WHEN flood_label = 1 THEN 100.0 ELSE 0.0 END), 2) AS proporsi_positif_pct,
            ROUND(AVG(rain_1d), 2) AS rata_rain_1d,
            ROUND(AVG(disc_now), 2) AS rata_disc_now
        FROM {VIEW_NAME} {where}
        GROUP BY 1
        ORDER BY 1 ASC
        """,
        params,
    )


def query_perbandingan_tahunan(
    con: duckdb.DuckDBPyConnection,
    where: str,
    params: list,
) -> pl.DataFrame:
    """Agregasi per tahun dan bulan untuk perbandingan pola musiman antar-tahun."""
    return _jalankan(
        con,
        f"""
        SELECT
            year,
            month,
            COUNT(*) AS total_catatan,
            SUM(CASE WHEN flood_label = 1 THEN 1 ELSE 0 END) AS catatan_positif,
            ROUND(AVG(CASE WHEN flood_label = 1 THEN 100.0 ELSE 0.0 END), 2) AS proporsi_positif_pct,
            ROUND(AVG(rain_1d), 2) AS rata_rain_1d,
            ROUND(AVG(disc_now), 2) AS rata_disc_now
        FROM {VIEW_NAME} {where}
        GROUP BY year, month
        ORDER BY year ASC, month ASC
        """,
        params,
    )


def query_profil_hidrologi(
    con: duckdb.DuckDBPyConnection,
    where: str,
    params: list,
    granularitas: str = "month",
) -> pl.DataFrame:
    """Agregasi jendela curah hujan (1d/3d/7d/30d) dan dinamika debit sungai."""
    if granularitas not in {"day", "week", "month", "year"}:
        raise ValueError("granularitas harus salah satu dari: day, week, month, year")

    return _jalankan(
        con,
        f"""
        SELECT
            date_trunc('{granularitas}', date) AS periode,
            ROUND(AVG(rain_1d), 2) AS rata_rain_1d,
            ROUND(AVG(rain_3d), 2) AS rata_rain_3d,
            ROUND(AVG(rain_7d), 2) AS rata_rain_7d,
            ROUND(AVG(rain_30d), 2) AS rata_rain_30d,
            ROUND(AVG(disc_now), 2) AS rata_disc_now,
            ROUND(AVG(disc_7d_mean), 2) AS rata_disc_7d_mean,
            ROUND(AVG(disc_change_3d), 2) AS rata_disc_change_3d,
            SUM(CASE WHEN flood_label = 1 THEN 1 ELSE 0 END) AS catatan_positif
        FROM {VIEW_NAME} {where}
        GROUP BY 1
        ORDER BY 1 ASC
        """,
        params,
    )


def query_scatter_hidrologi(
    con: duckdb.DuckDBPyConnection,
    where: str,
    params: list,
    limit: int = 3000,
) -> pl.DataFrame:
    """Mengambil sampel deterministik terbatas untuk scatter plot curah hujan vs debit."""
    return _jalankan(
        con,
        f"""
        SELECT
            district_id,
            date,
            rain_1d,
            rain_7d,
            disc_now,
            disc_change_3d,
            coastal,
            flood_label
        FROM {VIEW_NAME} {where}
        ORDER BY hash(district_id, date)
        LIMIT {int(limit)}
        """,
        params,
    )


def query_ringkasan_wilayah(
    con: duckdb.DuckDBPyConnection,
    where: str,
    params: list,
    limit: int | None = None,
) -> pl.DataFrame:
    """Agregasi indikator potensi banjir per kecamatan (district_id) dan status pesisir."""
    limit_sql = f"LIMIT {int(limit)}" if limit is not None else ""
    return _jalankan(
        con,
        f"""
        SELECT
            district_id,
            coastal,
            COUNT(*) AS total_catatan,
            SUM(CASE WHEN flood_label = 1 THEN 1 ELSE 0 END) AS catatan_positif,
            ROUND(AVG(CASE WHEN flood_label = 1 THEN 100.0 ELSE 0.0 END), 2) AS proporsi_positif_pct,
            ROUND(AVG(rain_1d), 2) AS rata_rain_1d,
            ROUND(AVG(disc_now), 2) AS rata_disc_now
        FROM {VIEW_NAME} {where}
        GROUP BY district_id, coastal
        ORDER BY proporsi_positif_pct DESC, catatan_positif DESC, district_id ASC
        {limit_sql}
        """,
        params,
    )


def query_sampel(
    con: duckdb.DuckDBPyConnection,
    where: str,
    params: list,
    limit: int = 1000,
) -> pl.DataFrame:
    """Mengambil cuplikan baris detail sesuai filter aktif untuk tabel data."""
    return _jalankan(
        con,
        f"""
        SELECT
            date,
            district_id,
            year,
            month,
            coastal,
            rain_1d,
            rain_3d,
            rain_7d,
            rain_30d,
            disc_now,
            disc_7d_mean,
            disc_change_3d,
            flood_label
        FROM {VIEW_NAME} {where}
        ORDER BY date DESC, district_id ASC
        LIMIT {int(limit)}
        """,
        params,
    )


def hitung_moving_average_polars(
    df: pl.DataFrame,
    col_name: str = "rata_rain_1d",
    window_size: int = 7,
) -> pl.DataFrame:
    """Menghitung moving average pada DataFrame deret waktu yang sudah terurut."""
    return df.with_columns(
        pl.col(col_name)
        .rolling_mean(window_size=window_size)
        .round(2)
        .alias(f"ma_{window_size}")
    )


def ukur(fungsi, *args, **kwargs):
    """Menjalankan fungsi dan mengembalikan (hasil, durasi_detik)."""
    t0 = time.perf_counter()
    hasil = fungsi(*args, **kwargs)
    return hasil, time.perf_counter() - t0
