"""Skrip pengunduhan dan penyiapan dataset SIAGA Pantura (subset flood).

Mengunduh file Parquet mentah dari Hugging Face, memvalidasi skema dan kebersihan data
menggunakan Polars LazyFrame, lalu mengekspor Parquet terurut (date, district_id)
menggunakan DuckDB dengan kompresi ZSTD agar kueri analitik berjalan efisien.
"""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import urllib.request

import duckdb
import polars as pl

DATASET_URL = (
    "https://huggingface.co/datasets/ethanchrstian/siaga-pantura-hazard-data"
    "/resolve/main/flood_dataset.parquet"
)

DATA_DIR = Path(__file__).resolve().parent
RAW_PARQUET = DATA_DIR / "raw" / "flood_dataset.parquet"
PROCESSED_PARQUET = DATA_DIR / "processed" / "flood_sorted.parquet"

EXPECTED_COLUMNS = [
    "district_id",
    "date",
    "year",
    "month",
    "rain_1d",
    "rain_3d",
    "rain_7d",
    "rain_30d",
    "disc_now",
    "disc_7d_mean",
    "disc_change_3d",
    "coastal",
    "flood_label",
]


def download_raw_parquet(
    url: str = DATASET_URL,
    dest: Path = RAW_PARQUET,
    force: bool = False,
) -> Path:
    """Mengunduh file Parquet mentah ke data/raw/ secara aman."""
    dest = Path(dest)
    if dest.exists() and dest.stat().st_size > 0 and not force:
        return dest

    dest.parent.mkdir(parents=True, exist_ok=True)
    temp_path = dest.with_suffix(".parquet.part")

    req = urllib.request.Request(
        url,
        headers={"User-Agent": "PanturaFlood-DataPipeline/1.0"},
    )
    print(f"Mengunduh dataset dari {url} ...")
    with urllib.request.urlopen(req, timeout=120) as response, temp_path.open("wb") as out:
        shutil.copyfileobj(response, out, length=1024 * 1024)

    temp_path.replace(dest)
    size_mb = dest.stat().st_size / (1024 * 1024)
    print(f"Unduhan selesai: {dest} ({size_mb:.2f} MB)")
    return dest


def clean_and_sort_parquet(
    raw_path: Path = RAW_PARQUET,
    out_path: Path = PROCESSED_PARQUET,
    force: bool = False,
) -> Path:
    """Membersihkan data, menyeragamkan tipe kolom, dan menyimpan Parquet terurut."""
    raw_path = Path(raw_path)
    out_path = Path(out_path)
    if out_path.exists() and out_path.stat().st_size > 0 and not force:
        return out_path

    if not raw_path.exists():
        raise FileNotFoundError(f"File Parquet mentah tidak ditemukan: {raw_path}")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    temp_clean = out_path.with_name("flood_cleaned_tmp.parquet")

    lf = pl.scan_parquet(raw_path)
    available_cols = set(lf.collect_schema().names())
    missing_cols = [col for col in EXPECTED_COLUMNS if col not in available_cols]
    if missing_cols:
        raise ValueError(f"Kolom wajib tidak ditemukan pada dataset: {missing_cols}")

    cleaned_lf = (
        lf.select(EXPECTED_COLUMNS)
        .with_columns(
            pl.col("district_id").cast(pl.Utf8).str.strip_chars().alias("district_id"),
            pl.col("date").cast(pl.Date).alias("date"),
            pl.col("rain_1d").cast(pl.Float64),
            pl.col("rain_3d").cast(pl.Float64),
            pl.col("rain_7d").cast(pl.Float64),
            pl.col("rain_30d").cast(pl.Float64),
            pl.col("disc_now").cast(pl.Float64),
            pl.col("disc_7d_mean").cast(pl.Float64),
            pl.col("disc_change_3d").cast(pl.Float64),
            pl.col("coastal").cast(pl.Int8),
            pl.col("flood_label").cast(pl.Int8),
        )
        .filter(
            pl.col("district_id").is_not_null()
            & (pl.col("district_id") != "")
            & pl.col("date").is_not_null()
            & pl.col("flood_label").is_in([0, 1])
        )
        .with_columns(
            pl.coalesce(
                [pl.col("year").cast(pl.Int32), pl.col("date").dt.year().cast(pl.Int32)]
            ).alias("year"),
            pl.coalesce(
                [pl.col("month").cast(pl.Int32), pl.col("date").dt.month().cast(pl.Int32)]
            ).alias("month"),
        )
        .unique(subset=["district_id", "date"], keep="first")
    )

    cleaned_lf.sink_parquet(temp_clean)

    # Tulis ulang melalui DuckDB agar terurut (date, district_id) untuk row-group skipping
    temp_out = out_path.with_suffix(".parquet.part")
    con = duckdb.connect()
    try:
        con.execute("SET enable_progress_bar = false")
        con.execute(
            f"""
            COPY (
                SELECT
                    district_id,
                    date,
                    year,
                    month,
                    rain_1d,
                    rain_3d,
                    rain_7d,
                    rain_30d,
                    disc_now,
                    disc_7d_mean,
                    disc_change_3d,
                    coastal,
                    flood_label
                FROM read_parquet('{temp_clean.as_posix()}')
                ORDER BY date ASC, district_id ASC
            ) TO '{temp_out.as_posix()}' (
                FORMAT parquet,
                COMPRESSION zstd,
                ROW_GROUP_SIZE 122880
            )
            """
        )
        summary = con.execute(
            f"""
            SELECT
                COUNT(*) AS total_baris,
                COUNT(DISTINCT district_id) AS jumlah_kecamatan,
                MIN(date) AS tanggal_awal,
                MAX(date) AS tanggal_akhir,
                SUM(CASE WHEN flood_label = 1 THEN 1 ELSE 0 END) AS label_positif
            FROM read_parquet('{temp_out.as_posix()}')
            """
        ).fetchone()
    finally:
        con.close()
        if temp_clean.exists():
            temp_clean.unlink()

    temp_out.replace(out_path)
    size_mb = out_path.stat().st_size / (1024 * 1024)
    print(
        "Parquet terurut siap: "
        f"{out_path} ({size_mb:.2f} MB) | "
        f"baris={summary[0]:,}, kecamatan={summary[1]}, "
        f"rentang={summary[2]}..{summary[3]}, label_positif={summary[4]:,}"
    )
    return out_path


def siapkan_data(path: Path = PROCESSED_PARQUET, force: bool = False) -> Path:
    """Memastikan dataset Parquet terurut tersedia di folder data/."""
    target = Path(path)
    if target.exists() and target.stat().st_size > 0 and not force:
        return target
    raw = download_raw_parquet(force=force)
    return clean_and_sort_parquet(raw_path=raw, out_path=target, force=force)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Unduh dan bersihkan dataset SIAGA Pantura subset flood menjadi Parquet terurut."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Unduh ulang dan proses ulang meskipun file Parquet sudah ada.",
    )
    args = parser.parse_args()
    siapkan_data(force=args.force)


if __name__ == "__main__":
    main()
