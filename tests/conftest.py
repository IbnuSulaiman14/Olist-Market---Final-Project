"""Bahan bersama untuk pengujian server.

Bawaannya, server lokal dinyalakan otomatis. Untuk menguji server di cloud dengan
pengujian yang sama, isi MCP_URL dengan alamatnya, misalnya https://alamat-server/mcp
"""

import asyncio
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

SERVER = Path(__file__).resolve().parent.parent / "src" / "olist_mcp_server" / "mcp_server.py"


def port_kosong() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def url_server():
    if os.environ.get("MCP_URL"):
        yield os.environ["MCP_URL"]
        return

    port = port_kosong()
    proses = subprocess.Popen([sys.executable, str(SERVER)], env={**os.environ, "PORT": str(port)})
    try:
        for _ in range(300):  # tunggu paling lama semenit; pemuatan pertama bisa lambat
            if proses.poll() is not None:
                pytest.fail("Server berhenti sebelum siap. Lihat pesan error di atas.")
            try:
                socket.create_connection(("127.0.0.1", port), timeout=0.2).close()
                break
            except OSError:
                time.sleep(0.2)
        else:
            pytest.fail("Server tidak siap dalam semenit.")
        yield f"http://127.0.0.1:{port}/mcp"
    finally:
        proses.terminate()
        proses.wait()


@pytest.fixture
def lewat_client(url_server):
    """Jalankan satu perintah lewat MCP client: lewat_client(lambda sesi: sesi.list_tools())."""
    async def jalankan(perintah):
        async with streamable_http_client(url_server) as (baca, tulis, _), ClientSession(baca, tulis) as sesi:
            await sesi.initialize()
            return await perintah(sesi)

    return lambda perintah: asyncio.run(jalankan(perintah))
