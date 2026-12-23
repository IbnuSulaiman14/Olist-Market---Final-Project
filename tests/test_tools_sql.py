"""Uji run_sql_query: hitungannya benar, dan SQL yang berbahaya atau rakus ditolak."""

import asyncio
import time

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from olist_mcp_server import tools_sql

TANPA_AKHIR = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT COUNT(*) FROM c"


@pytest.fixture
def sql(lewat_client):
    """Jalankan satu SQL. Hasilnya isi jawaban kalau berhasil, teks pesan kalau ditolak."""
    def jalankan(perintah):
        hasil = lewat_client(lambda sesi: sesi.call_tool("run_sql_query", {"sql": perintah}))
        return hasil.content[0].text if hasil.isError else hasil.structuredContent

    return jalankan


def test_hitungan_per_kelompok(sql):
    assert sql("SELECT order_status, COUNT(*) AS jumlah FROM orders GROUP BY 1 ORDER BY 2 DESC LIMIT 2") == {
        "columns": ["order_status", "jumlah"],
        "rows": [["delivered", 96478], ["shipped", 1107]],
        "truncated": False,
        "notes": [],
    }


def test_dua_kolom_bernama_sama_tidak_hilang(sql):
    hasil = sql("SELECT o.order_id, i.order_id FROM orders o JOIN order_items i USING (order_id) LIMIT 1")
    assert hasil["columns"] == ["order_id", "order_id"]
    assert len(hasil["rows"][0]) == 2


def test_tepat_50_baris_tidak_dianggap_terpotong(sql):
    hasil = sql("SELECT order_id FROM orders LIMIT 50")
    assert (len(hasil["rows"]), hasil["truncated"], hasil["notes"]) == (50, False, [])


def test_hasil_kosong_dijelaskan(sql):
    hasil = sql("SELECT * FROM products WHERE product_category_name = 'health_beauty'")
    assert hasil["rows"] == []
    assert "bahasa Portugis" in hasil["notes"][0]


@pytest.mark.parametrize("perintah, pesan", [
    ("DROP TABLE orders", "diawali SELECT"),
    ("", "diawali SELECT"),
    ("PRAGMA database_list", "diawali SELECT"),
    ("WITH x AS (SELECT 1) DELETE FROM orders", "Hanya SELECT"),
    ("WITH x AS (SELECT 1) INSERT INTO sellers SELECT 1, 1, 1, 1", "Hanya SELECT"),
    ("SELECT file FROM pragma_database_list", "Hanya SELECT"),  # membocorkan lokasi file di server
    ("SELECT load_extension('x')", "Hanya SELECT"),
    ("SELECT 1; DROP TABLE orders", "satu perintah"),
    ("SELECT LENGTH(zeroblob(900000000))", "too big"),
    ("SELECT printf('%.*c', 90000, 'x')", "lebih dari 30000 huruf"),
    ("SELECT DISTINCT a.order_id || b.order_id FROM orders a, orders b ORDER BY 1", "terlalu banyak memori"),
])
def test_sql_yang_ditolak(sql, perintah, pesan):
    assert pesan in sql(perintah)


@pytest.mark.parametrize("perintah", ["ATTACH '{uri}?mode=rwc' AS b", "VACUUM INTO '{path}'"])
def test_menulis_file_ditolak_oleh_sqlite(monkeypatch, tmp_path, perintah):
    # Pemeriksaan kata pertama dilewati di sini, untuk membuktikan lapis di belakangnya juga menolak.
    monkeypatch.setattr(tools_sql.re, "match", lambda *_: True)
    berkas = tmp_path / "baru.db"
    with pytest.raises(ToolError, match="Hanya SELECT"):
        tools_sql.jalankan_select(perintah.format(uri=berkas.as_uri(), path=berkas.as_posix()))
    assert not berkas.exists()


def test_query_lambat_dihentikan_tanpa_menahan_permintaan_lain(lewat_client):
    async def panggil(sesi, perintah):
        mulai = time.monotonic()
        hasil = await sesi.call_tool("run_sql_query", {"sql": perintah})
        return hasil.content[0].text, time.monotonic() - mulai

    async def bersamaan(sesi):
        lambat = asyncio.create_task(panggil(sesi, TANPA_AKHIR))
        await asyncio.sleep(0.5)  # pastikan query lambat sudah berjalan
        return await panggil(sesi, "SELECT 1"), await lambat

    (_, lama_cepat), (pesan, lama_lambat) = lewat_client(bersamaan)
    assert "dihentikan setelah 5 detik" in pesan
    assert lama_cepat < 3
    assert lama_lambat < 8
