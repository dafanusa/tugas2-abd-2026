"""Tes kueri DuckDB dengan data kecil yang hasilnya diketahui."""

from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import polars as pl

from src.queries import bangun_filter, buat_koneksi, query_kpi, query_tren_temporal


class QueryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = TemporaryDirectory()
        parquet_path = Path(self.temp_dir.name) / "sample.parquet"
        pl.DataFrame(
            {
                "date": [date(2023, 1, 1), date(2023, 1, 2), date(2024, 2, 1)],
                "year": [2023, 2023, 2024],
                "month": [1, 1, 2],
                "district_id": ["A", "B", "A"],
                "coastal": [1, 0, 1],
                "flood_label": [1, 0, 0],
                "rain_1d": [10.0, 20.0, 30.0],
                "disc_now": [5.0, 7.0, 9.0],
            }
        ).write_parquet(parquet_path)
        self.con = buat_koneksi(parquet_path)

    def tearDown(self) -> None:
        self.con.close()
        self.temp_dir.cleanup()

    def test_kpi_tanpa_filter(self) -> None:
        result = query_kpi(self.con, "", [])
        self.assertEqual(result["total_catatan"], 3)
        self.assertEqual(result["catatan_positif"], 1)
        self.assertAlmostEqual(result["proporsi_positif_pct"], 33.33)
        self.assertEqual(result["rata_rain_1d"], 20.0)

    def test_filter_gabungan_memilih_baris_yang_tepat(self) -> None:
        where, params = bangun_filter(
            years=[2023], months=[1], district_ids=["A"], coastal=1
        )
        result = query_kpi(self.con, where, params)
        self.assertEqual(result["total_catatan"], 1)
        self.assertEqual(result["catatan_positif"], 1)
        self.assertEqual(result["proporsi_positif_pct"], 100.0)
        self.assertEqual(result["rata_rain_1d"], 10.0)

    def test_filter_tanpa_hasil_mengembalikan_nol(self) -> None:
        where, params = bangun_filter(years=[2022])
        result = query_kpi(self.con, where, params)
        self.assertEqual(result["total_catatan"], 0)
        self.assertEqual(result["catatan_positif"], 0)
        self.assertEqual(result["proporsi_positif_pct"], 0.0)

    def test_id_kecamatan_dipakai_sebagai_parameter(self) -> None:
        where, params = bangun_filter(district_ids=["A' OR 1=1 --"])
        self.assertNotIn("OR 1=1", where)
        self.assertEqual(query_kpi(self.con, where, params)["total_catatan"], 0)

    def test_tren_bulanan_urut_dan_teragregasi(self) -> None:
        result = query_tren_temporal(self.con, "", [], granularitas="month")
        self.assertEqual(result["total_catatan"].to_list(), [2, 1])
        self.assertEqual(result["catatan_positif"].to_list(), [1, 0])
        self.assertEqual(result["rata_rain_1d"].to_list(), [15.0, 30.0])


if __name__ == "__main__":
    unittest.main()
