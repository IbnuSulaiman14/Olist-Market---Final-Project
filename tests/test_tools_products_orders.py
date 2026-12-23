"""Uji tool 1-3 lewat MCP client. Angka pembandingnya dihitung langsung dari CSV asli, bukan dari database."""

import pytest


@pytest.fixture
def panggil(lewat_client):
    """Panggil satu tool. Hasilnya isi jawaban kalau berhasil, teks pesan kalau gagal."""
    def jalankan(tool, **argumen):
        hasil = lewat_client(lambda sesi: sesi.call_tool(tool, argumen))
        return hasil.content[0].text if hasil.isError else hasil.structuredContent

    return jalankan


# --- search_products ---

def test_cari_tanpa_saringan_mengurutkan_dari_yang_paling_laris(panggil):
    hasil = panggil("search_products", limit=2)
    assert hasil["total_found"] == 32951
    assert [(p["product_id"], p["units_ordered"]) for p in hasil["products"]] == [
        ("aca2eb7d00ea1a7b8ebd4e68314663af", 527),
        ("99a4788cb24856965c36a24e339b6058", 488),
    ]


def test_cari_per_kategori_dan_harga_maksimum(panggil):
    hasil = panggil("search_products", category="health_beauty", max_price=100)
    assert hasil["total_found"] == 1493
    assert len(hasil["products"]) == 10
    assert hasil["products"][0] == {
        "product_id": "154e7e31ebfa092203795c972e5804a6",
        "category": "beleza_saude",
        "category_english": "health_beauty",
        "units_ordered": 281,
        "price_min": 19.99,
        "price_max": 23.99,
    }


def test_produk_cocok_kalau_pernah_terjual_di_rentang_itu(panggil):
    hasil = panggil("search_products", category="health_beauty", min_price=50, max_price=60)
    assert hasil["total_found"] == 216
    kedua = hasil["products"][1]  # terjual 44,98 sampai 59,90: sebagian di luar rentang, tetap cocok
    assert (kedua["price_min"], kedua["price_max"]) == (44.98, 59.9)


def test_harga_minimum(panggil):
    assert panggil("search_products", min_price=5000)["total_found"] == 3


@pytest.mark.parametrize("kategori", ["health_beauty", "beleza_saude", "Health Beauty", " HEALTH_BEAUTY "])
def test_kategori_inggris_dan_portugis_memberi_hasil_yang_sama(panggil, kategori):
    hasil = panggil("search_products", category=kategori, limit=1)
    assert hasil["products"][0]["category"] == "beleza_saude"


def test_kategori_yang_tidak_ada_dijawab_dengan_daftar_pilihan(panggil):
    pesan = panggil("search_products", category="kecantikan")
    assert "Kategori 'kecantikan' tidak ada" in pesan
    assert "health_beauty" in pesan


def test_membaca_semua_halaman(panggil):
    # 216 produk, 50 per halaman: tidak ada yang terlewat, dobel, atau berubah urutan.
    saringan = {"category": "health_beauty", "min_price": 50, "max_price": 60, "limit": 50}
    halaman = [panggil("search_products", **saringan)]
    while halaman[-1]["next_cursor"]:
        halaman.append(panggil("search_products", **saringan, cursor=halaman[-1]["next_cursor"]))
    assert [len(h["products"]) for h in halaman] == [50, 50, 50, 50, 16]
    assert {h["total_found"] for h in halaman} == {216}
    semua = [(-p["units_ordered"], p["product_id"]) for h in halaman for p in h["products"]]
    assert semua == sorted(set(semua))


def test_halaman_yang_pas_tidak_menawarkan_halaman_kosong(panggil):
    assert panggil("search_products", min_price=5000, limit=3)["next_cursor"] is None


def test_cursor_boleh_dipakai_dengan_nama_kategori_bahasa_lain(panggil):
    cursor = panggil("search_products", category="health_beauty", limit=1)["next_cursor"]
    kedua = panggil("search_products", category="beleza_saude", limit=1, cursor=cursor)
    assert kedua["products"] == panggil("search_products", category="health_beauty", limit=2)["products"][1:]


def test_cursor_rusak(panggil):
    assert "tidak dikenali" in panggil("search_products", cursor="halaman 2")


# --- get_product_detail ---

def test_detail_produk_dengan_beberapa_harga(panggil):
    assert panggil("get_product_detail", product_id="53b36df67ebb7c41585e8d54d6772e08") == {
        "product_id": "53b36df67ebb7c41585e8d54d6772e08",
        "category": "relogios_presentes",
        "category_english": "watches_gifts",
        "photos": 3,
        "weight_g": 584,
        "length_cm": 16,
        "height_cm": 11,
        "width_cm": 13,
        "price_min": 99.9,
        "price_median": 110.0,
        "price_max": 179.9,
        "units_ordered": 323,
        "sellers": 3,
        "notes": [],
    }


def test_produk_yang_tidak_ada(panggil):
    assert "tidak ada di data Olist" in panggil("get_product_detail", product_id="0" * 32)


# --- get_order_detail ---

def test_detail_order_dengan_dua_barang_dan_dua_pembayaran(panggil):
    order = panggil("get_order_detail", order_id="4b302339bcd1d3aaeb9b3cde326326f2")
    assert (order["status"], order["customer_city"], order["customer_state"]) == ("delivered", "passira", "PE")
    assert [(b["price"], b["freight"]) for b in order["items"]] == [(174.99, 43.37), (199.99, 43.37)]
    assert [(p["installments"], p["value"]) for p in order["payments"]] == [(9, 428.11), (2, 33.61)]
    # Totalnya tidak terhitung dobel, dan yang dibayar sama dengan barang + ongkir.
    assert (order["items_total"], order["freight_total"], order["paid_total"]) == (374.98, 86.74, 461.72)


@pytest.mark.parametrize("order_id, terlambat", [
    ("4b302339bcd1d3aaeb9b3cde326326f2", True),   # diterima 8 Juni, perkiraan 24 Mei
    ("8563039e855156e48fccee4d611a3196", False),  # diterima tepat di hari perkiraan
    ("002f19a65a2ddd70a090297872e6d64e", None),   # masih dikirim, belum ada tanggal terima
])
def test_keterlambatan(panggil, order_id, terlambat):
    assert panggil("get_order_detail", order_id=order_id)["delivered_late"] is terlambat


def test_order_yang_tidak_ada(panggil):
    assert "tidak ada di data Olist" in panggil("get_order_detail", order_id="0" * 32)


def test_id_yang_terpotong(panggil):
    assert "harus 32 karakter, yang diterima 8" in panggil("get_order_detail", order_id="4b302339")


@pytest.mark.parametrize("order_id, isi_catatan", [
    ("4b302339bcd1d3aaeb9b3cde326326f2", None),  # data lengkap: tidak ada peringatan
    ("002f19a65a2ddd70a090297872e6d64e", None),  # masih dikirim: wajar belum ada tanggal terima
    ("c1e2bf2b7dd3309f2f5356c6b63968fa", "delivered_at lebih awal daripada shipped_at"),
    ("bfbd0f9bdef84302105ad712db648a6c", "Data pembayaran order ini tidak tercatat"),
])
def test_peringatan_hanya_muncul_kalau_perlu(panggil, order_id, isi_catatan):
    notes = panggil("get_order_detail", order_id=order_id)["notes"]
    assert notes == [] if isi_catatan is None else isi_catatan in notes[0]
