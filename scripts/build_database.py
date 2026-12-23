"""Ubah CSV Olist menjadi satu database SQLite: baca CSV, preprocessing, lalu simpan.

Cara pakai (dari folder proyek):
    poetry run python scripts/build_database.py "path/ke/file-olist.zip"
"""

import sqlite3
import sys
import zipfile
from pathlib import Path

import pandas as pd

from preprocessing import hitung_perubahan, preprocessing

PROYEK = Path(__file__).resolve().parent.parent
DATABASE = PROYEK / "data" / "olist.db"
SKEMA = PROYEK / "scripts" / "schema.sql"

# Nama tabel -> nama file CSV. Urutannya mengikuti relasi: tabel yang dirujuk masuk dulu.
FILE_CSV = {
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
    "products": "olist_products_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    # Hanya dipakai untuk membetulkan kota penjual, tidak disimpan (alasannya di README).
    "geolocation": "olist_geolocation_dataset.csv",
}

# Kode pos dibaca sebagai teks. Kalau jadi angka, '09790' berubah menjadi 9790.
KOLOM_TEKS = {
    "customer_zip_code_prefix": str,
    "seller_zip_code_prefix": str,
    "geolocation_zip_code_prefix": str,
}


def baca_csv(path_zip: Path) -> dict[str, pd.DataFrame]:
    """Baca semua CSV langsung dari dalam zip, tanpa mengekstraknya ke disk."""
    data = {}
    with zipfile.ZipFile(path_zip) as arsip:
        for tabel, nama_file in FILE_CSV.items():
            path = next(nama for nama in arsip.namelist() if nama.endswith(nama_file))
            with arsip.open(path) as file:
                # utf-8-sig membuang karakter BOM yang menempel di awal file terjemahan kategori.
                data[tabel] = pd.read_csv(file, dtype=KOLOM_TEKS, encoding="utf-8-sig")
    return data


def simpan(data: dict[str, pd.DataFrame]) -> None:
    # Dibangun di memori dulu: lebih cepat, dan database lama tetap aman kalau proses ini gagal.
    conn = sqlite3.connect(":memory:")
    conn.execute("PRAGMA foreign_keys = ON")  # tolak ID yang tidak ada di tabel induknya
    conn.executescript(SKEMA.read_text(encoding="utf-8"))

    for tabel, df in data.items():
        df.to_sql(tabel, conn, if_exists="append", index=False)
        jumlah = conn.execute(f"SELECT COUNT(*) FROM {tabel}").fetchone()[0]
        if jumlah != len(df):
            raise RuntimeError(f"{tabel}: seharusnya {len(df)} baris, database {jumlah} baris")
        print(f"  {tabel:<34}{jumlah:>8} baris")

    DATABASE.parent.mkdir(exist_ok=True)
    DATABASE.unlink(missing_ok=True)
    conn.execute("VACUUM INTO ?", (str(DATABASE),))  # tulis ke file, sekaligus dirapatkan
    conn.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit('Cara pakai: python scripts/build_database.py "path/ke/file-olist.zip"')

    mentah = baca_csv(Path(sys.argv[1]))
    bersih = preprocessing(mentah)
    print("Preprocessing")
    for langkah, jumlah in hitung_perubahan(mentah, bersih):
        print(f"  {langkah:<34}{jumlah:>8}")

    print("\nMasuk ke SQLite")
    simpan(bersih)
    print(f"\nSelesai: {DATABASE} ({DATABASE.stat().st_size / 1_000_000:.1f} MB)")
