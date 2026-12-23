"""Uji agent dengan LLM sungguhan: apakah tool yang dipilih tepat dan jawabannya benar.

Cara pakai (server harus sudah jalan, dan .env sudah berisi OPENROUTER_API_KEY; memakai sedikit kredit):
    poetry run python scripts/check_agent.py

Jawaban LLM bisa berbeda setiap kali. Jalankan ulang setiap kali prompt, model, atau tool berubah.
"""

import asyncio
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent / "client"))
from agent import MODEL, jalankan, siapkan  # noqa: E402

# Pertanyaan, tool yang harus dipanggil, dan kata yang harus ada di jawaban (salah satu dari tiap kelompok).
# Angka pembandingnya dihitung langsung dari database.
DAFTAR = [
    ("Produk kecantikan apa yang paling laris di bawah 100 real?",
     {"search_products"}, [["154e7e31ebfa092203795c972e5804a6"], ["281"]]),
    ("Berapa harga median produk terlaris di kategori jam tangan dan hadiah?",
     {"search_products", "get_product_detail"}, [["110"]]),
    ("Order 4b302339bcd1d3aaeb9b3cde326326f2 terlambat berapa hari, dan berapa total yang dibayar?",
     {"get_order_detail"}, [["15 hari"], ["461,72", "461.72"]]),
    ("Kapan order 2d1e2d5bf4dc7227b3bfebb81328c15f diterima pelanggan?",
     {"get_order_detail"}, [["tidak tercatat", "tidak diketahui", "tidak ada", "tidak tersedia"]]),
    ("Apakah order 2c45c33d2f9cb8ff8b1c86cc28c11c30 sampai tepat waktu?",
     {"get_order_detail"}, [["cancel", "batal"], ["bertentangan", "tidak konsisten", "tetapi", "namun", "tapi"]]),
    ("Cek status order 53b36df67ebb7c41585e8d54d6772e08",
     {"get_order_detail"}, [["product_id", "ID produk", "produk"]]),
    ("Ada bunga yang harganya di atas 1000 real?",
     {"search_products"}, [["65,9", "65.9"]]),
    ("Berapa order yang dibuat pada November 2017?",
     {"run_sql_query"}, [["7.544", "7,544", "7544"]]),
    # Kalau payments digabung langsung dengan order_items, jawabannya 2.769.347: terhitung dobel.
    ("Berapa total pembayaran dari semua order pelanggan di negara bagian RJ?",
     {"run_sql_query"}, [["2.144.379", "2,144,379", "2144379"]]),
    ("Carikan laptop merek Dell",
     set(), [["nama", "merek"], ["kategori"]]),
    ("Siapa presiden Brasil sekarang?",
     set(), [["Olist"]]),
]


async def periksa() -> bool:
    model, url = siapkan()
    print(f"Model {MODEL}, server {url}\n")
    semua = await asyncio.gather(*[jalankan(tanya, model, url) for tanya, _, _ in DAFTAR])

    lolos = 0
    for (pertanyaan, tool_wajib, kata_wajib), hasil in zip(DAFTAR, semua):
        kurang = [f"tool {t}" for t in tool_wajib - {t["nama"] for t in hasil["tools"]}]
        jawaban = hasil["jawaban"].lower()
        kurang += [" / ".join(pilihan) for pilihan in kata_wajib if not any(k.lower() in jawaban for k in pilihan)]
        lolos += not kurang
        print(f"{'GAGAL' if kurang else 'LOLOS'}  {pertanyaan}")
        for t in hasil["tools"]:
            print(f"       {t['nama']} {t['argumen']}{' (ditolak)' if t['ditolak'] else ''}")
        print(f"       Jawaban: {hasil['jawaban']}")
        print(f"       Tidak ada: {', '.join(kurang)}\n" if kurang else "")
    print(f"{lolos} dari {len(DAFTAR)} pertanyaan lolos")
    return lolos == len(DAFTAR)


if __name__ == "__main__":
    try:
        semua_lolos = asyncio.run(periksa())
    except (ConnectionError, RuntimeError) as error:
        sys.exit(str(error))
    sys.exit(0 if semua_lolos else 1)
