"""Daftar edge case: input uji dan hasil yang diharapkan.

Satu daftar ini dipakai dua kali: oleh check_edge_cases.py (laporan) dan tests/test_edge_cases.py (pytest).
Jawaban tool berupa dict kalau berhasil, atau teks pesan kalau ditolak.
"""

from collections.abc import Callable
from dataclasses import dataclass

from mcp import ClientSession


@dataclass
class EdgeCase:
    id: str
    area: str
    masalah: str
    akibat: str  # kalau tidak ditangani
    tool: str
    input: dict
    diharapkan: str
    lolos: Callable[[dict | str], bool]


async def panggil(sesi: ClientSession, kasus: EdgeCase) -> dict | str:
    hasil = await sesi.call_tool(kasus.tool, kasus.input)
    return hasil.content[0].text if hasil.isError else hasil.structuredContent


def ditolak(*kata: str) -> Callable:
    """Panggilan ditolak, dan pesannya memuat semua kata ini."""
    return lambda jawaban: isinstance(jawaban, str) and all(k in jawaban for k in kata)


def dijawab(cek: Callable[[dict], bool]) -> Callable:
    """Panggilan berhasil, dan isinya memenuhi syarat ini."""
    return lambda jawaban: isinstance(jawaban, dict) and cek(jawaban)


def dicatat(*kata: str) -> Callable:
    """Panggilan berhasil, dan kolom notes memuat semua kata ini."""
    return dijawab(lambda jawaban: all(k in " ".join(jawaban.get("notes", [])) for k in kata))


# next_cursor dari search_products(limit=50) tanpa kategori.
CURSOR_SEMUA_KATEGORI = "111.84f456958365164420cfc80fbe4c7fab.2a2701cd"

DAFTAR = [
    # --- Input ---
    EdgeCase(
        "I1", "Input", "Nama parameter yang tidak dikenal",
        "Olist tidak punya nama produk, tetapi agent bisa mengarang parameter keyword. Parameter itu dibuang "
        "diam-diam, lalu produk terlaris disajikan sebagai hasil pencarian 'laptop'.",
        "search_products", {"keyword": "laptop"},
        "Ditolak, pesannya menyebut keyword",
        ditolak("keyword"),
    ),
    EdgeCase(
        "I2", "Input", "Harga minimum lebih besar dari harga maksimum",
        "Dijawab 0 produk, seolah-olah barangnya tidak ada. Padahal inputnya yang terbalik.",
        "search_products", {"min_price": 200, "max_price": 50},
        "Ditolak, pesannya menyebut kedua parameter",
        ditolak("min_price", "max_price"),
    ),
    EdgeCase(
        "I3", "Input", "Kategori diisi teks kosong",
        "Agent bisa mengirim teks kosong untuk parameter yang tidak dipakai. Permintaan yang wajar ikut ditolak.",
        "search_products", {"category": "", "limit": 1},
        "Dianggap tanpa kategori: 32.951 produk",
        dijawab(lambda j: j["total_found"] == 32951),
    ),
    EdgeCase(
        "I4", "Input", "ID berisi spasi dan huruf besar",
        "ID yang disalin dari chat atau spreadsheet dianggap tidak ada, padahal produknya ada.",
        "get_product_detail", {"product_id": " 53B36DF67EBB7C41585E8D54D6772E08 "},
        "Produk tetap ditemukan",
        dijawab(lambda j: j["product_id"] == "53b36df67ebb7c41585e8d54d6772e08"),
    ),
    EdgeCase(
        "I5", "Input", "Kategori berisi 20.000 huruf",
        "Teksnya dikembalikan utuh di pesan error, lalu ikut dibayar sebagai token LLM.",
        "search_products", {"category": "a" * 20_000},
        "Ditolak dengan pesan di bawah 1.000 huruf",
        lambda j: isinstance(j, str) and len(j) < 1000,
    ),
    EdgeCase(
        "I6", "Input", "Cursor dipakai dengan kategori yang berbeda",
        "Cursor ini dari pencarian semua kategori. Kalau dipakai untuk health_beauty, 10 produk terlarisnya "
        "terlewat tanpa peringatan.",
        "search_products", {"category": "health_beauty", "limit": 1, "cursor": CURSOR_SEMUA_KATEGORI},
        "Ditolak, pesannya menyebut bahwa saringannya berbeda",
        ditolak("cursor", "berbeda"),
    ),
    EdgeCase(
        "I7", "Input", "SQL menyebut kolom yang tidak ada",
        "Hampir semua toko punya nama produk, jadi agent wajar menebak product_name. Tanpa daftar kolom, "
        "ia hanya bisa menebak lagi.",
        "run_sql_query", {"sql": "SELECT product_name FROM products LIMIT 5"},
        "Ditolak, pesannya memuat nama tabel dan kolom yang ada",
        ditolak("product_name", "product_category_name", "order_items"),
    ),
    # --- Hasil ---
    EdgeCase(
        "H1", "Hasil", "Tidak ada produk di rentang harga itu",
        "Agent hanya menerima angka 0 dan menyimpulkan kategorinya kosong.",
        "search_products", {"category": "flowers", "min_price": 1000},
        "Bukan error: 0 produk, dengan catatan rentang harga yang tersedia (15,60 sampai 65,90)",
        dicatat("15.6", "65.9"),
    ),
    EdgeCase(
        "H2", "Hasil", "Produk yang cocok sangat banyak",
        "Satu kategori berisi 3.029 produk. Kalau dikirim semua, jawabannya memenuhi konteks LLM.",
        "search_products", {"category": "cama_mesa_banho", "limit": 50},
        "Paling banyak 50 produk, dan jumlah seluruhnya tetap disebut",
        dijawab(lambda j: j["total_found"] == 3029 and len(j["products"]) == 50),
    ),
    EdgeCase(
        "H3", "Hasil", "ID yang dikirim milik tabel lain",
        "Semua ID di Olist berbentuk sama, 32 karakter. Kalau product_id tertukar dengan order_id, "
        "jawabannya 'tidak ditemukan', padahal ID itu ada.",
        "get_order_detail", {"order_id": "53b36df67ebb7c41585e8d54d6772e08"},
        "Ditolak, pesannya menyebut bahwa itu product_id",
        ditolak("product_id"),
    ),
    EdgeCase(
        "H4", "Hasil", "Order tanpa data barang",
        "775 order tidak punya data barang, walaupun pembayarannya tercatat. Agent bisa menyebut order itu kosong.",
        "get_order_detail", {"order_id": "00a500bc03bc4ec968e574c2553bed4b"},
        "Order tetap tampil, total barang null, dengan catatan bahwa data barangnya tidak ada",
        lambda j: dicatat("barang")(j) and j["items"] == [] and j["items_total"] is None,
    ),
    EdgeCase(
        "H5", "Hasil", "Hasil SQL berisi puluhan ribu baris",
        "Tanpa batas, 99.441 baris dikirim sekaligus. Jawabannya memenuhi konteks LLM dan ikut dibayar.",
        "run_sql_query", {"sql": "SELECT order_id FROM orders"},
        "Paling banyak 50 baris, dengan catatan bahwa hasilnya dipotong",
        lambda j: dicatat("50 baris")(j) and len(j["rows"]) == 50 and j["truncated"],
    ),
    # --- Data ---
    EdgeCase(
        "D1", "Data", "Order delivered tanpa tanggal terima",
        "8 order. Keterlambatannya null tanpa penjelasan, dan agent bisa menyimpulkan barang belum sampai.",
        "get_order_detail", {"order_id": "2d1e2d5bf4dc7227b3bfebb81328c15f"},
        "delivered_late null, dengan catatan bahwa tanggal terimanya tidak tercatat",
        lambda j: dicatat("tanggal terima")(j) and j["delivered_late"] is None,
    ),
    EdgeCase(
        "D2", "Data", "Order canceled yang punya tanggal terima",
        "6 order. Agent bisa menjawab 'sampai tepat waktu' untuk order yang dibatalkan.",
        "get_order_detail", {"order_id": "2c45c33d2f9cb8ff8b1c86cc28c11c30"},
        "Status dan tanggal tampil apa adanya, dengan catatan bahwa keduanya bertentangan",
        dicatat("canceled", "tanggal terima"),
    ),
    EdgeCase(
        "D3", "Data", "Urutan tanggal yang mustahil",
        "189 order dikirim sebelum dibeli atau diterima sebelum dikirim. Lama pengirimannya menjadi minus.",
        "get_order_detail", {"order_id": "7c48bb55e8e4f7e56d412e9653db37bc"},
        "Tanggal tampil apa adanya, dengan catatan bahwa urutannya salah",
        dicatat("shipped_at", "purchased_at"),
    ),
    EdgeCase(
        "D4", "Data", "Produk dengan berat 0 gram",
        "4 produk. Agent menjawab 'beratnya 0 gram', padahal itu salah catat.",
        "get_product_detail", {"product_id": "8038040ee2a71048d4bdbbdc985b69ab"},
        "Berat null, dengan catatan bahwa beratnya salah catat",
        lambda j: dicatat("0 gram")(j) and j["weight_g"] is None,
    ),
    EdgeCase(
        "D5", "Data", "Order dengan 2 barang dan 2 pembayaran",
        "Kalau kedua tabel digabung, barisnya menjadi 4 dan totalnya terhitung dobel: 923,44, bukan 461,72.",
        "get_order_detail", {"order_id": "4b302339bcd1d3aaeb9b3cde326326f2"},
        "Total barang 374,98, ongkir 86,74, dibayar 461,72",
        dijawab(lambda j: (j["items_total"], j["freight_total"], j["paid_total"]) == (374.98, 86.74, 461.72)),
    ),
]
