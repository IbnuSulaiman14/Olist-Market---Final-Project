"""Uji alur agent dengan MCP server sungguhan dan model tiruan, jadi tidak butuh API key.

Pilihan tool dan mutu jawaban model yang sebenarnya diuji terpisah oleh scripts/check_agent.py.
"""

import asyncio

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import jalankan

PRODUK = "53b36df67ebb7c41585e8d54d6772e08"


class ModelTiruan(GenericFakeChatModel):
    """Menjawab sesuai naskah dan mencatat pesan yang dibacanya."""
    dibaca: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, *args, **kwargs):
        self.dibaca.append(messages)
        return super()._generate(messages, *args, **kwargs)


def panggil(nama: str, nomor: int = 1, **argumen) -> AIMessage:
    return AIMessage("", tool_calls=[{"name": nama, "args": argumen, "id": f"panggilan-{nomor}"}])


def test_agent_memanggil_tool_lalu_menjawab(url_server):
    model = ModelTiruan(messages=iter([panggil("get_product_detail", product_id=PRODUK), "Mediannya 110 BRL."]))
    assert asyncio.run(jalankan("Berapa harganya?", model, url_server)) == {
        "jawaban": "Mediannya 110 BRL.",
        "tools": [{"nama": "get_product_detail", "argumen": {"product_id": PRODUK}, "ditolak": False}],
    }
    assert "CREATE TABLE orders" in model.dibaca[0][0].text  # skema dari resource ada di system prompt
    assert '"price_median": 110.0' in str(model.dibaca[-1][-1].content)  # hasil tool sampai ke model


def test_model_menerima_pesan_penolakan_dan_bisa_memperbaiki(url_server):
    model = ModelTiruan(messages=iter([
        panggil("get_order_detail", 1, order_id=PRODUK),
        panggil("get_product_detail", 2, product_id=PRODUK),
        "Itu ID produk.",
    ]))
    hasil = asyncio.run(jalankan("Cek order ini", model, url_server))
    assert "adalah product_id, bukan order_id" in str(model.dibaca[1][-1].content)
    assert [(t["nama"], t["ditolak"]) for t in hasil["tools"]] == [
        ("get_order_detail", True), ("get_product_detail", False),
    ]


def test_agent_berhenti_kalau_model_terus_memanggil_tool(url_server):
    terus_memanggil = (panggil("search_products", nomor, limit=1) for nomor in range(1000))
    model = ModelTiruan(messages=terus_memanggil)
    hasil = asyncio.run(jalankan("Cari terus", model, url_server))
    assert len(model.dibaca) == 12
    assert [t["ditolak"] for t in hasil["tools"]] == [False] * 8 + [True] * 4


def test_server_mati_dijelaskan():
    with pytest.raises(ConnectionError, match="tidak bisa dihubungi"):
        asyncio.run(jalankan("Halo", ModelTiruan(messages=iter([])), "http://127.0.0.1:9/mcp"))
