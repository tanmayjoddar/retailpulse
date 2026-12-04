# RetailPulse — Power BI Desktop Specification

## 1. Data Sources
Connect Power BI Desktop directly to PostgreSQL (`localhost:5534`, database `retailpulse`, `analytics` schema) **or** import the pre-exported CSVs in `data/processed/powerbi/`:

| Power BI Table | Postgres Source | CSV Export | Grain |
|---|---|---|---|
| `monthly_revenue` | `analytics.v_monthly_revenue` | `monthly_revenue.csv` | 1 row per month |
| `monthly_aov` | `analytics.v_monthly_aov` | `monthly_aov.csv` | 1 row per month |
| `category_revenue` | `analytics.v_category_revenue` | `category_revenue.csv` | 1 row per category |
| `state_revenue` | `analytics.v_state_revenue` | `state_revenue.csv` | 1 row per state |
| `delivery_vs_review` | `analytics.v_delivery_vs_review` | `delivery_vs_review.csv` | 1 row per delay bucket |
| `customer_repeat_rate` | `analytics.v_customer_repeat_rate` | `customer_repeat_rate.csv` | 2 rows (`One-Time`, `Repeat`) |
| `cohort_retention` | `analytics.v_cohort_retention` | `cohort_retention.csv` | `(cohort_month, month_offset)` |
| `customer_segments` | `analytics.customer_segments` | `customer_segments.csv` | 1 row per `customer_unique_id` |
| `churn_predictions` | `analytics.churn_predictions` | `churn_predictions.csv` | 1 row per pre-cutoff `customer_unique_id` |

### Relationships (Model View)
- `customer_segments[customer_unique_id]` (1) <-> (0..1) `churn_predictions[customer_unique_id]` (Cross-filter: Both or Single from `customer_segments` to `churn_predictions`).
- `state_revenue[customer_state]` (1) -> (*) `customer_segments[customer_state]`.
- Aggregate summary tables (`monthly_revenue`, `category_revenue`, `cohort_retention`, `delivery_vs_review`) remain standalone reporting tables.

---

## 2. Core DAX Measures

```dax
Total Delivered Revenue = SUM(monthly_revenue[revenue_brl])

Total Delivered Orders = SUM(monthly_revenue[total_orders])

Overall AOV = DIVIDE([Total Delivered Revenue], [Total Delivered Orders], 0)

Repeat Customer % =
DIVIDE(
    CALCULATE(SUM(customer_repeat_rate[customer_count]), customer_repeat_rate[customer_type] = "Repeat (2+ Orders)"),
    SUM(customer_repeat_rate[customer_count]),
    0
)

High Risk Customers =
CALCULATE(
    COUNTROWS(churn_predictions),
    churn_predictions[risk_tier] = "High Risk"
)

Revenue At High Risk =
CALCULATE(
    SUM(churn_predictions[monetary]),
    churn_predictions[risk_tier] = "High Risk"
)

Avg Churn Probability = AVERAGE(churn_predictions[churn_probability])
```

---

## 3. Page-by-Page Layout

### Page 1: Sales Performance
- **Slicers (top bar):** `order_month` (Date Range), `customer_state` (Dropdown), `category` (Dropdown).
- **KPI Cards (row 1):**
  1. `Total Delivered Revenue` (format: `R$ #,##0.00M`)
  2. `Total Delivered Orders`
  3. `Overall AOV`
  4. Latest `mom_growth_pct`
- **Visuals (grid):**
  - *Top-Left (Line + Column Chart):* Monthly Revenue (`revenue_brl`, line) & Orders (`total_orders`, bars) by `order_month`.
  - *Top-Right (Line Chart):* `aov_brl` by `order_month` (shows flat R\$146–R\$175 trend).
  - *Bottom-Left (Clustered Bar Chart):* Top 10 `category` by `total_gmv_brl`.
  - *Bottom-Right (Filled Map or Bar Chart):* `revenue_brl` by `customer_state` (highlights SP 37.4%, RJ 13.3%, MG 11.8%).

### Page 2: Customer Health & Retention
- **Slicers:** `customer_state`, `segment`.
- **KPI Cards:**
  1. Unique Delivered Customers (`93,358`)
  2. `Repeat Customer %` (`3.0%`)
  3. Repeat Buyer Avg LTV (`R$ 308.53`)
  4. One-Time Buyer Avg LTV (`R$ 160.73`)
- **Visuals:**
  - *Top-Left (Donut Chart):* `customer_segments[segment]` by count of `customer_unique_id`.
  - *Top-Right (Clustered Column Chart):* `segment` vs average `monetary` and average `recency_days`.
  - *Bottom (Matrix Visual — Cohort Retention Heatmap):* Rows = `cohort_month`, Columns = `month_offset` (0 to 12), Values = `retention_pct` with conditional background color formatting (0% light, 100% dark).

### Page 3: Churn Risk & Drivers
- **Slicers:** `risk_tier` (`High Risk`, `Medium Risk`, `Low Risk`), `customer_state`, `segment` (via relationship).
- **KPI Cards:**
  1. Scored Cohort Customers (`49,237`)
  2. `High Risk Customers` (`1,202`)
  3. `Revenue At High Risk`
  4. `Avg Churn Probability`
- **Visuals:**
  - *Top-Left (Histogram / Column Chart):* Distribution of `churn_probability` binned in 0.05 increments, colored by `risk_tier`.
  - *Top-Right (Clustered Bar Chart):* Delivery Delay vs Avg Review Score (`delivery_vs_review` — illustrates how 4+ day delays collapse ratings from 4.30 to 1.73).
  - *Bottom (Actionable Table):* Top High-Risk High-Value Customers (`customer_unique_id`, `customer_state`, `segment`, `monetary`, `avg_review_score`, `churn_probability`), sorted descending by `monetary` for CRM win-back outreach.
