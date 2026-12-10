# Panduan Dataset — Pantura Flood (Tugas 2 Data Product)

Folder ini menyimpan skrip penyiapan data (`download_data.py`) serta menjadi lokasi penyimpanan lokal file Parquet mentah (`data/raw/`) dan Parquet terurut hasil pembersihan (`data/processed/`).

> **PENTING:** Jangan pernah melakukan `git commit` atau `git push` file dataset (`.parquet`, `.csv`, `.zip`) ke repository GitHub! Seluruh file data di `data/raw/` dan `data/processed/` sudah diabaikan melalui `.gitignore`.

---

## Informasi Dataset Kelompok

- **Nama Dataset:** SIAGA Pantura Hazard Data — subset `flood` (`flood_dataset.parquet`)
- **Sumber Data:** [Hugging Face — ethanchrstian/siaga-pantura-hazard-data](https://huggingface.co/datasets/ethanchrstian/siaga-pantura-hazard-data)
- **Ukuran File Mentah:** ~17.1 MB (Parquet)
- **Jumlah Baris:** 1.152.432 baris (324 kecamatan pada 18 kabupaten/kota di wilayah Pantai Utara Jawa, harian 2015–2024)
- **Format File:** Parquet (dikompresi ZSTD dan diurutkan berdasarkan `date`, `district_id`)

---

## Instruksi Pengunduhan & Penyiapan Data

Jalankan skrip berikut dari root repositori untuk mengunduh dataset mentah ke `data/raw/flood_dataset.parquet`, membersihkan data dengan Polars LazyFrame, dan menghasilkan Parquet terurut di `data/processed/flood_sorted.parquet`:

```bash
python data/download_data.py
```

Untuk mengunduh dan memproses ulang dari awal:

```bash
python data/download_data.py --force
```

---

## Skema Struktur Kolom Data

| Nama Kolom | Tipe Data (Parquet Terurut) | Deskripsi Makna Bisnis |
|------------|:---------------------------:|------------------------|
| `district_id` | `Utf8` | Kode identitas kecamatan (324 kecamatan di Pantura Jawa) |
| `date` | `Date` | Tanggal pengamatan harian (2015–2024) |
| `year` | `Int32` | Tahun pengamatan |
| `month` | `Int32` | Bulan pengamatan (1–12) |
| `rain_1d` | `Float64` | Akumulasi curah hujan 1 hari |
| `rain_3d` | `Float64` | Akumulasi curah hujan 3 hari |
| `rain_7d` | `Float64` | Akumulasi curah hujan 7 hari |
| `rain_30d` | `Float64` | Akumulasi curah hujan 30 hari |
| `disc_now` | `Float64` | Debit sungai pada hari pengamatan |
| `disc_7d_mean` | `Float64` | Rata-rata debit sungai 7 hari |
| `disc_change_3d` | `Float64` | Perubahan debit sungai dalam 3 hari |
| `coastal` | `Int8` | Penanda wilayah pesisir (`1` = pesisir, `0` = non-pesisir) |
| `flood_label` | `Int8` | Label indikator potensi banjir berbasis ambang debit (`1` = positif, `0` = negatif) |
