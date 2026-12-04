# RetailPulse — 25 Interview Questions & Honest Answers

### Data Engineering & Pipeline Design

**1. Why did you use three schemas (`raw`, `clean`, `analytics`) in Postgres?**
It separates concerns cleanly. `raw` is an immutable 1:1 landing zone with all `TEXT` columns so ingestion never fails on dirty types. `clean` enforces types, primary keys, foreign keys, and deduplication. `analytics` holds business views and ML outputs (`customer_segments`, `churn_predictions`) for BI tools, so Power BI never queries raw or messy tables directly.

**2. How did you make the ETL pipeline idempotent?**
`ingest.py` drops and recreates each `raw.*` table via `COPY`, and `load.py` runs `TRUNCATE TABLE ... CASCADE` inside a single transaction before `COPY`ing the cleaned CSVs into `clean.*`. Re-running the pipeline produces the exact same row counts with zero duplicates.

**3. Why did you use `COPY` instead of `pandas.to_sql(..., method="multi")`?**
`olist_geolocation_dataset.csv` has over 1 million rows. Streaming CSVs through `psycopg2`'s `copy_expert` loads 1M rows in ~6 seconds instead of several minutes with `INSERT` batches.

**4. Why did you keep `NULL`s in `order_delivered_customer_date` and `product_category_name` instead of dropping or imputing them?**
In `orders`, missing delivery timestamps are real business states (e.g., canceled or unshipped orders) — dropping them would bias cancellation analysis. In `products`, 610 products genuinely lack a category; inventing a fake label would corrupt category metrics, so we preserved `NULL` and used `COALESCE(..., 'uncategorized')` only in reporting views.

**5. What was the trickiest data quality issue you found in Olist?**
Two things: (1) `geolocation` had 261,831 exact duplicate rows; (2) `review_id` alone is not unique (814 review IDs span multiple orders), so `clean.reviews` uses a composite primary key `(review_id, order_id)`. Also `products` had typos (`product_name_lenght`).

**6. Why did you use `customer_unique_id` instead of `customer_id`?**
In Olist, `customer_id` is regenerated for every single order. If you group by `customer_id`, every customer appears to have `frequency = 1`, making repeat-rate, cohort retention, and RFM segmentation completely wrong.

---

### SQL & Business Analytics

**7. Why did you filter `order_status = 'delivered'` in your revenue and retention views?**
Canceled, unavailable, or created orders do not represent realized revenue or fulfilled customer experiences. Filtering to `delivered` prevents canceled orders from inflating GMV and keeps delivery-delay calculations valid.

**8. How did you calculate Month-over-Month (MoM) revenue growth in SQL?**
Using a CTE to aggregate monthly revenue, then `LAG(revenue_brl) OVER (ORDER BY order_month)` to fetch the prior month's revenue, and `NULLIF(..., 0)` to safely compute percentage change without division-by-zero errors.

**9. How did you build the cohort retention query?**
First CTE finds each `customer_unique_id`'s `MIN(order_month)` as their `cohort_month`. Second CTE computes `month_offset` in months between each subsequent order and `cohort_month`. Third CTE counts cohort sizes, and the final query divides active customers by `cohort_size`.

**10. What was your most actionable SQL finding?**
Delivery delay vs. review score: 90.5% of orders arrive early and average 4.30/5 stars, but once delivery is 4–7 days late, the average drops to 2.32 (61.3% 1–2 star reviews), and at 8+ days late it collapses to 1.73 (78.3% low scores).

**11. Why did you use `DENSE_RANK()` instead of `ROW_NUMBER()` for top customers by LTV?**
`DENSE_RANK()` handles ties fairly without skipping ranks, which is standard for business leaderboards.

---

### Customer Segmentation (RFM + K-Means)

**12. Why did you log-transform RFM features before K-Means?**
`monetary` and `recency_days` are heavily right-skewed (median order ~R\$105, max > R\$13k). K-Means uses Euclidean distance, which gets dominated by extreme outliers unless you compress the skew with `log1p` and standardize with `StandardScaler`.

**13. How did you choose `k = 4`?**
We evaluated `k = 2..6` using both Inertia (Elbow method) and Silhouette Score on a 10,000-customer sample. `k = 2` had the highest silhouette (0.71) only because it split the 3% repeat buyers from the 97% one-timers. `k = 4` sat right at the inertia elbow (82,894) with a solid 0.40 silhouette and yielded four distinct, actionable segments.

**14. How did Olist's 97% one-time buyer rate affect K-Means?**
Because `frequency = 1` for 97% of customers, Frequency acts almost like a binary flag (`1` vs `2+`). As a result, all 2,801 repeat buyers landed in one segment (*Repeat Loyalists*), while the remaining 97% separated along Recency and Monetary (*Recent Buyers*, *Dormant High-Spenders*, *Low-Value Dormant*).

---

### Churn Prediction & ML

**15. How did you define the churn/repeat target, and why?**
We picked a cutoff date of `2018-02-01` (16 months of history before) and a **90-day future window** `[2018-02-01, 2018-05-02)`. Rather than making `churn = 1` the positive class (where 99.3% churn), we flipped the target to `repeat_90d = 1` (the rare 0.68% who repeat-purchase within 90 days) so precision, recall, F1, and PR-AUC cannot be inflated by a majority-class baseline.

**16. How did you prevent data leakage?**
`build_churn_dataset()` filters `order_purchase_timestamp < '2018-02-01'` *before* computing any RFM, review, delivery delay, or category features, and `recency_days` is measured relative to the cutoff date (`2018-02-01`), not the end of the dataset.

**17. Why did you use a time-based train/test split instead of a random split?**
In production, models trained on past customers must generalize to newer cohorts. We sorted customers by `last_order_ts` and split at the 70th percentile (`2017-11-24`), giving 34,465 train rows (200 repeaters, 0.58%) and 14,772 test rows (136 repeaters, 0.92%). A random split would mix Black Friday and non-Black Friday cohorts across train and test.

**18. Why did you flip the target instead of reporting F1 on `churn = 1`?**
Because 99.3% of customers do not repeat within 90 days! A dumb baseline that predicts "everyone churns" gets **99.08% accuracy** on the test set (and would get ~0.99 F1 if `churn=1` were the positive class) while capturing zero repeat buyers. Flipping the target to `repeat_90d = 1` forces honest evaluation: the dumb baseline gets **0.00 F1**, **0.0092 PR-AUC**, and **0.5000 ROC-AUC**.

**19. How did you handle the 99.3% vs 0.7% class imbalance, and why not SMOTE?**
We used `class_weight='balanced'` in both Logistic Regression and Random Forest. We avoided SMOTE because synthesizing artificial minority points in high-dimensional one-hot encoded space (states + categories) often introduces noise when the positive class is under 1%.

**20. Your F1 on `repeat_90d = 1` is ~0.02–0.03 and ROC-AUC is ~0.62–0.64. Why is the signal weak, and is the model useful?**
Yes, the absolute signal is weak — and being honest about that is critical. With only transactional order history and 97% one-time buyers, we have no browsing, cart-abandonment, or email-open data. Still, on **top-decile lift**, targeting the top 10% scored customers captures **29 of 136 repeat buyers (21.3% vs 10.0% random = 2.13x lift)**, so it outperforms random CRM targeting even with thin data.

**21. What were the top drivers in the Random Forest?**
`tenure_days`, `recency_days`, `freight_share`, `frequency`, `monetary`, `avg_order_value`, `max_installments`, `avg_delivery_delay`, `total_items`, and `avg_review_score`.

**22. How did you deploy/persist the model?**
Saved the full `scikit-learn` `Pipeline` (including `ColumnTransformer` preprocessing) using `joblib` to `models/churn_model.joblib` so inference uses the exact same scaling and encoding, and wrote scored probabilities + risk tiers (`Low`, `Medium`, `High`) to `analytics.churn_predictions` in Postgres.

---

### Scaling & Architecture Alternatives

**23. What would break if this dataset grew from 100k rows to 100M rows?**
Loading 100M rows into a single Pandas DataFrame in `src/clean.py` would hit memory limits (OOM), and single-node Postgres queries on unpartitioned tables would slow down.

**24. How would you scale this to 100M+ rows using PySpark or Snowflake?**
I would keep the exact same 3-layer `raw -> clean -> analytics` pattern: land raw files in S3/GCS, run `clean.py` transformations in **PySpark** (writing Parquet/Delta tables) or **dbt** inside **Snowflake/BigQuery**, and partition fact tables by `order_month`.

**25. Why didn't you use Airflow or Kafka for this project?**
The Olist dataset is a static batch dataset (~100k orders). Adding Airflow or Kafka would be over-engineering with zero benefit. A clean, idempotent Python + Postgres + SQL pipeline is simpler to run, test, and explain.
