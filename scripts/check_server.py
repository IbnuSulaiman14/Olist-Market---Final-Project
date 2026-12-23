"""Hubungi MCP server sebagai client dan tampilkan semua yang tersedia di sana.

Cara pakai (server harus sudah jalan):
    poetry run python scripts/check_server.py
    poetry run python scripts/check_server.py https://alamat-server-di-cloud/mcp
"""

import asyncio
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def periksa(url: str) -> None:
    async with streamable_http_client(url) as (baca, tulis, _), ClientSession(baca, tulis) as sesi:
        info = await sesi.initialize()
        print(f"Tersambung ke {info.serverInfo.name} di {url}")

        tools = (await sesi.list_tools()).tools
        resources = (await sesi.list_resources()).resources
        prompts = (await sesi.list_prompts()).prompts
        print(f"\nTool ({len(tools)})", *[f"  {t.name}: {t.description}" for t in tools], sep="\n")
        print(f"\nResource ({len(resources)})", *[f"  {r.uri}: {r.description}" for r in resources], sep="\n")
        print(f"\nPrompt ({len(prompts)})", *[f"  {p.name}: {p.description}" for p in prompts], sep="\n")

        for resource in resources:
            isi = (await sesi.read_resource(resource.uri)).contents[0].text
            print(f"\n--- isi {resource.uri} ---\n{isi}")


if __name__ == "__main__":
    asyncio.run(periksa(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/mcp"))
