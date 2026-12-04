# RetailPulse Data Quality Report (Phase 2)

Generated directly from `src/clean.py` (`data/processed/cleaning_report.json`) after loading all 9 Olist CSVs into `raw` and validating into `clean`.

## Row Count Summary

| Table | Raw Rows | Clean Rows | Dropped | Notes |
|---|---:|---:|---:|---|
| `category_translation` | 71 | 71 | 0 | Clean |
| `products` | 32,951 | 32,951 | 0 | Renamed `lenght` typos; 4 non-positive weights set to NULL; 610 NULL categories preserved; 13 products had categories missing from translation |
| `geolocation` | 1,000,163 | 738,332 | 261,831 | Removed 261,831 exact duplicate coordinate rows |
| `sellers` | 3,095 | 3,095 | 0 | Standardized city/state casing |
| `customers` | 99,441 | 99,441 | 0 | Standardized city/state casing |
| `orders` | 99,441 | 99,441 | 0 | Preserved legitimate process NULLs: 160 `order_approved_at`, 1,783 `order_delivered_carrier_date`, 2,965 `order_delivered_customer_date` |
| `order_items` | 112,650 | 112,650 | 0 | Composite PK `(order_id, order_item_id)` verified unique |
| `payments` | 103,886 | 103,877 | 9 | Dropped 9 rows with `payment_value <= 0`; replaced 2 zero `payment_installments` with NULL |
| `reviews` | 99,224 | 99,224 | 0 | Composite PK `(review_id, order_id)` verified unique (814 `review_id`s span multiple orders) |

## Key Design Choices
1. **No fabricated categories:** 610 products have `NULL` category and 13 products have Portuguese categories not in `category_translation` (`pc_gamer`, `portateis_cozinha_e_preparadores_de_alimentos`). We kept them as `NULL` in `product_category_name_english` and use `COALESCE(..., 'uncategorized')` in reporting views.
2. **Process NULLs preserved:** Missing delivery timestamps in `clean.orders` correspond to canceled, unavailable, or in-transit orders — dropping them would bias order-status and cancellation metrics.
3. **Idempotency:** `ingest.py` replaces `raw.*` tables via `COPY`, and `load.py` truncates `clean.*` tables inside a single transaction before `COPY`, so re-running the pipeline produces identical row counts with zero duplicates.
