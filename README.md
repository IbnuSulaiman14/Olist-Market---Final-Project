# Olist MCP Server

MCP server yang membuka data e-commerce Olist (Brasil, 2016–2018) untuk AI agent. Final Project Case A, JCAI Purwadhika.

```
Pengguna → Streamlit → Agent (LangChain) → MCP server (Docker, cloud) → SQLite
```

## Status

| Bagian | Pegang | Status |
|---|---|---|
| Analisis data, preprocessing, SQLite | Ibnu | Selesai |
| Kerangka server + resource skema | Ibnu | Selesai |
| Tool 1–3 | Ibnu | Selesai |
| Tool 4–5 + prompt template | Bonny | Belum |
| Edge case input, hasil, data | Ibnu | Selesai di lokal, belum diuji di cloud |
| Edge case keamanan, penanganan error, transport | Bonny | Belum |
| Docker, deploy, keamanan | Bonny | Belum |
| Agent LangChain | Ibnu | Selesai di lokal, teruji dengan LLM sungguhan, belum diuji ke URL cloud |
| Streamlit | Bonny | Belum |

Fitur tambahan (nice to have) yang sudah ada:

| Fitur | Pegang | Status |
|---|---|---|
| Output schema dan anotasi tool | Masing-masing | Selesai di tool Ibnu |
| Pagination cursor di `search_products` | Ibnu | Selesai di lokal |
| [Tool SQL khusus SELECT](#tool-sql) | Ibnu | Selesai di lokal, teruji dengan LLM sungguhan |
| [Langfuse di agent](#langfuse) | Ibnu | Selesai, teruji dengan akun Langfuse |
| Uji otomatis lewat MCP client | Masing-masing | Selesai untuk bagian Ibnu, bisa diarahkan ke cloud |

## Menyiapkan database

Database `data/olist.db` (76 MB) sudah ikut di repo. Cukup pasang dependensi, lalu jalankan pengujian untuk memastikan semuanya utuh. Butuh Python 3.11+ dan Poetry.

```bash
poetry install
poetry run pytest
```

**Membuat ulang dari data mentah (opsional).** Unduh zip dataset Olist dari [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), tidak perlu diekstrak, lalu:

```bash
poetry run python scripts/build_database.py "path/ke/file-olist.zip"
poetry run python scripts/check_data.py
```

Perintah pertama menjalankan preprocessing lalu menimpa `data/olist.db`, kedua menulis hasil pemeriksaannya ke `docs/temuan-data.md`.

## Menjalankan server

Terminal pertama, biarkan menyala:

```bash
poetry run python src/olist_mcp_server/mcp_server.py
```

Server siap di `http://127.0.0.1:8000/mcp`. Port lain bisa dipilih lewat environment variable `PORT`. Terminal kedua, hubungi server sebagai client:

```bash
poetry run python scripts/check_server.py
```

Hasilnya daftar tool, resource, dan prompt yang tersedia, serta isi skema database. Alamat lain, misalnya server di cloud, ditulis di belakang perintah itu.

Untuk mencoba satu tool, pakai MCP Inspector (butuh Node.js):

```bash
npx @modelcontextprotocol/inspector --cli http://127.0.0.1:8000/mcp --transport http --method tools/call --tool-name search_products --tool-arg category=health_beauty --tool-arg max_price=100
```

Pengujian yang sama bisa diarahkan ke server di cloud dengan mengisi `MCP_URL` sebelum menjalankan `poetry run pytest`. Kalau kosong, server lokal dinyalakan otomatis.

## Menjalankan agent

Agent membutuhkan kunci dari [OpenRouter](https://openrouter.ai/keys). Pasang batas biaya di kunci itu, misalnya 1 dolar.

1. Salin `.env.example` menjadi `.env`, lalu isi `OPENROUTER_API_KEY`. File `.env` tidak ikut ke GitHub.
2. Nyalakan server di terminal pertama.
3. Tanya lewat terminal kedua:

```bash
poetry run python client/agent.py "Produk kecantikan apa yang paling laris di bawah 100 real?"
```

Yang tampil adalah tool yang dipanggil beserta argumennya, lalu jawabannya. Untuk memakai server di cloud, ganti `MCP_URL` di `.env`.

Pilihan tool dan jawaban LLM diuji dengan sebelas pertanyaan yang jawabannya sudah diketahui:

```bash
poetry run python scripts/check_agent.py
```

Hasil 30 Desember 2026 di server lokal: 11 dari 11 lolos, tiga kali berturut-turut. Jawaban LLM bisa berubah, jadi ulangi setiap kali prompt, model, atau tool diganti.

## Dari data mentah ke database

```
CSV asli → analisis → preprocessing → SQLite → pemeriksaan dengan SQL
```

**1. Analisis.** [Notebook analisis](notebooks/01-analisis-data.ipynb) memeriksa nilai kosong, sebaran harga, kategori, waktu, ulasan, dan kualitas tulisan. Yang paling berpengaruh ke rancangan tool:

| Temuan | Artinya untuk tool |
|---|---|
| Separuh barang di bawah 75 real, termahal 6.735 | Rentang harga menjadi parameter pencarian |
| 10 dari 73 kategori menguasai 64% penjualan | Jumlah hasil pencarian dibatasi |
| 58% penjual menjual paling banyak 10 barang | Peringkat penjual memakai batas minimum penjualan |
| Data hanya padat Januari 2017 sampai Agustus 2018 | Periode di luar itu dijawab "data tidak tersedia" |
| Skor ulasan 4,29 kalau tepat waktu, 2,27 kalau terlambat | Detail order menampilkan tanggal terima dan tanggal perkiraan |

**2. Preprocessing.** [preprocessing.py](scripts/preprocessing.py) membetulkan kesalahan tulis yang jawabannya pasti:

| Langkah | Contoh | Yang berubah |
|---|---|---|
| Spasi dan baris baru di ulasan dirapikan | `"bom   produto "` → `"bom produto"` | 11.493 komentar, 1.998 judul |
| Kota penjual dibetulkan lewat kode pos | `sao paluo` → `sao paulo` | 83 penjual |
| Terjemahan kategori yang salah eja dibetulkan | `home_confort` → `home_comfort` | 5 kategori |
| Terjemahan yang belum ada ditambahkan | `pc_gamer` | 2 kategori |
| Nama kolom yang salah ketik dibetulkan | `lenght` → `length` | 2 kolom |

**3. Pemeriksaan.** Yang jawabannya tidak pasti dibiarkan, dicatat oleh [check_data.py](scripts/check_data.py), dan ditangani sebagai edge case di MCP server.

## Database

Delapan tabel, satu per file CSV, dihubungkan lewat ID. Rincian kolom ada di [schema.sql](scripts/schema.sql).

```mermaid
erDiagram
    customers ||--|| orders : customer_id
    orders ||--o{ order_items : order_id
    orders ||--o{ payments : order_id
    orders ||--o{ reviews : order_id
    products ||--|{ order_items : product_id
    sellers ||--|{ order_items : seller_id
    category_translation |o--|{ products : product_category_name
```

### Keputusan data

| Keputusan | Alasan |
|---|---|
| Tidak ada baris yang dihapus dan tidak ada nilai kosong yang diisi tebakan | Pengguna mencari data, bukan melatih model. Tebakan akan menjadi jawaban yang salah |
| `geolocation` tidak disimpan | Hanya dipakai untuk membetulkan kota penjual. Kalau ikut disimpan, database melewati batas 100 MB per file di GitHub |
| Kode pos disimpan sebagai teks | Hampir seperempat kode pos pelanggan diawali angka 0, yang hilang kalau disimpan sebagai angka |
| Nilai kosong disimpan sebagai `NULL` | "Tidak ada data" harus bisa dibedakan dari angka 0 atau teks kosong |
| Tanda baca, huruf besar, dan stopword di ulasan dipertahankan | Ulasan dibaca orang. Menghapusnya merusak kalimat |

## Server

| Keputusan | Alasan |
|---|---|
| `mcp` versi 1, bukan 2 | `langchain-mcp-adapters`, yang dipakai agent, belum mendukung versi 2 |
| Database dibuka baca-saja | SQLite menolak semua perubahan isi database, apa pun isi query-nya |
| Nilai dari pengguna lewat parameter query | Tidak pernah dibaca sebagai perintah SQL |
| Mode stateless | Di cloud, permintaan bisa jatuh ke instance server yang berbeda. Tanpa mode ini hasilnya "Session not found" |
| Skema dibaca langsung dari database | Resource selalu sama dengan isi database yang sebenarnya |
| Setiap tool punya output schema, di [schemas.py](src/olist_mcp_server/schemas.py) | Client tahu bentuk jawabannya sebelum memanggil, dan server menolak jawaban yang bentuknya salah |
| Setiap tool diberi label `readOnlyHint` | Client bisa membedakan tool yang hanya membaca dari yang mengubah data |

**Batas label `readOnlyHint`.** Label itu hanya keterangan dari server, bukan pengaman. Tool yang menghapus data pun bisa diberi label yang sama. Yang benar-benar mencegah perubahan adalah koneksi baca-saja.

### Tool

| Nama | Input | Output | Tabel sumber |
|---|---|---|---|
| `search_products` | `category`, `min_price`, `max_price`, `limit`, `cursor` (semua opsional) | Jumlah produk yang cocok, lalu daftar produk dari yang paling laris: ID, kategori, unit dipesan, harga terendah dan tertinggi. `next_cursor` untuk halaman berikutnya | `products`, `order_items`, `category_translation` |
| `get_product_detail` | `product_id` | Kategori, ukuran, berat, harga terendah, median, dan tertinggi, unit dipesan, jumlah penjual | `products`, `order_items`, `category_translation` |
| `get_order_detail` | `order_id` | Status, tanggal, terlambat atau tidak, kota pelanggan, barang, pembayaran, dan totalnya | `orders`, `customers`, `order_items`, `products`, `category_translation`, `payments` |
| `run_sql_query` | `sql` | Nama kolom dan paling banyak 50 baris | Semua tabel |

| Keputusan | Alasan |
|---|---|
| Pencarian memakai kategori dan harga | Olist tidak punya nama produk |
| Kategori boleh Inggris atau Portugis. Kalau tidak ada, pesannya memuat semua pilihan | Agent bisa langsung memperbaiki panggilannya |
| Produk cocok kalau pernah terjual di rentang harga yang diminta | Satu produk bisa terjual dengan beberapa harga |
| Setiap jawaban punya `notes`, kosong kalau datanya wajar | Agent tahu kapan datanya hilang atau bertentangan |
| Hasil paling banyak 50, disertai jumlah semua yang cocok | Satu kategori bisa berisi 3.029 produk |
| Halaman berikutnya dibuka dengan cursor, bukan nomor halaman | Cursor menandai produk terakhir dan saringannya. Agent cukup menyalinnya, dan cursor dari pencarian lain ditolak |
| Barang dan pembayaran diambil terpisah | Kalau digabung, order dengan 2 barang dan 2 pembayaran terhitung dobel |

**Menambah tool.** Tulis di file milik masing-masing: `tools_products_orders.py` (Ibnu) atau `tools_sellers_reviews.py` (Bonny). Prompt di `prompts.py` (Bonny).

```python
from olist_mcp_server.app import BACA_SAJA, mcp
from olist_mcp_server.database import query
from olist_mcp_server.schemas import NamaHasil

@mcp.tool(annotations=BACA_SAJA)
def nama_tool(parameter: str) -> NamaHasil:
    """Penjelasan singkat: kapan tool ini dipakai dan apa hasilnya."""
    return NamaHasil(baris=query("SELECT ... WHERE kolom = ?", (parameter,)), notes=[])
```

- Tulis bentuk hasilnya di `schemas.py`, mengikuti contoh `ProductSearch`.
- Untuk parameter berupa ID, pakai `rapikan_id` dan `id_tidak_ditemukan` dari `validation.py`.

### Tool SQL

`run_sql_query` menjawab hitungan yang tidak ada di tool lain, misalnya jumlah order per bulan. SQL-nya ditulis LLM, jadi diperlakukan sebagai input yang tidak dipercaya. Semua pengaman ada di [tools_sql.py](src/olist_mcp_server/tools_sql.py):

| Pengaman | Mencegah | Kalau tidak ada |
|---|---|---|
| Database baca-saja | Data dihapus atau diubah | `DELETE` dijalankan |
| Daftar izin SQLite: hanya SELECT, membaca kolom, dan fungsi | Perintah selain membaca, termasuk yang disisipkan di belakang `WITH` | `ATTACH` dan `VACUUM INTO` tetap bisa menulis file baru ke server, walaupun database baca-saja |
| Satu perintah per panggilan | Perintah kedua yang menumpang di belakang `SELECT` | `SELECT 1; DROP TABLE orders` dijalankan |
| Paling banyak 50 baris dan 30.000 huruf | Jawaban yang memenuhi konteks LLM | Satu query mengirim 99.441 baris |
| Paling lama 5 detik, di thread terpisah | Query tanpa akhir | Semua permintaan lain ikut menunggu |
| Memori paling banyak 100 MB | Query yang menghabiskan memori server | Satu query menulis 944 MB file sementara dalam 5 detik |

SQL yang ditolak dijawab dengan sebabnya. Kalau nama tabel atau kolomnya salah, pesannya memuat daftar yang benar, sehingga agent bisa memperbaiki SQL-nya.

**Yang tidak bisa dicegah server:** SQL yang benar tulisannya tetapi salah hitungannya. Contohnya, total pembayaran pelanggan di negara bagian RJ adalah 2.144.379,69 real, tetapi menjadi 2.769.347,44 kalau `payments` digabung langsung dengan `order_items`. Karena itu cara menghitungnya ditulis di penjelasan tool, dan kasus ini masuk pertanyaan uji agent.

## Agent

Satu file, [agent.py](client/agent.py), dengan agent siap pakai dari LangChain. Tanpa memori: setiap pertanyaan berdiri sendiri.

Alur dari pertanyaan sampai database:

1. Agent mengambil daftar tool dan resource skema database dari MCP server.
2. Pertanyaan, daftar tool, dan skema itu dikirim ke LLM. LLM memilih tool dan mengisi argumennya.
3. Agent memanggil tool lewat MCP. Server memeriksa argumennya, lalu menjalankan query ke SQLite.
4. Hasilnya, atau pesan penolakannya, dikembalikan ke LLM.
5. LLM memanggil tool lain kalau perlu, lalu menulis jawaban.

| Keputusan | Alasan |
|---|---|
| DeepSeek V4.1 Flash lewat OpenRouter | Murah dan bisa memanggil tool. Model lain cukup diganti di `MODEL` |
| Pesan penolakan tool diteruskan ke LLM | LLM bisa memperbaiki panggilannya sendiri |
| Paling banyak 8 panggilan tool, lalu agent diminta menjawab | Bawaan `create_agent` membolehkan 9.999 langkah, dan setiap langkah berbiaya |
| `temperature` 0,3 | Jawaban data harus konsisten |
| Skema database ikut di system prompt | LLM membutuhkannya untuk menulis SQL. Isinya hanya 3.700 huruf |
| Paket agent dipisah di grup `agent` | Server tidak membutuhkannya. Di image Docker cukup `poetry install --only main` |

**Untuk Streamlit.** Simpan filenya di `client/`, lalu panggil satu fungsi:

```python
from agent import tanya

hasil = tanya("Produk terlaris apa?")
hasil["jawaban"]  # teks jawaban
hasil["tools"]    # [{"nama": "search_products", "argumen": {"limit": 1}, "ditolak": False}]
```

`tanya` memberi `ConnectionError` kalau server tidak bisa dihubungi, dan `RuntimeError` kalau kunci API belum diisi. Isi pesannya bisa langsung ditampilkan.

### Langfuse

Langfuse mencatat setiap langkah agent: pertanyaan, tool yang dipanggil beserta argumennya, durasi, status, dan jumlah token. Panggilan yang ditolak server ditandai `ERROR`.

Cara memakainya: buat kunci di [Langfuse](https://us.cloud.langfuse.com) (Settings → API Keys), lalu isi `LANGFUSE_PUBLIC_KEY` dan `LANGFUSE_SECRET_KEY` di `.env`. Setiap pertanyaan muncul di menu Tracing dengan nama `asisten-olist`.

Langfuse bersifat opsional. Kalau kuncinya kosong, tidak ada yang dicatat. Kalau kuncinya salah atau layanannya mati, agent tetap menjawab.

## Edge case

Setiap masalah dibuktikan dulu di server yang belum menanganinya, baru ditangani, lalu diuji ulang. Hasilnya: 2 dari 17 lolos sebelum ditangani, 17 dari 17 sesudahnya. Jawaban server sebelum dan sesudahnya ada di [laporan pengujian](#laporan-pengujian).

Cara menanganinya mengikuti satu aturan:

| Keadaan | Tindakan | Kasus |
|---|---|---|
| Inputnya berantakan, tetapi maksudnya pasti | Dirapikan, lalu dijawab | I3, I4 |
| Inputnya salah | Ditolak, pesannya menyebut apa yang salah | I1, I2, I5, I6, I7, H3 |
| Inputnya benar, datanya kosong atau aneh | Dijawab, dengan penjelasan di `notes` | H1, H4, D1–D4 |
| Bisa dicegah lewat rancangan query | Query dibuat aman sejak awal | H2, D5 |
| Jawabannya terlalu besar | Dipotong, dengan penjelasan di `notes` | H5 |

### Menjalankan pengujian

Server harus sudah menyala. Tanpa alamat, yang diuji server lokal:

```bash
poetry run python scripts/check_edge_cases.py
poetry run python scripts/check_edge_cases.py https://alamat-server-di-cloud/mcp
```

Tambahkan nama file di belakang alamat, misalnya `docs/edge-case/cloud.md`, untuk menyimpan jawaban server sebagai bukti. Kasus yang sama juga dijalankan oleh `poetry run pytest`.

### Laporan pengujian

Diuji di server lokal, 23 Desember 2026. Pengujian di URL cloud menyusul setelah deploy.

| ID | Area | Edge Case | Tool | Input Uji | Hasil yang Diharapkan | Hasil Aktual dan Bukti | Status |
|---|---|---|---|---|---|---|---|
| I1 | Input | Nama parameter yang tidak dikenal. Olist tidak punya nama produk, jadi agent bisa mengarang `keyword` | `search_products` | `keyword="laptop"` | Ditolak, menyebut `keyword` | Sebelum: 32.951 produk, teratas perabot rumah. Sesudah: `keyword: Extra inputs are not permitted` | Lolos (lokal) |
| I2 | Input | Harga minimum lebih besar dari maksimum | `search_products` | `min_price=200, max_price=50` | Ditolak, menyebut kedua parameter | Sebelum: 0 produk. Sesudah: `min_price (200.0) lebih besar dari max_price (50.0)` | Lolos (lokal) |
| I3 | Input | Kategori diisi teks kosong | `search_products` | `category="", limit=1` | Dianggap tanpa kategori | Sebelum: ditolak. Sesudah: `total_found: 32951` | Lolos (lokal) |
| I4 | Input | ID berisi spasi dan huruf besar | `get_product_detail` | `product_id=" 53B36DF6…6772E08 "` | Produk tetap ditemukan | Sebelum: tidak ditemukan. Sesudah: detail produk tampil | Lolos (lokal) |
| I5 | Input | Kategori berisi 20.000 huruf | `search_products` | `category="aaa…"` | Ditolak, pesan di bawah 1.000 huruf | Sebelum: pesan 21.403 huruf. Sesudah: `String should have at most 100 characters` | Lolos (lokal) |
| I6 | Input | Cursor dipakai dengan kategori yang berbeda | `search_products` | `category="health_beauty"`, `cursor` dari pencarian semua kategori | Ditolak, menyebut bahwa saringannya berbeda | Sebelum: 10 produk terlaris terlewat tanpa peringatan. Sesudah: `cursor ini berasal dari pencarian dengan category, min_price, atau max_price yang berbeda` | Lolos (lokal) |
| I7 | Input | SQL menyebut kolom yang tidak ada. Agent wajar menebak `product_name` | `run_sql_query` | `SELECT product_name FROM products LIMIT 5` | Ditolak, memuat nama tabel dan kolom yang ada | Sebelum: hanya `no such column`. Sesudah: `Tabel dan kolom yang ada: …` | Lolos (lokal) |
| H1 | Hasil | Tidak ada produk di rentang harga itu | `search_products` | `category="flowers", min_price=1000` | 0 produk, disertai rentang harga yang tersedia | Sebelum: hanya angka 0. Sesudah: `Harga di kategori ini: 15.6 sampai 65.9 BRL` | Lolos (lokal) |
| H2 | Hasil | Produk yang cocok sangat banyak | `search_products` | `category="cama_mesa_banho", limit=50` | Paling banyak 50, jumlah seluruhnya disebut | Dicegah sejak awal: 50 produk, `total_found: 3029`. Tanpa batas, jawabannya 546.363 huruf | Lolos (lokal) |
| H3 | Hasil | ID yang dikirim milik tabel lain. Semua ID Olist berbentuk sama | `get_order_detail` | `order_id` diisi sebuah `product_id` | Ditolak, menyebut bahwa itu `product_id` | Sebelum: order tidak ditemukan. Sesudah: `adalah product_id, bukan order_id` | Lolos (lokal) |
| H4 | Hasil | Order tanpa data barang (775 order) | `get_order_detail` | `order_id="00a500bc…3bed4b"` | Order tampil, total barang `null`, ada catatan | Sebelum: daftar kosong tanpa penjelasan. Sesudah: `Data barang order ini tidak tercatat` | Lolos (lokal) |
| H5 | Hasil | Hasil SQL berisi puluhan ribu baris | `run_sql_query` | `SELECT order_id FROM orders` | Paling banyak 50 baris, ada catatan bahwa hasilnya dipotong | Sebelum: 99.441 baris. Sesudah: 50 baris, `Hasilnya dipotong di 50 baris` | Lolos (lokal) |
| D1 | Data | Order `delivered` tanpa tanggal terima (8 order) | `get_order_detail` | `order_id="2d1e2d5b…28c15f"` | `delivered_late` `null`, ada catatan | Sebelum: `null` tanpa penjelasan. Sesudah: `tanggal terima tidak tercatat` | Lolos (lokal) |
| D2 | Data | Order `canceled` yang punya tanggal terima (6 order) | `get_order_detail` | `order_id="2c45c33d…c11c30"` | Data apa adanya, ada catatan bahwa keduanya bertentangan | Sebelum: tampak sampai tepat waktu. Sesudah: `Status canceled, tetapi ada tanggal terima` | Lolos (lokal) |
| D3 | Data | Urutan tanggal yang mustahil (189 order) | `get_order_detail` | `order_id="7c48bb55…db37bc"` | Data apa adanya, ada catatan bahwa urutannya salah | Sebelum: dibeli Juli 2018 dan dikirim Januari 2018, tanpa penjelasan. Sesudah: `shipped_at lebih awal daripada purchased_at` | Lolos (lokal) |
| D4 | Data | Produk dengan berat 0 gram (4 produk) | `get_product_detail` | `product_id="8038040e…5b69ab"` | Berat `null`, ada catatan | Sebelum: `weight_g: 0`. Sesudah: `null`, `Beratnya tercatat 0 gram. Itu salah catat` | Lolos (lokal) |
| D5 | Data | Order dengan 2 barang dan 2 pembayaran | `get_order_detail` | `order_id="4b302339…6326f2"` | Dibayar 461,72 | Dicegah sejak awal: `paid_total: 461.72`. Kalau kedua tabel digabung: 923,44 | Lolos (lokal) |

**Menambah edge case.** Tambahkan ke `DAFTAR` di [edge_cases.py](scripts/edge_cases.py), jalankan pengujiannya sampai terbukti gagal, baru tulis penanganannya. Kasus yang tidak bisa ditulis sebagai satu panggilan tool, misalnya server yang baru menyala, ditulis sebagai pengujian pytest biasa.

## Struktur folder

```
data/olist.db                Database SQLite, siap pakai
docs/                        Hasil skrip pemeriksaan (tidak ikut di repo)
notebooks/                   Analisis data mentah
scripts/schema.sql           Definisi tabel dan relasinya
scripts/preprocessing.py     Langkah pembersihan data
scripts/build_database.py    CSV → preprocessing → SQLite
scripts/check_data.py        Pemeriksaan data dengan SQL
scripts/check_server.py      Client sederhana untuk memeriksa server
scripts/edge_cases.py        Daftar edge case: input uji dan hasil yang diharapkan
scripts/check_edge_cases.py  Menguji edge case ke server lokal atau cloud
scripts/check_agent.py       Menguji agent dengan LLM sungguhan
client/agent.py              Agent LangChain
.env.example                 Contoh isi .env
src/olist_mcp_server/
  mcp_server.py              Titik masuk: menjalankan server
  app.py                     Objek server dan pengaturannya
  database.py                Akses database baca-saja
  validation.py              Pemeriksaan ID
  schemas.py                 Bentuk jawaban setiap tool
  resources.py               Resource skema database
  tools_products_orders.py   Tool 1–3
  tools_sellers_reviews.py   Tool 4–5
  tools_sql.py               Tool SQL khusus SELECT
  prompts.py                 Prompt template
tests/                       Pengujian data, server, dan alur agent
```

## Sumber data

Brazilian E-Commerce Public Dataset by Olist, [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce).
