"""Pastikan database utuh, formatnya benar, dan sudah melewati preprocessing.

Jalankan dari folder proyek: poetry run pytest
"""

import sqlite3
from pathlib import Path

import pytest

DATABASE = Path(__file__).resolve().parent.parent / "data" / "olist.db"

# Jumlah baris di file CSV asli. Terjemahan kategori: 71 baris asli + 2 yang ditambahkan.
JUMLAH_BARIS = {
    "customers": 99441,
    "sellers": 3095,
    "category_translation": 73,
    "products": 32951,
    "orders": 99441,
    "order_items": 112650,
    "payments": 103886,
    "reviews": 99224,
}


@pytest.fixture(scope="module")
def conn():
    if not DATABASE.exists():
        pytest.fail("Database belum ada. Jalankan dulu scripts/build_database.py")
    koneksi = sqlite3.connect(DATABASE)
    yield koneksi
    koneksi.close()


def satu(conn, query):
    return conn.execute(query).fetchone()[0]


@pytest.mark.parametrize("tabel, jumlah", JUMLAH_BARIS.items())
def test_tidak_ada_baris_yang_hilang(conn, tabel, jumlah):
    assert satu(conn, f"SELECT COUNT(*) FROM {tabel}") == jumlah


def test_semua_id_terhubung_ke_tabel_induknya(conn):
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize("tabel, kolom", [
    ("customers", "customer_zip_code_prefix"),
    ("sellers", "seller_zip_code_prefix"),
])
def test_angka_nol_di_depan_kode_pos_tidak_hilang(conn, tabel, kolom):
    assert satu(conn, f"SELECT COUNT(*) FROM {tabel} WHERE LENGTH({kolom}) != 5") == 0
    assert satu(conn, f"SELECT COUNT(*) FROM {tabel} WHERE {kolom} LIKE '0%'") > 0


def test_nilai_kosong_disimpan_sebagai_null(conn):
    assert satu(conn, "SELECT COUNT(*) FROM products WHERE product_category_name IS NULL") == 610
    assert satu(conn, "SELECT COUNT(*) FROM products WHERE product_category_name = ''") == 0


@pytest.mark.parametrize("tabel, kolom, tipe", [
    ("order_items", "price", "real"),
    ("payments", "payment_value", "real"),
    ("products", "product_weight_g", "integer"),
    ("reviews", "review_score", "integer"),
])
def test_kolom_angka_bertipe_angka(conn, tabel, kolom, tipe):
    isi = conn.execute(f"SELECT DISTINCT typeof({kolom}) FROM {tabel} WHERE {kolom} IS NOT NULL").fetchall()
    assert isi == [(tipe,)]


@pytest.mark.parametrize("kolom", ["review_comment_title", "review_comment_message"])
def test_teks_ulasan_sudah_rapi(conn, kolom):
    berantakan = f"{kolom} = '' OR {kolom} != TRIM({kolom}) OR {kolom} LIKE '%  %' OR INSTR({kolom}, CHAR(10)) > 0"
    assert satu(conn, f"SELECT COUNT(*) FROM reviews WHERE {berantakan}") == 0


def test_kota_penjual_sudah_seragam(conn):
    # Tujuh penjual yang tersisa berada di kota kecil yang memang tidak punya pelanggan.
    asing = conn.execute("SELECT seller_city FROM sellers WHERE seller_city NOT IN (SELECT customer_city FROM customers)")
    assert sorted(kota for (kota,) in asing) == [
        "abadia de goias", "brejao", "cordilheira alta", "guaimbe", "marapoama",
        "santa terezinha de goias", "serra redonda",
    ]


def test_semua_kategori_punya_terjemahan(conn):
    assert satu(conn, "SELECT COUNT(*) FROM products WHERE product_category_name IS NOT NULL "
                      "AND product_category_name NOT IN (SELECT product_category_name FROM category_translation)") == 0


def test_ukuran_file_muat_di_github():
    assert DATABASE.stat().st_size < 100_000_000
