# RetailPulse — Customer Analytics for an E-commerce Business

End-to-end data engineering, SQL analytics, customer segmentation, and churn prediction portfolio project built on the **Olist Brazilian E-commerce Public Dataset** (99,441 orders, 93,358 unique delivered customers).

## Business Problem
An online marketplace needs to answer four questions:
1. How is the business performing (revenue, AOV, category & state mix, delivery reliability)?
2. Who are its most valuable customers?
3. Which customers are likely to churn?
4. What concrete actions should CRM and operations take to improve retention and revenue?

## Architecture
```text
data/raw/*.csv (9 Olist CSVs)
        │
        ▼  src/ingest.py (COPY as-is, all TEXT)
  [Postgres: raw.*]
        │
        ▼  src/clean.py (dedup, types, nulls, category translation)
data/processed/*.csv  ──►  src/load.py (TRUNCATE + COPY, PK/FK/indexes)
                                  │
                                  ▼
                           [Postgres: clean.*]
                                  │
        ┌─────────────────────────┼─────────────────────────┐
        ▼                         ▼                         ▼
sql/analytics_views.sql   notebooks/02_rfm...      notebooks/03_churn...
  (8 SQL views)           (K-Means k=4 -> DB)      (RF + LogReg -> DB + joblib)
        │                         │                         │
        └─────────────────────────┴─────────────────────────┘
                                  │
                                  ▼
                     [Postgres: analytics.*] ──► Power BI Desktop
```

## Setup & How to Run

1. **Start PostgreSQL (Docker Compose):**
   ```bash
   cp .env.example .env
   docker compose up -d
   ```
2. **Install Python dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Run the idempotent ETL pipeline (Phase 2):**
   ```bash
   python -m src.ingest
   python -m src.clean
   python -m src.load
   ```
4. **Create SQL analytics views (Phase 3):**
   Run [sql/analytics_views.sql](sql/analytics_views.sql) against Postgres (`retailpulse` database).
5. **Run notebooks (Phases 4–6):**
   - [notebooks/01_eda.ipynb](notebooks/01_eda.ipynb)
   - [notebooks/02_rfm_segmentation.ipynb](notebooks/02_rfm_segmentation.ipynb) (writes `analytics.customer_segments`)
   - [notebooks/03_churn_model.ipynb](notebooks/03_churn_model.ipynb) (writes `analytics.churn_predictions` & `models/churn_model.joblib`)
6. **Run tests:**
   ```bash
   pytest -v
   ```

## Key Results (Verified from Real Outputs)
- **Data quality:** Deduplicated 261,831 exact duplicate rows in `geolocation`, dropped 9 non-positive `payments` rows, preserved legitimate process NULLs in `orders`, and kept composite PKs intact.
- **Repeat rate:** **97.0%** of delivered customers (90,557) bought once; **3.0%** (2,801) bought 2+ times with nearly double the LTV (R\$308.53 vs R\$160.73).
- **Delivery impact:** Orders arriving early average **4.30/5** stars; orders **8+ days late** drop to **1.73/5** (78.3% 1–2 star reviews).
- **RFM Segmentation (`k=4`):** Identified *Repeat Loyalists* (2,801), *Recent Buyers* (16,083), *Dormant High-Spenders* (32,189, avg R\$295.71), and *Low-Value Dormant* (42,285, avg R\$68.19).
- **Repeat/Churn Model (Time-based split, cutoff `2018-02-01`, 90-day horizon):** Flipped target to the rare `repeat_90d = 1` class (0.68% base rate). Signal is weak due to one-time buyers and thin transactional data (Random Forest: **0.0187 precision, 0.2132 recall, 0.0344 F1, 0.0206 PR-AUC, 0.6354 ROC-AUC**; Logistic Regression: **0.0288 PR-AUC, 0.6207 ROC-AUC**), but top-decile targeting still delivers **2.13x lift** (capturing 29/136 test repeaters in the top 10%).

## Power BI Dashboard

### Page 1 — Sales Performance
![Sales Performance](dashboard/screenshots/page1_sales.png)

### Page 2 — Customer Health & Retention
![Customer Health & Retention](dashboard/screenshots/page2_customers.png)

### Page 3 — Repeat & Churn Risk
![Repeat & Churn Risk](dashboard/screenshots/page3_churn.png)

## Limitations & Future Work
- **One-time buyer bias:** 97% of Olist customers never repeat, which limits transactional-only churn ROC-AUC (~0.60).
- **Missing behavioral signals:** Adding clickstream, cart-abandonment, and email-engagement data would substantially improve churn prediction.
- **Scaling:** For 100M+ rows, the Pandas cleaning step in `src/clean.py` can be swapped for PySpark or dbt + Snowflake/BigQuery without changing the 3-layer (`raw -> clean -> analytics`) architecture.

## Deliverables
- [docs/data_dictionary.md](docs/data_dictionary.md) & [docs/data_quality_report.md](docs/data_quality_report.md)
- [docs/sql_analysis.md](docs/sql_analysis.md)
- [dashboard/powerbi_spec.md](dashboard/powerbi_spec.md) & `data/processed/powerbi/*.csv`
- [docs/business_insights.md](docs/business_insights.md)
- [docs/interview_qa.md](docs/interview_qa.md)
