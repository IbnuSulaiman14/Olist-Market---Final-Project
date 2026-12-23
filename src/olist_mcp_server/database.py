"""Satu-satunya pintu ke database. Tool mengambil data lewat fungsi query()."""

import sqlite3
from contextlib import closing
from pathlib import Path

DATABASE = Path(__file__).resolve().parents[2] / "data" / "olist.db"


def buka() -> sqlite3.Connection:
    """Buka koneksi baca-saja."""
    # mode=ro: SQLite menolak semua perintah yang mengubah isi database, apa pun isi query-nya.
    conn = sqlite3.connect(f"{DATABASE.as_uri()}?mode=ro", uri=True)
    # Isi file dibaca langsung dari memori. Query yang menggabungkan 4 tabel turun dari 5 detik ke 1 detik.
    conn.execute("PRAGMA mmap_size = 100000000")
    return conn


def query(sql: str, parameter: tuple | dict = ()) -> list[dict]:
    """Jalankan query dan kembalikan tiap baris sebagai dict.

    Nilai dari pengguna selalu lewat `parameter`, jangan ditempel ke teks SQL:
        query("SELECT * FROM orders WHERE order_id = ?", (order_id,))
    """
    with closing(buka()) as conn:
        conn.row_factory = sqlite3.Row
        return [dict(baris) for baris in conn.execute(sql, parameter)]
