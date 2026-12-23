"""Jalankan setiap edge case di scripts/edge_cases.py sebagai satu pengujian."""

import pytest
from edge_cases import CURSOR_SEMUA_KATEGORI, DAFTAR, panggil


@pytest.mark.parametrize("kasus", DAFTAR, ids=lambda k: f"{k.id} {k.masalah}")
def test_edge_case(lewat_client, kasus):
    jawaban = lewat_client(lambda sesi: panggil(sesi, kasus))
    assert kasus.lolos(jawaban), f"Diharapkan: {kasus.diharapkan}\nJawaban: {str(jawaban)[:500]}"


def test_cursor_untuk_i6_masih_asli(lewat_client):
    # Kalau bentuk cursor berubah, I6 tetap harus menguji cursor yang benar-benar dikeluarkan server.
    hasil = lewat_client(lambda sesi: sesi.call_tool("search_products", {"limit": 50}))
    assert hasil.structuredContent["next_cursor"] == CURSOR_SEMUA_KATEGORI
