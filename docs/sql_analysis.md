# Phase 3 — SQL Analysis Summary

All 8 analyses are implemented as reusable views in the `analytics` schema ([analytics_views.sql](../sql/analytics_views.sql)) using CTEs and window functions (`LAG`, `DENSE_RANK`, `SUM() OVER ()`), filtered to `order_status = 'delivered'`.

## 1. Monthly Revenue & MoM Growth (`analytics.v_monthly_revenue`)
- **Business question:** How is marketplace GMV trending over time, and where are the seasonal peaks?
- **Findings:** Delivered revenue grew from R\$127.5k in Jan 2017 to a Black Friday peak of R\$1.15M in Nov 2017 (+53.55% MoM), then stabilized around R\$985k–R\$1.13M/month in 2018.

## 2. Average Order Value by Month (`analytics.v_monthly_aov`)
- **Business question:** Is revenue growth driven by more orders or higher spend per order?
- **Findings:** Monthly AOV stayed remarkably flat between R\$146.25 and R\$175.44 (with ~R\$21–R\$26 of freight per order). Almost all top-line growth came from order volume rather than basket size expansion.

## 3. Repeat vs One-Time Customer Rate (`analytics.v_customer_repeat_rate`)
- **Business question:** How much of our customer base comes back for a second purchase?
- **Findings:** 97.0% of customers (90,557) purchased only once, generating 94.4% of revenue (R\$14.56M). Only 3.0% (2,801) are repeat buyers, though their average LTV is nearly double (R\$308.53 vs R\$160.73).

## 4. Top Product Categories by Revenue (`analytics.v_category_revenue`)
- **Business question:** Which product categories drive the most gross merchandise value?
- **Findings:** The top 3 categories — `health_beauty` (R\$1.41M, 9.16% share), `watches_gifts` (R\$1.26M, 8.20%), and `bed_bath_table` (R\$1.23M, 7.95%) — together account for 25.3% of total GMV.

## 5. Revenue by State (`analytics.v_state_revenue`)
- **Business question:** Where is demand concentrated geographically, and how does AOV vary by region?
- **Findings:** The Southeast dominates: SP alone generates 37.42% of revenue (R\$5.77M across 40,501 orders), followed by RJ (13.33%) and MG (11.80%) — 62.55% from three states. Northern/Northeastern states like BA have higher AOV (R\$181.55 vs R\$142.46 in SP), partly reflecting higher freight costs.

## 6. Delivery Delay vs Review Score (`analytics.v_delivery_vs_review`)
- **Business question:** How strongly do late deliveries hurt customer satisfaction?
- **Findings:** 90.48% of orders arrive early and average 4.30/5 stars (only 9.16% low scores <=2). Once an order is 4–7 days late, average rating collapses to 2.32 (61.25% low scores); at 8+ days late, it drops to 1.73 (78.32% low scores).

## 7. Cohort Retention (`analytics.v_cohort_retention`)
- **Business question:** What percentage of first-time buyers in a given month return in subsequent months?
- **Findings:** Month-1 retention across major 2017 cohorts is consistently below 0.65% (e.g., 0.18%–0.62%), confirming that Olist operates as a transactional, low-repeat marketplace rather than a habitual shopping app.

## 8. Top Customers by Lifetime Value (`analytics.v_top_customers_ltv`)
- **Business question:** Who are our highest-spending individual customers?
- **Findings:** The top customer (`0a0a92112bd4c708ca5fde585afaa872`, RJ) spent R\$13,664.08 in a single 8-item order, while rank #10 (`c8460e4251689ba205045f3ea17884a1`, RS) spent R\$4,655.88 across 4 orders (24 items). High LTV in Olist is driven mostly by large single-order purchases rather than high frequency.
