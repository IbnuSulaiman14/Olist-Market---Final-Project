"""Periksa isi database (sesudah preprocessing) dengan query SQL dan tulis hasilnya ke docs/temuan-data.md.

Cara pakai (dari folder proyek):
    poetry run python scripts/check_data.py

Yang diperiksa mengikuti panduan Case A: jumlah baris, nilai kosong, nilai unik,
minimum dan maksimum, teks terpanjang, lalu hal yang tidak biasa.
"""

import sqlite3
from pathlib import Path

PROYEK = Path(__file__).resolve().parent.parent
DATABASE = PROYEK / "data" / "olist.db"
LAPORAN = PROYEK / "docs" / "temuan-data.md"

KOLOM_KATEGORI = [
    ("orders", "order_status"),
    ("payments", "payment_type"),
    ("reviews", "review_score"),
]

KOLOM_RENTANG = [
    ("orders", "order_purchase_timestamp"),
    ("order_items", "price"),
    ("order_items", "freight_value"),
    ("payments", "payment_value"),
    ("payments", "payment_installments"),
    ("products", "product_weight_g"),
    ("products", "product_photos_qty"),
]

KOLOM_TEKS = [
    ("reviews", "review_comment_title"),
    ("reviews", "review_comment_message"),
    ("products", "product_category_name"),
    ("customers", "customer_city"),
    ("sellers", "seller_city"),
]

# (area edge case, temuan, query yang menghasilkan satu angka, akibat kalau tidak ditangani)
TEMUAN = [
    ("Input", "Produk termahal, dalam real (BRL)",
     "SELECT MAX(price) FROM order_items",
     "Rentang harga yang masuk akal: di atas angka ini pasti kosong, dan harga negatif harus ditolak."),
    ("Hasil", "Produk di kategori terbesar (cama_mesa_banho)",
     "SELECT COUNT(*) FROM products WHERE product_category_name = 'cama_mesa_banho'",
     "Satu pencarian bisa mengembalikan ribuan baris. Perlu batas jumlah hasil."),
    ("Hasil", "Order tanpa barang sama sekali",
     "SELECT COUNT(*) FROM orders WHERE order_id NOT IN (SELECT order_id FROM order_items)",
     "Order ada, tetapi daftar barangnya kosong. Jangan dilaporkan sebagai 'order tidak ditemukan'."),
    ("Hasil", "Order tanpa ulasan",
     "SELECT COUNT(*) FROM orders WHERE order_id NOT IN (SELECT order_id FROM reviews)",
     "Rata-rata ulasan menjadi kosong, bukan 0."),
    ("Hasil", "Penjual yang barangnya terjual paling banyak 10",
     "SELECT COUNT(*) FROM (SELECT seller_id FROM order_items GROUP BY seller_id HAVING COUNT(*) <= 10)",
     "Satu ulasan bagus bisa menaruh penjual kecil di peringkat atas. Perlu batas minimum penjualan."),
    ("Hasil", "Order di luar Januari 2017 sampai Agustus 2018",
     "SELECT COUNT(*) FROM orders WHERE order_purchase_timestamp NOT BETWEEN '2017-01' AND '2018-09'",
     "Di luar rentang itu data hampir kosong. Hasil yang sedikit bukan berarti penjualan sepi."),
    ("Data", "Produk tanpa kategori",
     "SELECT COUNT(*) FROM products WHERE product_category_name IS NULL",
     "Tidak muncul saat mencari per kategori, dan hilang kalau digabung dengan JOIN biasa. Pakai LEFT JOIN."),
    ("Data", "Produk dengan lebih dari satu harga",
     "SELECT COUNT(*) FROM (SELECT product_id FROM order_items GROUP BY product_id HAVING COUNT(DISTINCT price) > 1)",
     "Harga menempel pada transaksi, bukan pada produk. Tampilkan rentangnya, jangan satu angka."),
    ("Data", "Order delivered tanpa tanggal terima",
     "SELECT COUNT(*) FROM orders WHERE order_status = 'delivered' AND order_delivered_customer_date IS NULL",
     "Status dan tanggal bertentangan. Lama pengiriman tidak bisa dihitung."),
    ("Data", "Order canceled yang punya tanggal terima",
     "SELECT COUNT(*) FROM orders WHERE order_status = 'canceled' AND order_delivered_customer_date IS NOT NULL",
     "Status dan tanggal bertentangan. Tampilkan keduanya apa adanya."),
    ("Data", "Order yang dikirim sebelum dibeli, atau diterima sebelum dikirim",
     "SELECT COUNT(*) FROM orders WHERE order_delivered_carrier_date < order_purchase_timestamp "
     "OR order_delivered_customer_date < order_delivered_carrier_date",
     "Salah satu tanggalnya salah catat. Lama pengiriman menjadi minus."),
    ("Data", "Order dengan lebih dari satu ulasan",
     "SELECT COUNT(*) FROM (SELECT order_id FROM reviews GROUP BY order_id HAVING COUNT(*) > 1)",
     "Barang terhitung dobel kalau order_items langsung digabung dengan reviews."),
    ("Data", "review_id yang dipakai di beberapa order",
     "SELECT COUNT(*) FROM (SELECT review_id FROM reviews GROUP BY review_id HAVING COUNT(*) > 1)",
     "review_id tidak bisa dipakai sendirian sebagai kunci."),
    ("Data", "Ulasan tanpa isi komentar",
     "SELECT COUNT(*) FROM reviews WHERE review_comment_message IS NULL",
     "Lebih dari separuh ulasan hanya berisi skor. Contoh komentar harus melewati yang kosong."),
    ("Data", "Pembayaran bernilai 0",
     "SELECT COUNT(*) FROM payments WHERE payment_value = 0",
     "Bukan berarti gratis: isinya voucher pada order yang juga dibayar dengan cara lain, atau tipe not_defined."),
    ("Data", "Produk dengan berat 0 gram",
     "SELECT COUNT(*) FROM products WHERE product_weight_g = 0",
     "Angka 0 di sini berarti data salah, bukan barang tanpa berat."),
    ("Data", "Pelanggan yang punya lebih dari satu customer_id",
     "SELECT COUNT(*) FROM (SELECT customer_unique_id FROM customers GROUP BY customer_unique_id HAVING COUNT(*) > 1)",
     "customer_id berganti di setiap order. Untuk menghitung orang, pakai customer_unique_id."),
    ("Keamanan", "Komentar ulasan yang memuat @ atau tautan",
     "SELECT COUNT(*) FROM reviews WHERE review_comment_message LIKE '%@%' OR review_comment_message LIKE '%http%' "
     "OR review_comment_message LIKE '%www.%'",
     "Teks ulasan ditulis orang luar: bisa berisi data pribadi atau instruksi untuk agent."),
]


def angka(nilai) -> str:
    """Tulis angka dengan pemisah Indonesia: 1234.5 menjadi 1.234,50."""
    if not isinstance(nilai, (int, float)):
        return str(nilai)
    teks = f"{nilai:,.2f}" if isinstance(nilai, float) else f"{nilai:,}"
    return teks.replace(",", "_").replace(".", ",").replace("_", ".")


def tabel_markdown(judul_kolom: list[str], baris: list[tuple]) -> str:
    garis = ["| " + " | ".join(judul_kolom) + " |", "|" + "---|" * len(judul_kolom)]
    garis += ["| " + " | ".join(angka(sel) for sel in isi) + " |" for isi in baris]
    return "\n".join(garis)


def periksa(conn: sqlite3.Connection) -> str:
    def satu(query: str):
        return conn.execute(query).fetchone()[0]

    nama_tabel = [n for (n,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    jumlah = {tabel: satu(f"SELECT COUNT(*) FROM {tabel}") for tabel in nama_tabel}

    kosong = []
    for tabel in nama_tabel:
        for kolom in [info[1] for info in conn.execute(f"PRAGMA table_info({tabel})")]:
            n = satu(f"SELECT COUNT(*) FROM {tabel} WHERE {kolom} IS NULL")
            if n:
                kosong.append((tabel, f"`{kolom}`", n, f"{n / jumlah[tabel] * 100:.2f}%".replace(".", ",")))

    unik = []
    for tabel, kolom in KOLOM_KATEGORI:
        isi = conn.execute(f"SELECT {kolom}, COUNT(*) FROM {tabel} GROUP BY {kolom} ORDER BY COUNT(*) DESC")
        unik.append((f"`{tabel}.{kolom}`", ", ".join(f"{nilai} ({angka(n)})" for nilai, n in isi)))

    rentang = [(f"`{t}.{k}`", *conn.execute(f"SELECT MIN({k}), MAX({k}) FROM {t}").fetchone()) for t, k in KOLOM_RENTANG]
    teks = [(f"`{t}.{k}`", satu(f"SELECT MAX(LENGTH({k})) FROM {t}")) for t, k in KOLOM_TEKS]
    temuan = [(no, area, judul, satu(query), akibat) for no, (area, judul, query, akibat) in enumerate(TEMUAN, 1)]

    return "\n\n".join([
        "# Temuan data Olist",
        "Dibuat oleh `scripts/check_data.py`. Setiap angka adalah hasil query SQL ke `data/olist.db`; "
        "query temuan ada di daftar `TEMUAN` di skrip itu. Jangan diubah manual, jalankan ulang skripnya.",
        "## 1. Jumlah baris",
        tabel_markdown(["Tabel", "Baris"], list(jumlah.items())),
        "## 2. Nilai kosong",
        "Kolom yang tidak tercantum terisi penuh.",
        tabel_markdown(["Tabel", "Kolom", "Kosong", "Persen"], kosong),
        "## 3. Nilai unik pada kolom kategori",
        tabel_markdown(["Kolom", "Nilai (jumlah)"], unik),
        f"Kategori produk: {satu('SELECT COUNT(DISTINCT product_category_name) FROM products')} nilai, "
        "ditulis dalam bahasa Portugis.",
        "## 4. Minimum dan maksimum",
        tabel_markdown(["Kolom", "Minimum", "Maksimum"], rentang),
        "## 5. Teks terpanjang",
        tabel_markdown(["Kolom", "Karakter"], teks),
        "## 6. Yang tidak biasa (bahan edge case)",
        tabel_markdown(["#", "Area", "Temuan", "Hasil", "Akibat kalau tidak ditangani"], temuan),
        "**Tidak terlihat dari angka:** Olist tidak punya nama produk. Yang ada hanya `product_id`, kategori, "
        "ukuran, dan berat, jadi produk tidak bisa dicari berdasarkan nama.",
    ]) + "\n"


if __name__ == "__main__":
    if not DATABASE.exists():
        raise SystemExit("Database belum ada. Jalankan dulu scripts/build_database.py")
    conn = sqlite3.connect(DATABASE)
    LAPORAN.parent.mkdir(exist_ok=True)
    LAPORAN.write_text(periksa(conn), encoding="utf-8")
    conn.close()
    print(f"Selesai: {LAPORAN}")
