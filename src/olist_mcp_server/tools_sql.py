"""Tool SQL (Ibnu): run_sql_query, untuk hitungan yang tidak bisa dijawab tool lain.

SQL-nya ditulis LLM, jadi tidak dipercaya. Yang memutuskan boleh atau tidak adalah SQLite, bukan pencarian
kata terlarang di teksnya. Koneksi baca-saja saja tidak cukup: ATTACH dan VACUUM INTO tetap bisa menulis
file baru ke server.
"""

import asyncio
import re
import sqlite3
import time
from contextlib import closing
from typing import Annotated

from mcp.server.fastmcp.exceptions import ToolError
from pydantic import Field

from olist_mcp_server.app import BACA_SAJA, mcp
from olist_mcp_server.database import buka, query
from olist_mcp_server.schemas import SqlResult

MAKS_BARIS = 50
MAKS_HURUF = 30_000  # seluruh jawaban
MAKS_HURUF_PER_NILAI = 100_000  # mencegah satu nilai memenuhi memori, misalnya zeroblob(900000000)
MAKS_DETIK = 5
MAKS_MEMORI = 100_000_000  # byte, untuk semua query yang sedang berjalan

# Hanya empat hal ini yang boleh: SELECT, membaca kolom, memanggil fungsi, dan WITH RECURSIVE.
DIIZINKAN = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}


def daftar_kolom() -> str:
    tabel = query(
        "SELECT t.name AS nama, GROUP_CONCAT(k.name, ', ') AS kolom "
        "FROM sqlite_master t JOIN pragma_table_info(t.name) k WHERE t.type = 'table' GROUP BY t.name"
    )
    return "; ".join(f"{t['nama']} ({t['kolom']})" for t in tabel)


def jelaskan(error: Exception) -> str:
    """Ubah pesan SQLite menjadi petunjuk yang bisa dipakai agent untuk memperbaiki SQL-nya."""
    pesan = str(error)
    if "interrupted" in pesan:
        return f"Query dihentikan setelah {MAKS_DETIK} detik. Persempit dengan WHERE, atau gabungkan lebih sedikit tabel."
    if "authoriz" in pesan:
        return "Hanya SELECT ke tabel Olist yang diizinkan."
    if "one statement" in pesan:
        return "Kirim satu perintah SQL saja."
    if "no such" in pesan:
        return f"{pesan}. Tabel dan kolom yang ada: {daftar_kolom()}"
    return f"SQL tidak bisa dijalankan: {pesan}"


def jalankan_select(sql: str) -> SqlResult:
    if not re.match(r"\s*(SELECT|WITH)\b", sql, re.IGNORECASE):
        raise ToolError("SQL harus diawali SELECT atau WITH.")

    batas_waktu = time.monotonic() + MAKS_DETIK
    baris, huruf, terpotong = [], 0, False
    with closing(buka()) as conn:
        # Bawaannya, SQLite menampung data sementara di file. Satu query rakus menulis 900 MB dalam 5 detik, dan di
        # Cloud Run file seperti itu memakai memori server.
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute(f"PRAGMA hard_heap_limit = {MAKS_MEMORI}")
        conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAKS_HURUF_PER_NILAI)
        conn.set_progress_handler(lambda: time.monotonic() > batas_waktu, 10_000)  # dicek tiap 10.000 langkah
        conn.set_authorizer(lambda aksi, *_: sqlite3.SQLITE_OK if aksi in DIIZINKAN else sqlite3.SQLITE_DENY)
        try:
            hasil = conn.execute(sql)
            for nilai in hasil:
                if len(baris) == MAKS_BARIS:
                    terpotong = True
                    break
                baris.append(nilai)
                huruf += len(str(nilai))
                if huruf > MAKS_HURUF:
                    raise ToolError(f"Hasilnya lebih dari {MAKS_HURUF} huruf. Pilih kolom atau baris lebih sedikit.")
        except MemoryError as error:
            raise ToolError("Query ini butuh terlalu banyak memori. Persempit dengan WHERE, atau pilih kolom lebih sedikit.") from error
        except (sqlite3.Error, sqlite3.Warning) as error:
            raise ToolError(jelaskan(error)) from error
        kolom = [k[0] for k in hasil.description]

    catatan = []
    if terpotong:
        catatan.append(f"Hasilnya dipotong di {MAKS_BARIS} baris. Jangan menghitung dari daftar ini; pakai COUNT, SUM, atau AVG.")
    if not baris:
        catatan.append(
            "Tidak ada baris yang cocok. Periksa nilai di WHERE: kategori di products memakai bahasa Portugis, "
            "dan nama kota memakai huruf kecil tanpa aksen."
        )
    return SqlResult(columns=kolom, rows=baris, truncated=terpotong, notes=catatan)


@mcp.tool(annotations=BACA_SAJA)
async def run_sql_query(
    sql: Annotated[str, Field(max_length=5000, description="Satu perintah SELECT dalam dialek SQLite.")],
) -> SqlResult:
    """Jalankan satu perintah SELECT ke database Olist, untuk hitungan yang tidak bisa dijawab tool lain.

    Pakai tool ini untuk pertanyaan seperti "berapa order per bulan" atau "negara bagian mana yang paling banyak
    membeli". Kalau ada tool lain yang cocok, pakai tool itu. Nama tabel dan kolomnya ada di resource olist://schema.
    Hasilnya paling banyak 50 baris, jadi hitung dengan COUNT, SUM, atau AVG di dalam SQL.
    Satu order bisa punya beberapa barang, pembayaran, dan ulasan. Jumlahkan masing-masing per order dulu sebelum
    digabung; kalau tidak, totalnya terhitung dobel.
    """
    # Dijalankan di thread terpisah. Kalau tidak, satu query yang lambat menahan semua permintaan lain.
    return await asyncio.to_thread(jalankan_select, sql)
