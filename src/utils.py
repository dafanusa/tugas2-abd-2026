"""Helper pemformatan dan pelabelan untuk dashboard Pantura Flood."""

from __future__ import annotations

from typing import Union

NAMA_BULAN_ID = {
    1: "Januari",
    2: "Februari",
    3: "Maret",
    4: "April",
    5: "Mei",
    6: "Juni",
    7: "Juli",
    8: "Agustus",
    9: "September",
    10: "Oktober",
    11: "November",
    12: "Desember",
}


def format_angka_ringkas(angka: Union[int, float, None]) -> str:
    """Memformat angka besar menjadi notasi ringkas (K, M, B)."""
    if angka is None:
        return "0"
    abs_angka = abs(angka)
    if abs_angka >= 1_000_000_000:
        return f"{angka / 1_000_000_000:.2f} B"
    if abs_angka >= 1_000_000:
        return f"{angka / 1_000_000:.2f} M"
    if abs_angka >= 1_000:
        return f"{angka / 1_000:.1f} K"
    if isinstance(angka, int):
        return f"{angka:,}"
    return f"{angka:.2f}"


def format_persen(nilai: Union[int, float, None], desimal: int = 2) -> str:
    """Memformat angka persentase."""
    if nilai is None:
        return "0.00%"
    return f"{float(nilai):.{desimal}f}%"


def label_bulan(bulan: int) -> str:
    """Mengubah nomor bulan (1-12) menjadi nama bulan Bahasa Indonesia."""
    return NAMA_BULAN_ID.get(int(bulan), str(bulan))


def label_pesisir(nilai: int) -> str:
    """Mengubah kode biner pesisir menjadi label deskriptif."""
    return "Pesisir (1)" if int(nilai) == 1 else "Non-Pesisir (0)"
