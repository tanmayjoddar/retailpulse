-- Clean schema tables: typed, deduplicated, PK/FK enforced.
-- Executed by load.py before inserting data/processed/*.csv.
-- Order matters: parents before children.

CREATE TABLE IF NOT EXISTS clean.category_translation (
    product_category_name          TEXT PRIMARY KEY,
    product_category_name_english  TEXT NOT NULL
);

-- Grain: one geographic point per (zip, lat, lng, city, state).
-- PK matches the dedup rule used in clean.py (full-row duplicates removed).
CREATE TABLE IF NOT EXISTS clean.geolocation (
    geolocation_zip_code_prefix  INTEGER      NOT NULL,
    geolocation_lat              DOUBLE PRECISION NOT NULL,
    geolocation_lng              DOUBLE PRECISION NOT NULL,
    geolocation_city             TEXT,
    geolocation_state            TEXT,
    PRIMARY KEY (geolocation_zip_code_prefix, geolocation_lat, geolocation_lng,
                 geolocation_city, geolocation_state)
);

CREATE TABLE IF NOT EXISTS clean.products (
    product_id                    TEXT PRIMARY KEY,
    product_category_name         TEXT,                 -- NULL for 610 products
    product_category_name_english TEXT,                 -- NULL if category missing or untranslated
    product_name_length           INTEGER,
    product_description_length    INTEGER,
    product_photos_qty            INTEGER,
    product_weight_g              DOUBLE PRECISION,     -- NULL where 0 or missing
    product_length_cm             DOUBLE PRECISION,
    product_height_cm             DOUBLE PRECISION,
    product_width_cm              DOUBLE PRECISION
);
CREATE INDEX IF NOT EXISTS idx_products_category ON clean.products (product_category_name);

CREATE TABLE IF NOT EXISTS clean.sellers (
    seller_id                TEXT PRIMARY KEY,
    seller_zip_code_prefix   INTEGER NOT NULL,
    seller_city              TEXT    NOT NULL,
    seller_state             TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS clean.customers (
    customer_id                TEXT PRIMARY KEY,
    customer_unique_id         TEXT NOT NULL,          -- real customer grain (many orders -> one id)
    customer_zip_code_prefix   INTEGER NOT NULL,
    customer_city              TEXT NOT NULL,
    customer_state             TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_customers_unique_id ON clean.customers (customer_unique_id);

CREATE TABLE IF NOT EXISTS clean.orders (
    order_id                     TEXT PRIMARY KEY,
    customer_id                  TEXT NOT NULL REFERENCES clean.customers (customer_id),
    order_status                 TEXT NOT NULL,
    order_purchase_timestamp     TIMESTAMP NOT NULL,
    order_approved_at            TIMESTAMP,            -- NULL: process gaps (e.g. canceled)
    order_delivered_carrier_date TIMESTAMP,            -- NULL: not yet handed to carrier
    order_delivered_customer_date TIMESTAMP,           -- NULL: not yet delivered
    order_estimated_delivery_date TIMESTAMP NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_orders_customer_id   ON clean.orders (customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_purchase_ts   ON clean.orders (order_purchase_timestamp);
CREATE INDEX IF NOT EXISTS idx_orders_status        ON clean.orders (order_status);

-- Grain: one line item. (order_id, order_item_id) verified unique in the raw data;
-- repeated (order_id, product_id) pairs are multi-quantity lines, NOT duplicates.
CREATE TABLE IF NOT EXISTS clean.order_items (
    order_id             TEXT NOT NULL REFERENCES clean.orders (order_id),
    order_item_id        INTEGER NOT NULL,
    product_id           TEXT NOT NULL REFERENCES clean.products (product_id),
    seller_id            TEXT NOT NULL REFERENCES clean.sellers (seller_id),
    shipping_limit_date  TIMESTAMP NOT NULL,
    price                DOUBLE PRECISION NOT NULL,
    freight_value        DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);
CREATE INDEX IF NOT EXISTS idx_items_product_id ON clean.order_items (product_id);
CREATE INDEX IF NOT EXISTS idx_items_seller_id  ON clean.order_items (seller_id);

-- Grain: one payment attempt. Zero-value rows removed in clean.py.
CREATE TABLE IF NOT EXISTS clean.payments (
    order_id              TEXT NOT NULL REFERENCES clean.orders (order_id),
    payment_sequential    INTEGER NOT NULL,
    payment_type          TEXT NOT NULL,
    payment_installments  INTEGER,                     -- NULL where raw value was 0
    payment_value         DOUBLE PRECISION NOT NULL,
    PRIMARY KEY (order_id, payment_sequential)
);
CREATE INDEX IF NOT EXISTS idx_payments_type ON clean.payments (payment_type);

-- Grain: (review_id, order_id). review_id alone is NOT unique (789 ids span orders).
CREATE TABLE IF NOT EXISTS clean.reviews (
    review_id               TEXT NOT NULL,
    order_id                TEXT NOT NULL REFERENCES clean.orders (order_id),
    review_score            INTEGER NOT NULL CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_date    DATE,
    review_answer_timestamp TIMESTAMP,
    PRIMARY KEY (review_id, order_id)
);
CREATE INDEX IF NOT EXISTS idx_reviews_order_id ON clean.reviews (order_id);
