# RetailPulse Data Dictionary (`clean` Schema)

All tables live in the `clean` PostgreSQL schema with primary keys, foreign keys, and indexes defined in [clean_tables.sql](../sql/clean_tables.sql).

## 1. `clean.orders`
Grain: 1 row per `order_id`.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `order_id` | TEXT (PK) | No | Unique order identifier |
| `customer_id` | TEXT (FK) | No | Order-level customer key (`clean.customers.customer_id`) |
| `order_status` | TEXT | No | Order lifecycle status (`delivered`, `shipped`, `canceled`, etc.) |
| `order_purchase_timestamp` | TIMESTAMP | No | When the order was placed |
| `order_approved_at` | TIMESTAMP | Yes | Payment approval timestamp (NULL for unapproved/canceled orders) |
| `order_delivered_carrier_date` | TIMESTAMP | Yes | Carrier handoff timestamp |
| `order_delivered_customer_date` | TIMESTAMP | Yes | Actual customer delivery timestamp |
| `order_estimated_delivery_date` | TIMESTAMP | No | Promised delivery date shown at checkout |

## 2. `clean.customers`
Grain: 1 row per `customer_id` (an order-level surrogate key in Olist).

| Column | Type | Nullable | Description |
|---|---|---|---|
| `customer_id` | TEXT (PK) | No | Order-level customer key |
| `customer_unique_id` | TEXT | No | True person/account identifier across repeat orders |
| `customer_zip_code_prefix` | INTEGER | No | 5-digit Brazilian CEP prefix |
| `customer_city` | TEXT | No | Lowercased, trimmed city name |
| `customer_state` | TEXT | No | 2-letter uppercase Brazilian state code |

> **Important:** Always aggregate customer metrics (RFM, repeat rate, churn) on `customer_unique_id`, never `customer_id`, because Olist generates a new `customer_id` for every order.

## 3. `clean.order_items`
Grain: 1 row per `(order_id, order_item_id)` line item.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `order_id` | TEXT (PK, FK) | No | Order identifier (`clean.orders.order_id`) |
| `order_item_id` | INTEGER (PK) | No | Line-item sequence number within the order (1, 2, ...) |
| `product_id` | TEXT (FK) | No | Product identifier (`clean.products.product_id`) |
| `seller_id` | TEXT (FK) | No | Seller identifier (`clean.sellers.seller_id`) |
| `shipping_limit_date` | TIMESTAMP | No | Seller's deadline to hand off item to carrier |
| `price` | DOUBLE PRECISION | No | Item price in BRL (> 0) |
| `freight_value` | DOUBLE PRECISION | No | Shipping cost for the item in BRL (>= 0) |

## 4. `clean.payments`
Grain: 1 row per `(order_id, payment_sequential)` payment attempt.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `order_id` | TEXT (PK, FK) | No | Order identifier (`clean.orders.order_id`) |
| `payment_sequential` | INTEGER (PK) | No | Sequence of payment method used for the order |
| `payment_type` | TEXT | No | `credit_card`, `boleto`, `voucher`, `debit_card` |
| `payment_installments` | INTEGER | Yes | Number of installments (NULL where raw value was 0) |
| `payment_value` | DOUBLE PRECISION | No | Payment amount in BRL (> 0) |

## 5. `clean.reviews`
Grain: 1 row per `(review_id, order_id)`.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `review_id` | TEXT (PK) | No | Survey response ID (can span multiple orders) |
| `order_id` | TEXT (PK, FK) | No | Order identifier (`clean.orders.order_id`) |
| `review_score` | INTEGER | No | Customer rating from 1 to 5 |
| `review_comment_title` | TEXT | Yes | Optional review title |
| `review_comment_message` | TEXT | Yes | Optional review text |
| `review_creation_date` | DATE | Yes | Date the satisfaction survey was sent |
| `review_answer_timestamp` | TIMESTAMP | Yes | Timestamp when the customer submitted the review |

## 6. `clean.products`
Grain: 1 row per `product_id`.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `product_id` | TEXT (PK) | No | Unique product identifier |
| `product_category_name` | TEXT | Yes | Portuguese category name (NULL for 610 products) |
| `product_category_name_english` | TEXT | Yes | English category name from `category_translation` |
| `product_name_length` | INTEGER | Yes | Character count of product name |
| `product_description_length` | INTEGER | Yes | Character count of product description |
| `product_photos_qty` | INTEGER | Yes | Number of product photos |
| `product_weight_g` | DOUBLE PRECISION | Yes | Weight in grams (NULL where <= 0) |
| `product_length_cm` | DOUBLE PRECISION | Yes | Length in cm |
| `product_height_cm` | DOUBLE PRECISION | Yes | Height in cm |
| `product_width_cm` | DOUBLE PRECISION | Yes | Width in cm |

## 7. `clean.sellers`
Grain: 1 row per `seller_id`.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `seller_id` | TEXT (PK) | No | Unique seller identifier |
| `seller_zip_code_prefix` | INTEGER | No | 5-digit CEP prefix |
| `seller_city` | TEXT | No | Lowercased, trimmed city name |
| `seller_state` | TEXT | No | 2-letter uppercase Brazilian state code |

## 8. `clean.geolocation`
Grain: 1 row per unique `(geolocation_zip_code_prefix, geolocation_lat, geolocation_lng, geolocation_city, geolocation_state)`.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `geolocation_zip_code_prefix` | INTEGER (PK) | No | 5-digit CEP prefix |
| `geolocation_lat` | DOUBLE PRECISION (PK) | No | Latitude |
| `geolocation_lng` | DOUBLE PRECISION (PK) | No | Longitude |
| `geolocation_city` | TEXT (PK) | No | Lowercased, trimmed city name |
| `geolocation_state` | TEXT (PK) | No | 2-letter uppercase Brazilian state code |

## 9. `clean.category_translation`
Grain: 1 row per `product_category_name`.

| Column | Type | Nullable | Description |
|---|---|---|---|
| `product_category_name` | TEXT (PK) | No | Portuguese category name |
| `product_category_name_english` | TEXT | No | English category name |
