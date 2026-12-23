"""Uji semua edge case ke MCP server yang sedang jalan, lokal maupun cloud.

Cara pakai (server harus sudah jalan):
    poetry run python scripts/check_edge_cases.py
    poetry run python scripts/check_edge_cases.py https://alamat-server-di-cloud/mcp
    poetry run python scripts/check_edge_cases.py http://127.0.0.1:8000/mcp docs/edge-case/lokal.md

Nama file di belakang alamat bersifat opsional: jawaban lengkap server disimpan di sana sebagai bukti.
"""

import asyncio
import json
import sys
from datetime import date
from pathlib import Path

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from edge_cases import DAFTAR, EdgeCase, panggil


def pendek(nilai, batas: int) -> str:
    """Isi jawaban dalam satu baris, dipotong kalau terlalu panjang."""
    teks = nilai if isinstance(nilai, str) else json.dumps(nilai, ensure_ascii=False)
    return teks if len(teks) <= batas else f"{teks[:batas]} … ({len(teks)} huruf)"


def bukti(kasus: EdgeCase, jawaban: dict | str, status: str) -> str:
    return (
        f"## {kasus.id}. {kasus.masalah} ({status})\n\n"
        f"- **Akibat kalau tidak ditangani:** {kasus.akibat}\n"
        f"- **Panggilan:** `{kasus.tool}` dengan `{pendek(kasus.input, 100)}`\n"
        f"- **Diharapkan:** {kasus.diharapkan}\n"
        f"- **Jawaban server** ({'ditolak' if isinstance(jawaban, str) else 'berhasil'}):\n\n"
        f"```\n{pendek(jawaban, 1200)}\n```\n"
    )


async def periksa(url: str, file_bukti: str | None) -> bool:
    laporan, lolos = [], 0
    async with streamable_http_client(url) as (baca, tulis, _), ClientSession(baca, tulis) as sesi:
        await sesi.initialize()
        for kasus in DAFTAR:
            jawaban = await panggil(sesi, kasus)
            status = "LOLOS" if kasus.lolos(jawaban) else "GAGAL"
            lolos += status == "LOLOS"
            print(f"{status}  {kasus.id}  {kasus.masalah}")
            laporan.append(bukti(kasus, jawaban, status))

    ringkasan = f"{lolos} dari {len(DAFTAR)} edge case lolos"
    print(f"\n{ringkasan} di {url}")
    if file_bukti:
        kepala = f"# Bukti uji edge case\n\n{ringkasan}. Server: {url}, {date.today():%Y-%m-%d}.\n"
        Path(file_bukti).parent.mkdir(parents=True, exist_ok=True)
        Path(file_bukti).write_text("\n".join([kepala, *laporan]), encoding="utf-8")
    return lolos == len(DAFTAR)


if __name__ == "__main__":
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000/mcp"
    semua_lolos = asyncio.run(periksa(url, sys.argv[2] if len(sys.argv) > 2 else None))
    sys.exit(0 if semua_lolos else 1)
