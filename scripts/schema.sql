-- Skema database Olist: 8 tabel, satu tabel per file CSV.
-- Kunci (PRIMARY KEY, REFERENCES) menunjukkan cara menghubungkan tabel lewat ID.
-- Tanggal disimpan sebagai teks 'YYYY-MM-DD HH:MM:SS', jadi tetap bisa diurutkan dan dibandingkan.
-- WITHOUT ROWID: kunci teks tidak disimpan dua kali, ukuran file turun dari 103 MB ke 76 MB.

CREATE TABLE customers (
    customer_id              TEXT PRIMARY KEY,   -- berbeda di setiap order
    customer_unique_id       TEXT NOT NULL,      -- penanda orang yang sama
    customer_zip_code_prefix TEXT NOT NULL,      -- teks, karena bisa diawali angka 0
    customer_city            TEXT NOT NULL,
    customer_state           TEXT NOT NULL
) WITHOUT ROWID;

CREATE TABLE sellers (
    seller_id              TEXT PRIMARY KEY,
    seller_zip_code_prefix TEXT NOT NULL,
    seller_city            TEXT NOT NULL,
    seller_state           TEXT NOT NULL
) WITHOUT ROWID;

CREATE TABLE category_translation (
    product_category_name         TEXT PRIMARY KEY,
    product_category_name_english TEXT NOT NULL
) WITHOUT ROWID;

CREATE TABLE products (
    product_id                 TEXT PRIMARY KEY,
    product_category_name      TEXT REFERENCES category_translation (product_category_name),
    product_name_length        INTEGER,
    product_description_length INTEGER,
    product_photos_qty         INTEGER,
    product_weight_g           INTEGER,
    product_length_cm          INTEGER,
    product_height_cm          INTEGER,
    product_width_cm           INTEGER
) WITHOUT ROWID;

CREATE TABLE orders (
    order_id                      TEXT PRIMARY KEY,
    customer_id                   TEXT NOT NULL REFERENCES customers (customer_id),
    order_status                  TEXT NOT NULL,
    order_purchase_timestamp      TEXT NOT NULL,
    order_approved_at             TEXT,
    order_delivered_carrier_date  TEXT,
    order_delivered_customer_date TEXT,
    order_estimated_delivery_date TEXT NOT NULL
) WITHOUT ROWID;

CREATE TABLE order_items (
    order_id            TEXT    NOT NULL REFERENCES orders (order_id),
    order_item_id       INTEGER NOT NULL,        -- nomor urut barang di dalam order
    product_id          TEXT    NOT NULL REFERENCES products (product_id),
    seller_id           TEXT    NOT NULL REFERENCES sellers (seller_id),
    shipping_limit_date TEXT    NOT NULL,
    price               REAL    NOT NULL,
    freight_value       REAL    NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
) WITHOUT ROWID;

CREATE TABLE payments (
    order_id             TEXT    NOT NULL REFERENCES orders (order_id),
    payment_sequential   INTEGER NOT NULL,
    payment_type         TEXT    NOT NULL,
    payment_installments INTEGER NOT NULL,
    payment_value        REAL    NOT NULL,
    PRIMARY KEY (order_id, payment_sequential)
) WITHOUT ROWID;

-- review_id saja tidak unik, jadi kuncinya gabungan order_id dan review_id.
CREATE TABLE reviews (
    review_id               TEXT    NOT NULL,
    order_id                TEXT    NOT NULL REFERENCES orders (order_id),
    review_score            INTEGER NOT NULL,
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_date    TEXT    NOT NULL,
    review_answer_timestamp TEXT    NOT NULL,
    PRIMARY KEY (order_id, review_id)
) WITHOUT ROWID;

-- Mempercepat pencarian produk. Harga ikut disimpan di indeks, jadi mencari di semua kategori
-- turun dari sekitar 2 detik menjadi kurang dari setengah detik.
CREATE INDEX idx_order_items_product ON order_items (product_id, price);
