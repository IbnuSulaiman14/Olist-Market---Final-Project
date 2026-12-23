"""Pemeriksaan ID, dipakai bersama oleh semua tool yang menerima ID."""

from mcp.server.fastmcp.exceptions import ToolError

from olist_mcp_server.database import query

# Semua ID di Olist berbentuk sama, 32 karakter, jadi mudah tertukar.
TABEL_ID = {"product_id": "products", "order_id": "orders", "seller_id": "sellers", "customer_id": "customers"}


def rapikan_id(nilai: str) -> str:
    """Buang spasi di tepi dan kecilkan hurufnya. Semua ID di database memakai huruf kecil."""
    return nilai.strip().lower()


def id_tidak_ditemukan(kolom: str, nilai: str) -> ToolError:
    """Susun pesan yang menyebut penyebabnya: ID tidak lengkap, tertukar, atau memang tidak ada."""
    if len(nilai) != 32:
        return ToolError(f"{kolom} harus 32 karakter, yang diterima {len(nilai)}. Pakai ID lengkap dari hasil tool lain.")
    for kolom_lain, tabel in TABEL_ID.items():
        # Nama tabel dan kolom berasal dari TABEL_ID di atas, bukan dari pengguna.
        if query(f"SELECT 1 FROM {tabel} WHERE {kolom_lain} = ?", (nilai,)):
            return ToolError(f"'{nilai}' adalah {kolom_lain}, bukan {kolom}.")
    return ToolError(f"{kolom} '{nilai}' tidak ada di data Olist.")
