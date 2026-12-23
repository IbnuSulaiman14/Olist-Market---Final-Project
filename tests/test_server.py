"""Pastikan server bisa dihubungi lewat MCP client dan resource skemanya benar."""

import sqlite3

import pytest

from olist_mcp_server.database import query

TABEL = {
    "customers", "sellers", "category_translation", "products",
    "orders", "order_items", "payments", "reviews",
}


def test_resource_skema_terdaftar(lewat_client):
    hasil = lewat_client(lambda sesi: sesi.list_resources())
    assert "olist://schema" in [str(r.uri) for r in hasil.resources]


def test_skema_memuat_semua_tabel_dan_catatan(lewat_client):
    isi = lewat_client(lambda sesi: sesi.read_resource("olist://schema")).contents[0].text
    assert {t for t in TABEL if f"CREATE TABLE {t} (" in isi} == TABEL
    assert "REFERENCES orders (order_id)" in isi  # agent bisa melihat cara menghubungkan tabel
    assert "Tidak ada nama produk" in isi


def test_setiap_tool_dan_parameter_punya_penjelasan(lewat_client):
    # Agent memilih tool dan mengisi parameter hanya dari penjelasan ini.
    for tool in lewat_client(lambda sesi: sesi.list_tools()).tools:
        assert tool.description, tool.name
        for nama, parameter in tool.inputSchema["properties"].items():
            assert parameter.get("description"), f"{tool.name}: {nama}"


@pytest.mark.parametrize("nama", ["search_products", "get_product_detail", "get_order_detail", "run_sql_query"])
def test_tool_menjelaskan_bentuk_jawaban_dan_sifatnya(lewat_client, nama):
    tool = next(t for t in lewat_client(lambda sesi: sesi.list_tools()).tools if t.name == nama)
    assert "notes" in tool.outputSchema["properties"]
    assert tool.outputSchema["additionalProperties"] is False  # kolom yang tidak dijelaskan ditolak server
    assert (tool.annotations.readOnlyHint, tool.annotations.openWorldHint) == (True, False)


def test_query_mengembalikan_dict():
    assert query("SELECT COUNT(*) AS jumlah FROM orders") == [{"jumlah": 99441}]


@pytest.mark.parametrize("perintah", [
    "DELETE FROM orders",
    "UPDATE order_items SET price = 0",
    "DROP TABLE reviews",
    "CREATE TABLE baru (id INTEGER)",
])
def test_database_menolak_semua_perubahan(perintah):
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        query(perintah)


def test_nilai_dari_pengguna_tidak_dibaca_sebagai_sql():
    assert query("SELECT * FROM orders WHERE order_id = ?", ("x' OR '1'='1",)) == []
