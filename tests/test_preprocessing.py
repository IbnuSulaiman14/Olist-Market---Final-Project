"""Uji tiap langkah preprocessing dengan data kecil. Tidak butuh file zip maupun database."""

import pandas as pd

from preprocessing import betulkan_kota_penjual, lengkapi_terjemahan, rapikan_teks


def test_spasi_dan_baris_baru_dirapikan():
    hasil = rapikan_teks(pd.Series(["  Muito\r\nbom   produto ", "Ótimo!!!"]))
    assert hasil.tolist() == ["Muito bom produto", "Ótimo!!!"]


def test_teks_yang_isinya_hanya_spasi_menjadi_kosong():
    hasil = rapikan_teks(pd.Series([" \r\n ", None, "ok"]))
    assert hasil.isna().tolist() == [True, True, False]


def kota_setelah_dibetulkan(kota: str, kode_pos: str) -> str:
    sellers = pd.DataFrame({"seller_zip_code_prefix": [kode_pos], "seller_city": [kota]})
    customers = pd.DataFrame({"customer_city": ["sao paulo", "santos"]})
    geolocation = pd.DataFrame({
        "geolocation_zip_code_prefix": ["01001", "01001", "01001", "01001"],
        "geolocation_city": ["são paulo", "sao paulo", "sao paulo", "santos"],
    })
    return betulkan_kota_penjual(sellers, customers, geolocation)[0]


def test_kota_salah_tulis_diganti_kota_menurut_kode_pos():
    assert kota_setelah_dibetulkan("sao paluo", "01001") == "sao paulo"


def test_kota_yang_sudah_benar_tidak_disentuh():
    # Kode pos 01001 lebih sering tercatat sebagai sao paulo, tetapi santos adalah nama yang sah.
    assert kota_setelah_dibetulkan("santos", "01001") == "santos"


def test_kota_tetap_kalau_kode_posnya_tidak_ada():
    assert kota_setelah_dibetulkan("kota baru", "99999") == "kota baru"


def test_terjemahan_dibetulkan_dan_dilengkapi():
    asli = pd.DataFrame({
        "product_category_name": ["casa_conforto", "bebes"],
        "product_category_name_english": ["home_confort", "baby"],
    })
    hasil = lengkapi_terjemahan(asli).set_index("product_category_name")["product_category_name_english"]
    assert hasil["casa_conforto"] == "home_comfort"
    assert hasil["bebes"] == "baby"
    assert hasil["pc_gamer"] == "pc_gamer"
