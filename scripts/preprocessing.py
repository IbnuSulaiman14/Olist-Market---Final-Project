"""Preprocessing data Olist. Dipanggil oleh build_database.py sebelum data masuk SQLite.

Yang dibetulkan hanya kesalahan tulis yang jawabannya pasti. Baris tidak dihapus, dan
data yang saling bertentangan dibiarkan: itu ditangani dan diuji di MCP server.
Alasan tiap langkah ada di notebooks/01-analisis-data.ipynb.
"""

import pandas as pd

# Salah ketik di file asli: "lenght".
GANTI_NAMA_KOLOM = {
    "product_name_lenght": "product_name_length",
    "product_description_lenght": "product_description_length",
}

TERJEMAHAN_SALAH_EJA = {
    "arts_and_craftmanship": "arts_and_craftsmanship",
    "costruction_tools_garden": "construction_tools_garden",
    "costruction_tools_tools": "construction_tools_tools",
    "fashio_female_clothing": "fashion_female_clothing",
    "home_confort": "home_comfort",
}

# Kategori yang dipakai produk, tetapi tidak ada di file terjemahan.
TERJEMAHAN_BARU = {
    "pc_gamer": "pc_gamer",
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_and_food_processors",
}


def rapikan_teks(teks: pd.Series) -> pd.Series:
    """Ganti baris baru dan spasi berlebih dengan satu spasi. Teks yang isinya hanya spasi jadi kosong."""
    rapi = teks.str.split().str.join(" ")
    return rapi.mask(rapi == "")


def betulkan_kota_penjual(sellers: pd.DataFrame, customers: pd.DataFrame, geolocation: pd.DataFrame) -> pd.Series:
    """Ganti nama kota yang salah tulis dengan kota menurut kode posnya.

    Nama dianggap benar kalau ada di daftar kota pelanggan, yang penulisannya jauh lebih rapi.
    Kalau kode posnya tidak memberi jawaban, nama asli dipertahankan.
    """
    kota_dikenal = set(customers["customer_city"])
    dicek = sellers[~sellers["seller_city"].isin(kota_dikenal)]

    lokasi = geolocation[
        geolocation["geolocation_zip_code_prefix"].isin(dicek["seller_zip_code_prefix"])
        & geolocation["geolocation_city"].isin(kota_dikenal)
    ]
    # Satu kode pos bisa punya beberapa nama kota: ambil yang paling sering muncul.
    kota_per_kode_pos = lokasi.groupby("geolocation_zip_code_prefix")["geolocation_city"].agg(lambda k: k.mode()[0])

    pengganti = dicek["seller_zip_code_prefix"].map(kota_per_kode_pos).dropna()
    kota = sellers["seller_city"].copy()
    kota.loc[pengganti.index] = pengganti
    return kota


def lengkapi_terjemahan(terjemahan: pd.DataFrame) -> pd.DataFrame:
    """Betulkan terjemahan yang salah eja, lalu tambahkan kategori yang belum punya terjemahan."""
    dibetulkan = terjemahan.replace({"product_category_name_english": TERJEMAHAN_SALAH_EJA})
    baru = pd.DataFrame(TERJEMAHAN_BARU.items(), columns=terjemahan.columns)
    return pd.concat([dibetulkan, baru], ignore_index=True)


def preprocessing(mentah: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Jalankan semua langkah. Data mentah tidak diubah; hasilnya tabel yang siap masuk SQLite."""
    bersih = {nama: df.copy() for nama, df in mentah.items() if nama != "geolocation"}

    bersih["products"] = bersih["products"].rename(columns=GANTI_NAMA_KOLOM)
    for kolom in ("review_comment_title", "review_comment_message"):
        bersih["reviews"][kolom] = rapikan_teks(bersih["reviews"][kolom])
    bersih["sellers"]["seller_city"] = betulkan_kota_penjual(
        mentah["sellers"], mentah["customers"], mentah["geolocation"]
    )
    bersih["category_translation"] = lengkapi_terjemahan(bersih["category_translation"])
    return bersih


def hitung_perubahan(mentah: dict[str, pd.DataFrame], bersih: dict[str, pd.DataFrame]) -> list[tuple[str, int]]:
    """Berapa nilai yang berubah di tiap langkah, sebagai bukti untuk README dan presentasi."""
    def berubah(tabel: str, kolom: str) -> int:
        lama, baru = mentah[tabel][kolom], bersih[tabel][kolom]
        return int((lama.notna() & (lama != baru.fillna(""))).sum())

    return [
        ("Komentar ulasan dirapikan", berubah("reviews", "review_comment_message")),
        ("Judul ulasan dirapikan", berubah("reviews", "review_comment_title")),
        ("Kota penjual dibetulkan", berubah("sellers", "seller_city")),
        ("Terjemahan salah eja dibetulkan", len(TERJEMAHAN_SALAH_EJA)),
        ("Terjemahan ditambahkan", len(bersih["category_translation"]) - len(mentah["category_translation"])),
    ]
