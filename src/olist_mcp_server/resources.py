"""Resource: data baca-saja yang bisa dibaca agent sebelum memilih tool."""

from olist_mcp_server.app import mcp
from olist_mcp_server.database import query

CATATAN = """
- Harga dan ongkir ada di order_items, dalam real Brasil (BRL). Produk yang sama bisa punya beberapa harga.
- Tidak ada nama produk. Produk dikenali dari product_id dan kategorinya.
- Kategori ditulis dalam bahasa Portugis; terjemahan Inggrisnya di category_translation. Sebagian produk tidak punya kategori.
- Satu order bisa berisi beberapa barang, pembayaran, dan ulasan. Hitung masing-masing terpisah sebelum digabung.
- customer_id berganti di setiap order. Orang yang sama dikenali dari customer_unique_id.
- Data padat dari Januari 2017 sampai Agustus 2018. Di luar itu hampir kosong.
- Tanggal berbentuk teks 'YYYY-MM-DD HH:MM:SS', jadi bisa diurutkan dan dibandingkan langsung.
- NULL berarti datanya tidak ada, bukan nol.
""".strip()


@mcp.resource("olist://schema", name="Skema database Olist", mime_type="text/markdown")
def skema_database() -> str:
    """Tabel, kolom, hubungan antartabel, dan hal yang perlu diketahui sebelum membaca datanya."""
    # Dibaca langsung dari database, jadi selalu sama dengan isi yang sebenarnya.
    tabel = query("SELECT sql FROM sqlite_master WHERE type = 'table' ORDER BY rowid")
    definisi = "\n\n".join(baris["sql"] + ";" for baris in tabel)
    return f"# Skema database Olist\n\n```sql\n{definisi}\n```\n\n## Yang perlu diketahui\n\n{CATATAN}\n"
