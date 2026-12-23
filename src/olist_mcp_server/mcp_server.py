"""Jalankan MCP server lewat streamable HTTP, di path /mcp.

Cara pakai (dari folder proyek):
    poetry run python src/olist_mcp_server/mcp_server.py
"""

import sys

# Import ini yang mendaftarkan tool, resource, dan prompt ke server.
from olist_mcp_server import (  # noqa: F401
    prompts,
    resources,
    tools_products_orders,
    tools_sellers_reviews,
    tools_sql,
)
from olist_mcp_server.app import mcp
from olist_mcp_server.database import DATABASE

if __name__ == "__main__":
    if not DATABASE.exists():
        sys.exit(f"Database tidak ditemukan: {DATABASE}\nJalankan dulu scripts/build_database.py")
    mcp.run(transport="streamable-http")
