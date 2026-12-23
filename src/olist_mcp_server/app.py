"""Objek MCP server yang dipakai bersama oleh tool, resource, dan prompt."""

import os

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.utilities.func_metadata import ArgModelBase
from mcp.types import ToolAnnotations

# Bawaannya, SDK membuang parameter yang tidak dikenal tanpa pesan apa pun. Akibatnya
# search_products(keyword="laptop") menampilkan semua produk. Dengan ini, semua tool menolaknya.
ArgModelBase.model_config["extra"] = "forbid"

# Label untuk semua tool: hanya membaca, dan hanya dari database ini. Client bisa memakainya, misalnya untuk
# tidak meminta izin di setiap panggilan. Label ini petunjuk, bukan pengaman: yang menolak perubahan adalah
# koneksi baca-saja di database.py.
BACA_SAJA = ToolAnnotations(readOnlyHint=True, openWorldHint=False)

mcp = FastMCP(
    "Olist MCP Server",
    instructions=(
        "Data e-commerce Olist di Brasil, 2016-2018: produk, order, penjual, pembayaran, dan ulasan. "
        "Baca resource olist://schema untuk mengetahui tabel, kolom, dan batasan datanya."
    ),
    host="0.0.0.0",  # supaya bisa dihubungi dari luar container
    port=int(os.environ.get("PORT", 8000)),  # Cloud Run menentukan port lewat PORT
    # Tiap permintaan berdiri sendiri. Di cloud, permintaan berikutnya bisa jatuh ke instance lain
    # yang tidak mengenal sesi lama, lalu gagal dengan "Session not found".
    stateless_http=True,
)
