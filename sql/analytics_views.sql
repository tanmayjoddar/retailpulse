-- Phase 3: Reusable SQL views in the `analytics` schema.
-- All revenue/retention metrics filter to `order_status = 'delivered'`
-- so canceled or unavailable orders do not inflate realized sales.

-- Base view: one row per delivered order with item totals, payment total, and review score.
CREATE OR REPLACE VIEW analytics.v_delivered_orders AS
WITH item_agg AS (
    SELECT
        order_id,
        COUNT(*) AS item_count,
        SUM(price) AS items_price,
        SUM(freight_value) AS freight_total,
        SUM(price + freight_value) AS order_total
    FROM clean.order_items
    GROUP BY order_id
),
pay_agg AS (
    SELECT
        order_id,
        SUM(payment_value) AS payment_total,
        -- Pick the highest-value payment method as the primary method for the order.
        (ARRAY_AGG(payment_type ORDER BY payment_value DESC, payment_sequential ASC))[1] AS primary_payment_type
    FROM clean.payments
    GROUP BY order_id
),
rev_agg AS (
    SELECT
        order_id,
        AVG(review_score)::NUMERIC(4, 2) AS avg_review_score
    FROM clean.reviews
    GROUP BY order_id
)
SELECT
    o.order_id,
    c.customer_unique_id,
    c.customer_state,
    c.customer_city,
    o.order_purchase_timestamp,
    DATE_TRUNC('month', o.order_purchase_timestamp)::DATE AS order_month,
    o.order_delivered_customer_date,
    o.order_estimated_delivery_date,
    EXTRACT(EPOCH FROM (o.order_delivered_customer_date - o.order_estimated_delivery_date)) / 86400.0 AS delivery_delay_days,
    COALESCE(i.item_count, 0) AS item_count,
    COALESCE(i.items_price, 0.0) AS items_price,
    COALESCE(i.freight_total, 0.0) AS freight_total,
    COALESCE(i.order_total, 0.0) AS order_total,
    COALESCE(p.payment_total, 0.0) AS payment_total,
    p.primary_payment_type,
    r.avg_review_score
FROM clean.orders o
JOIN clean.customers c ON c.customer_id = o.customer_id
LEFT JOIN item_agg i ON i.order_id = o.order_id
LEFT JOIN pay_agg p ON p.order_id = o.order_id
LEFT JOIN rev_agg r ON r.order_id = o.order_id
WHERE o.order_status = 'delivered';


-- 1. Monthly revenue and month-over-month (MoM) growth
CREATE OR REPLACE VIEW analytics.v_monthly_revenue AS
WITH monthly AS (
    SELECT
        order_month,
        COUNT(*) AS total_orders,
        COUNT(DISTINCT customer_unique_id) AS unique_customers,
        ROUND(SUM(order_total)::NUMERIC, 2) AS revenue_brl
    FROM analytics.v_delivered_orders
    GROUP BY order_month
)
SELECT
    order_month,
    total_orders,
    unique_customers,
    revenue_brl,
    LAG(revenue_brl) OVER (ORDER BY order_month) AS prev_month_revenue_brl,
    ROUND(
        100.0 * (revenue_brl - LAG(revenue_brl) OVER (ORDER BY order_month))
        / NULLIF(LAG(revenue_brl) OVER (ORDER BY order_month), 0),
        2
    ) AS mom_growth_pct
FROM monthly
ORDER BY order_month;


-- 2. Average order value (AOV) by month
CREATE OR REPLACE VIEW analytics.v_monthly_aov AS
SELECT
    order_month,
    COUNT(*) AS total_orders,
    ROUND(SUM(order_total)::NUMERIC, 2) AS revenue_brl,
    ROUND(AVG(order_total)::NUMERIC, 2) AS aov_brl,
    ROUND(AVG(items_price)::NUMERIC, 2) AS avg_items_price_brl,
    ROUND(AVG(freight_total)::NUMERIC, 2) AS avg_freight_brl
FROM analytics.v_delivered_orders
GROUP BY order_month
ORDER BY order_month;


-- 3. Repeat vs one-time customer rate
CREATE OR REPLACE VIEW analytics.v_customer_repeat_rate AS
WITH customer_orders AS (
    SELECT
        customer_unique_id,
        COUNT(*) AS order_count,
        SUM(order_total) AS total_spent
    FROM analytics.v_delivered_orders
    GROUP BY customer_unique_id
),
bucketed AS (
    SELECT
        CASE WHEN order_count = 1 THEN 'One-Time' ELSE 'Repeat (2+ Orders)' END AS customer_type,
        COUNT(*) AS customer_count,
        ROUND(SUM(total_spent)::NUMERIC, 2) AS total_revenue_brl,
        ROUND(AVG(total_spent)::NUMERIC, 2) AS avg_ltv_brl
    FROM customer_orders
    GROUP BY 1
)
SELECT
    customer_type,
    customer_count,
    ROUND(100.0 * customer_count / SUM(customer_count) OVER (), 2) AS customer_pct,
    total_revenue_brl,
    ROUND(100.0 * total_revenue_brl / SUM(total_revenue_brl) OVER (), 2) AS revenue_pct,
    avg_ltv_brl
FROM bucketed
ORDER BY customer_count DESC;


-- 4. Top product categories by revenue
CREATE OR REPLACE VIEW analytics.v_category_revenue AS
WITH cat_sales AS (
    SELECT
        COALESCE(p.product_category_name_english, p.product_category_name, 'uncategorized') AS category,
        COUNT(DISTINCT oi.order_id) AS total_orders,
        COUNT(*) AS units_sold,
        ROUND(SUM(oi.price)::NUMERIC, 2) AS product_revenue_brl,
        ROUND(SUM(oi.price + oi.freight_value)::NUMERIC, 2) AS total_gmv_brl
    FROM clean.order_items oi
    JOIN clean.orders o ON o.order_id = oi.order_id
    JOIN clean.products p ON p.product_id = oi.product_id
    WHERE o.order_status = 'delivered'
    GROUP BY 1
)
SELECT
    DENSE_RANK() OVER (ORDER BY total_gmv_brl DESC) AS revenue_rank,
    category,
    total_orders,
    units_sold,
    product_revenue_brl,
    total_gmv_brl,
    ROUND(100.0 * total_gmv_brl / SUM(total_gmv_brl) OVER (), 2) AS gmv_share_pct
FROM cat_sales
ORDER BY total_gmv_brl DESC;


-- 5. Revenue by state
CREATE OR REPLACE VIEW analytics.v_state_revenue AS
SELECT
    customer_state,
    COUNT(*) AS total_orders,
    COUNT(DISTINCT customer_unique_id) AS unique_customers,
    ROUND(SUM(order_total)::NUMERIC, 2) AS revenue_brl,
    ROUND(AVG(order_total)::NUMERIC, 2) AS aov_brl,
    ROUND(100.0 * SUM(order_total)::NUMERIC / SUM(SUM(order_total)::NUMERIC) OVER (), 2) AS revenue_share_pct
FROM analytics.v_delivered_orders
GROUP BY customer_state
ORDER BY revenue_brl DESC;


-- 6. Delivery delay vs review score
CREATE OR REPLACE VIEW analytics.v_delivery_vs_review AS
WITH buckets AS (
    SELECT
        order_id,
        avg_review_score,
        delivery_delay_days,
        CASE
            WHEN delivery_delay_days IS NULL THEN 'Unknown'
            WHEN delivery_delay_days <= -1 THEN 'Early (1+ days early)'
            WHEN delivery_delay_days <= 0 THEN 'On Time'
            WHEN delivery_delay_days <= 3 THEN '1-3 Days Late'
            WHEN delivery_delay_days <= 7 THEN '4-7 Days Late'
            ELSE '8+ Days Late'
        END AS delivery_bucket,
        CASE
            WHEN delivery_delay_days IS NULL THEN 6
            WHEN delivery_delay_days <= -1 THEN 1
            WHEN delivery_delay_days <= 0 THEN 2
            WHEN delivery_delay_days <= 3 THEN 3
            WHEN delivery_delay_days <= 7 THEN 4
            ELSE 5
        END AS sort_order
    FROM analytics.v_delivered_orders
    WHERE avg_review_score IS NOT NULL
)
SELECT
    delivery_bucket,
    COUNT(*) AS order_count,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS order_pct,
    ROUND(AVG(avg_review_score)::NUMERIC, 2) AS avg_review_score,
    ROUND(100.0 * AVG(CASE WHEN avg_review_score <= 2 THEN 1.0 ELSE 0.0 END)::NUMERIC, 2) AS low_score_pct
FROM buckets
GROUP BY delivery_bucket, sort_order
ORDER BY sort_order;


-- 7. Cohort retention (first-purchase month vs later months)
CREATE OR REPLACE VIEW analytics.v_cohort_retention AS
WITH first_purchase AS (
    SELECT
        customer_unique_id,
        MIN(order_month) AS cohort_month
    FROM analytics.v_delivered_orders
    GROUP BY customer_unique_id
),
customer_activity AS (
    SELECT DISTINCT
        o.customer_unique_id,
        f.cohort_month,
        (
            (EXTRACT(YEAR FROM o.order_month) - EXTRACT(YEAR FROM f.cohort_month)) * 12
            + (EXTRACT(MONTH FROM o.order_month) - EXTRACT(MONTH FROM f.cohort_month))
        )::INTEGER AS month_offset
    FROM analytics.v_delivered_orders o
    JOIN first_purchase f ON f.customer_unique_id = o.customer_unique_id
),
cohort_sizes AS (
    SELECT cohort_month, COUNT(*) AS cohort_size
    FROM first_purchase
    GROUP BY cohort_month
)
SELECT
    ca.cohort_month,
    cs.cohort_size,
    ca.month_offset,
    COUNT(*) AS active_customers,
    ROUND(100.0 * COUNT(*) / cs.cohort_size, 2) AS retention_pct
FROM customer_activity ca
JOIN cohort_sizes cs ON cs.cohort_month = ca.cohort_month
GROUP BY ca.cohort_month, cs.cohort_size, ca.month_offset
ORDER BY ca.cohort_month, ca.month_offset;


-- 8. Top customers by lifetime value (LTV), ranked with window functions
CREATE OR REPLACE VIEW analytics.v_top_customers_ltv AS
WITH customer_ltv AS (
    SELECT
        customer_unique_id,
        MAX(customer_state) AS customer_state,
        COUNT(*) AS total_orders,
        SUM(item_count) AS total_items,
        ROUND(SUM(order_total)::NUMERIC, 2) AS lifetime_value_brl,
        ROUND(AVG(order_total)::NUMERIC, 2) AS avg_order_value_brl,
        MIN(order_purchase_timestamp)::DATE AS first_order_date,
        MAX(order_purchase_timestamp)::DATE AS last_order_date
    FROM analytics.v_delivered_orders
    GROUP BY customer_unique_id
)
SELECT
    DENSE_RANK() OVER (ORDER BY lifetime_value_brl DESC) AS ltv_rank,
    customer_unique_id,
    customer_state,
    total_orders,
    total_items,
    lifetime_value_brl,
    avg_order_value_brl,
    first_order_date,
    last_order_date
FROM customer_ltv
ORDER BY ltv_rank, lifetime_value_brl DESC;
