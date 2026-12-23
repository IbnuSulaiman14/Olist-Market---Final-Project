"""Bentuk jawaban setiap tool (output schema).

Client menerima bentuk ini bersama daftar tool, jadi ia tahu isi jawabannya sebelum memanggil. Server
memeriksa setiap jawaban terhadap bentuk ini. `| None` berarti datanya bisa tidak ada, bukan nol.
"""

from pydantic import BaseModel, ConfigDict, Field


class Hasil(BaseModel):
    """Induk semua jawaban. Kolom yang tidak ditulis di sini membuat jawabannya ditolak, bukan hilang diam-diam."""
    model_config = ConfigDict(extra="forbid")


# --- Tool produk dan order (Ibnu) ---

class Product(Hasil):
    product_id: str
    category: str | None = Field(description="Nama asli, dalam bahasa Portugis.")
    category_english: str | None
    units_ordered: int = Field(description="Jumlah unit yang dipesan, bukan jumlah order.")
    price_min: float
    price_max: float


class ProductSearch(Hasil):
    total_found: int = Field(description="Jumlah semua produk yang cocok, bukan hanya yang ditampilkan.")
    notes: list[str]
    products: list[Product]
    next_cursor: str | None = Field(description="Isi untuk parameter cursor di halaman berikutnya. Null di halaman terakhir.")


class ProductDetail(Hasil):
    product_id: str
    category: str | None = Field(description="Nama asli, dalam bahasa Portugis.")
    category_english: str | None
    photos: int | None
    weight_g: int | None
    length_cm: int | None
    height_cm: int | None
    width_cm: int | None
    price_min: float
    price_median: float
    price_max: float
    units_ordered: int
    sellers: int
    notes: list[str]


class OrderItem(Hasil):
    product_id: str
    category_english: str | None
    seller_id: str
    price: float
    freight: float


class Payment(Hasil):
    type: str
    installments: int
    value: float


class OrderDetail(Hasil):
    order_id: str
    status: str
    customer_city: str
    customer_state: str
    purchased_at: str
    approved_at: str | None
    shipped_at: str | None
    delivered_at: str | None
    estimated_delivery: str
    delivered_late: bool | None = Field(description="Null kalau tanggal terimanya tidak ada.")
    notes: list[str]
    items: list[OrderItem]
    items_total: float | None
    freight_total: float | None
    payments: list[Payment]
    paid_total: float | None


# --- Tool SQL (Ibnu) ---

class SqlResult(Hasil):
    columns: list[str]
    rows: list[list[str | int | float | None]] = Field(description="Satu daftar per baris, urutannya sama dengan columns.")
    truncated: bool = Field(description="True kalau barisnya lebih banyak daripada yang ditampilkan.")
    notes: list[str]
