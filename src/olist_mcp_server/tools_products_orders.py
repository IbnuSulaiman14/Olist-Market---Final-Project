"""Tool produk dan order (Ibnu): search_products, get_product_detail, get_order_detail.

Agent memilih tool dari nama dan docstring-nya, dan mengisi parameter dari description-nya.
Bentuk jawabannya ditulis di schemas.py.

Input yang salah ditolak dengan ToolError. Input yang benar tetapi datanya aneh tetap dijawab, dengan
penjelasan di notes. Daftar kasusnya ada di scripts/edge_cases.py.
"""

import re
from hashlib import sha256
from statistics import median
from typing import Annotated

from mcp.server.fastmcp.exceptions import ToolError
from pydantic import Field

from olist_mcp_server.app import BACA_SAJA, mcp
from olist_mcp_server.database import query
from olist_mcp_server.schemas import OrderDetail, ProductDetail, ProductSearch
from olist_mcp_server.validation import id_tidak_ditemukan, rapikan_id


def cari_kategori(kategori: str) -> str:
    """Cocokkan nama kategori (Inggris atau Portugis) dan kembalikan nama aslinya di database."""
    rapi = kategori.strip().lower().replace(" ", "_")
    cocok = query(
        "SELECT product_category_name AS nama FROM category_translation "
        "WHERE ? IN (product_category_name, product_category_name_english)",
        (rapi,),
    )
    if cocok:
        return cocok[0]["nama"]

    # Agent tidak hafal nama kategori. Daftarnya disertakan supaya ia bisa memperbaiki panggilannya.
    pilihan = query("SELECT product_category_name_english AS nama FROM category_translation ORDER BY nama")
    raise ToolError(f"Kategori '{kategori}' tidak ada. Pilihan: " + ", ".join(p["nama"] for p in pilihan))


def jumlahkan(baris: list[dict], kolom: str) -> float | None:
    """Total satu kolom. None kalau tidak ada barisnya, karena tidak ada data bukan berarti nol."""
    return round(sum(b[kolom] for b in baris), 2) if baris else None


def catatan_pencarian_kosong(kategori: str | None) -> str:
    """Produknya ada, hanya harganya di luar rentang. Sebutkan rentang yang tersedia."""
    harga = query(
        "SELECT MIN(i.price) AS terendah, MAX(i.price) AS tertinggi "
        "FROM order_items i JOIN products p ON p.product_id = i.product_id "
        "WHERE :kategori IS NULL OR p.product_category_name = :kategori",
        {"kategori": kategori},
    )[0]
    return (
        f"Tidak ada produk di rentang harga ini. Harga {'di kategori ini' if kategori else 'semua produk'}: "
        f"{harga['terendah']} sampai {harga['tertinggi']} BRL."
    )


def sidik(kategori: str | None, min_price: float | None, max_price: float | None) -> str:
    """Delapan huruf yang mewakili satu kombinasi saringan. Saringan berbeda, sidiknya berbeda."""
    return sha256(repr((kategori, min_price, max_price)).encode()).hexdigest()[:8]


def tulis_cursor(produk: dict, sidik_saringan: str) -> str:
    """Tandai produk terakhir di halaman ini: jumlah unit, ID, dan sidik saringannya."""
    return f"{produk['units_ordered']}.{produk['product_id']}.{sidik_saringan}"


def baca_cursor(cursor: str, sidik_saringan: str) -> tuple[int, str]:
    """Kembalikan jumlah unit dan ID produk terakhir di halaman sebelumnya."""
    isi = re.fullmatch(r"([0-9]{1,6})\.([0-9a-f]{32})\.([0-9a-f]{8})", cursor.strip())
    if not isi:
        raise ToolError("cursor tidak dikenali. Salin next_cursor apa adanya, atau kosongkan untuk mulai dari awal.")
    if isi[3] != sidik_saringan:
        raise ToolError(
            "cursor ini berasal dari pencarian dengan category, min_price, atau max_price yang berbeda. "
            "Pakai saringan yang sama, atau kosongkan cursor untuk mulai dari awal."
        )
    return int(isi[1]), isi[2]


def catatan_order(order: dict, barang: list[dict], pembayaran: list[dict]) -> list[str]:
    """Jelaskan data yang hilang atau bertentangan. Datanya sendiri tidak diubah."""
    beli, kirim, terima = order["purchased_at"], order["shipped_at"], order["delivered_at"]
    catatan = []
    if not barang:
        catatan.append("Data barang order ini tidak tercatat. Bukan berarti ordernya kosong.")
    if not pembayaran:
        catatan.append("Data pembayaran order ini tidak tercatat. Bukan berarti belum dibayar.")
    if order["status"] == "delivered" and not terima:
        catatan.append("Status delivered, tetapi tanggal terima tidak tercatat, jadi keterlambatannya tidak diketahui.")
    if order["status"] == "canceled" and terima:
        catatan.append("Status canceled, tetapi ada tanggal terima. Keduanya bertentangan di data asli.")
    if kirim and kirim < beli:
        catatan.append("shipped_at lebih awal daripada purchased_at, jadi salah satunya salah catat.")
    if kirim and terima and terima < kirim:
        catatan.append("delivered_at lebih awal daripada shipped_at, jadi salah satunya salah catat.")
    return catatan


@mcp.tool(annotations=BACA_SAJA)
def search_products(
    category: Annotated[str | None, Field(
        max_length=100,  # nama terpanjang 46 huruf
        description="Kategori produk dalam bahasa Inggris atau Portugis, misalnya 'health_beauty' atau 'beleza_saude'. "
                    "Kosongkan untuk semua kategori.")] = None,
    min_price: Annotated[float | None, Field(ge=0, description="Harga terendah dalam real Brasil (BRL).")] = None,
    max_price: Annotated[float | None, Field(ge=0, description="Harga tertinggi dalam real Brasil (BRL).")] = None,
    limit: Annotated[int, Field(ge=1, le=50, description="Jumlah produk yang ditampilkan.")] = 10,
    cursor: Annotated[str | None, Field(
        max_length=100,
        description="Untuk halaman berikutnya: salin next_cursor dari hasil sebelumnya, dengan category, min_price, "
                    "dan max_price yang sama. Kosongkan untuk halaman pertama.")] = None,
) -> ProductSearch:
    """Cari produk berdasarkan kategori dan rentang harga, diurutkan dari yang paling laris.

    Pakai tool ini untuk pertanyaan seperti "produk kecantikan di bawah 100 real" atau "produk terlaris".
    Produk tidak punya nama, jadi tidak bisa dicari dengan nama atau merek. Satu produk bisa terjual dengan
    beberapa harga; produk ikut tampil kalau pernah terjual di rentang yang diminta.
    total_found adalah jumlah semua produk yang cocok, bukan hanya yang ditampilkan. units_ordered adalah jumlah
    unit yang dipesan, bukan jumlah order, dan termasuk order yang dibatalkan. notes berisi penjelasan kalau
    tidak ada yang cocok. next_cursor membuka halaman berikutnya, dan null di halaman terakhir.
    """
    if min_price is not None and max_price is not None and min_price > max_price:
        raise ToolError(f"min_price ({min_price}) lebih besar dari max_price ({max_price}). Tukar kedua nilainya.")
    # Teks kosong berarti kategorinya tidak diisi, sama dengan None.
    kategori = cari_kategori(category) if category and category.strip() else None

    # Cursor menunjuk produk terakhir di halaman sebelumnya. Halaman ini mulai dari produk sesudahnya.
    sidik_saringan = sidik(kategori, min_price, max_price)
    unit_terakhir, id_terakhir = baca_cursor(cursor, sidik_saringan) if cursor and cursor.strip() else (None, None)
    produk = query(
        """
        WITH cocok AS (
            SELECT p.product_id,
                   p.product_category_name         AS category,
                   t.product_category_name_english AS category_english,
                   COUNT(*)                        AS units_ordered,
                   MIN(i.price)                    AS price_min,
                   MAX(i.price)                    AS price_max,
                   COUNT(*) OVER ()                AS total_found
            FROM products p
            JOIN order_items i ON i.product_id = p.product_id
            LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
            WHERE :category IS NULL OR p.product_category_name = :category
            GROUP BY p.product_id
            HAVING SUM((:min_price IS NULL OR i.price >= :min_price) AND (:max_price IS NULL OR i.price <= :max_price)) > 0
        )
        SELECT * FROM cocok
        WHERE :units IS NULL OR units_ordered < :units OR (units_ordered = :units AND product_id > :last_id)
        ORDER BY units_ordered DESC, product_id
        LIMIT :limit
        """,
        {
            "category": kategori,
            "min_price": min_price,
            "max_price": max_price,
            "units": unit_terakhir,
            "last_id": id_terakhir,
            "limit": limit + 1,  # satu lebih banyak, untuk tahu apakah masih ada halaman berikutnya
        },
    )
    if unit_terakhir is not None and not produk:
        raise ToolError("Tidak ada produk lagi setelah cursor ini.")
    total = produk[0]["total_found"] if produk else 0
    for p in produk:
        del p["total_found"]  # sama di setiap baris, cukup ditulis sekali
    halaman = produk[:limit]
    return ProductSearch(
        total_found=total,
        notes=[] if produk else [catatan_pencarian_kosong(kategori)],
        products=halaman,
        next_cursor=tulis_cursor(halaman[-1], sidik_saringan) if len(produk) > limit else None,
    )


@mcp.tool(annotations=BACA_SAJA)
def get_product_detail(
    product_id: Annotated[str, Field(description="ID produk, 32 karakter, dari hasil search_products atau get_order_detail.")],
) -> ProductDetail:
    """Tampilkan detail satu produk: kategori, harga, jumlah unit yang dipesan, jumlah penjual, ukuran, dan berat.

    Harga ditampilkan sebagai terendah, median, dan tertinggi, karena satu produk bisa terjual dengan beberapa harga.
    Harga dalam real Brasil (BRL). notes berisi peringatan kalau ada data yang salah catat.
    """
    product_id = rapikan_id(product_id)
    produk = query(
        """
        SELECT p.product_id,
               p.product_category_name         AS category,
               t.product_category_name_english AS category_english,
               p.product_photos_qty            AS photos,
               p.product_weight_g              AS weight_g,
               p.product_length_cm             AS length_cm,
               p.product_height_cm             AS height_cm,
               p.product_width_cm              AS width_cm
        FROM products p
        LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
        WHERE p.product_id = ?
        """,
        (product_id,),
    )
    if not produk:
        raise id_tidak_ditemukan("product_id", product_id)

    detail, catatan = produk[0], []
    if detail["weight_g"] == 0:
        detail["weight_g"] = None
        catatan.append("Beratnya tercatat 0 gram. Itu salah catat, jadi berat sebenarnya tidak diketahui.")

    penjualan = query("SELECT price, seller_id FROM order_items WHERE product_id = ?", (product_id,))
    harga = [p["price"] for p in penjualan]
    return ProductDetail(
        **detail,
        price_min=min(harga),
        price_median=round(median(harga), 2),
        price_max=max(harga),
        units_ordered=len(penjualan),
        sellers=len({p["seller_id"] for p in penjualan}),
        notes=catatan,
    )


@mcp.tool(annotations=BACA_SAJA)
def get_order_detail(
    order_id: Annotated[str, Field(description="ID order, 32 karakter.")],
) -> OrderDetail:
    """Tampilkan detail satu order: status, tanggal, kota pelanggan, barang, dan pembayaran.

    Pakai tool ini untuk pertanyaan seperti "apakah order ini terlambat" atau "apa isi order ini".
    delivered_late bernilai null kalau tanggal terimanya tidak ada. Nilai uang dalam real Brasil (BRL).
    notes berisi peringatan kalau datanya hilang atau bertentangan; sampaikan ke pengguna.
    """
    order_id = rapikan_id(order_id)
    order = query(
        """
        SELECT o.order_id,
               o.order_status                  AS status,
               c.customer_city,
               c.customer_state,
               o.order_purchase_timestamp      AS purchased_at,
               o.order_approved_at             AS approved_at,
               o.order_delivered_carrier_date  AS shipped_at,
               o.order_delivered_customer_date AS delivered_at,
               DATE(o.order_estimated_delivery_date) AS estimated_delivery,
               DATE(o.order_delivered_customer_date) > DATE(o.order_estimated_delivery_date) AS delivered_late
        FROM orders o
        JOIN customers c ON c.customer_id = o.customer_id
        WHERE o.order_id = ?
        """,
        (order_id,),
    )
    if not order:
        raise id_tidak_ditemukan("order_id", order_id)

    # Barang dan pembayaran diambil terpisah. Kalau digabung dalam satu query, order dengan
    # 2 barang dan 2 pembayaran menjadi 4 baris, dan totalnya terhitung dobel.
    barang = query(
        """
        SELECT i.product_id,
               t.product_category_name_english AS category_english,
               i.seller_id,
               i.price,
               i.freight_value AS freight
        FROM order_items i
        JOIN products p ON p.product_id = i.product_id
        LEFT JOIN category_translation t ON t.product_category_name = p.product_category_name
        WHERE i.order_id = ?
        ORDER BY i.order_item_id
        """,
        (order_id,),
    )
    pembayaran = query(
        """
        SELECT payment_type AS type, payment_installments AS installments, payment_value AS value
        FROM payments
        WHERE order_id = ?
        ORDER BY payment_sequential
        """,
        (order_id,),
    )
    return OrderDetail(
        **order[0],  # delivered_late dari SQLite berupa 1/0, diubah menjadi true/false oleh OrderDetail
        notes=catatan_order(order[0], barang, pembayaran),
        items=barang,
        items_total=jumlahkan(barang, "price"),
        freight_total=jumlahkan(barang, "freight"),
        payments=pembayaran,
        paid_total=jumlahkan(pembayaran, "value"),
    )
