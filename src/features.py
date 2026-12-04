"""Feature engineering for Phase 5 (RFM segmentation) and Phase 6 (Churn prediction)."""
from __future__ import annotations

import pandas as pd
from sqlalchemy.engine import Engine

from src.db import get_engine


def build_rfm_features(
    engine: Engine | None = None,
    as_of_date: str | None = None,
) -> pd.DataFrame:
    """Compute Recency, Frequency, Monetary per `customer_unique_id`.

    Uses `customer_unique_id` (not `customer_id`) because Olist assigns a new
    `customer_id` to every order; grouping by `customer_id` would make every
    customer look like a one-time buyer.
    """
    engine = engine or get_engine()
    query = """
        SELECT
            customer_unique_id,
            customer_state,
            order_id,
            order_purchase_timestamp,
            order_total
        FROM analytics.v_delivered_orders
    """
    if as_of_date is not None:
        query += f" WHERE order_purchase_timestamp < '{as_of_date}'"

    df = pd.read_sql(query, engine)
    df["order_purchase_timestamp"] = pd.to_datetime(df["order_purchase_timestamp"])

    if as_of_date is not None:
        ref_date = pd.Timestamp(as_of_date)
    else:
        ref_date = df["order_purchase_timestamp"].max() + pd.Timedelta(days=1)

    rfm = (
        df.groupby("customer_unique_id", as_index=False)
        .agg(
            last_order_ts=("order_purchase_timestamp", "max"),
            frequency=("order_id", "nunique"),
            monetary=("order_total", "sum"),
            customer_state=("customer_state", "last"),
        )
    )
    rfm["recency_days"] = (ref_date - rfm["last_order_ts"]).dt.days.clip(lower=1)
    rfm["monetary"] = rfm["monetary"].round(2)
    return rfm[["customer_unique_id", "customer_state", "recency_days", "frequency", "monetary", "last_order_ts"]]


def build_churn_dataset(
    engine: Engine | None = None,
    cutoff_date: str = "2018-02-01",
    horizon_days: int = 90,
) -> pd.DataFrame:
    """Build a leakage-free customer repeat/churn dataset around `cutoff_date`.

    Features are computed strictly from delivered orders BEFORE `cutoff_date`.
    Target `repeat_90d` (the rare positive class):
      - 1 if the customer made >= 1 delivered order in [cutoff_date, cutoff_date + horizon_days)
      - 0 otherwise (did not repeat within `horizon_days`)
    """
    engine = engine or get_engine()

    orders = pd.read_sql(
        """
        SELECT
            o.order_id,
            o.customer_unique_id,
            o.customer_state,
            o.order_purchase_timestamp,
            o.delivery_delay_days,
            o.item_count,
            o.items_price,
            o.freight_total,
            o.order_total,
            o.primary_payment_type,
            o.avg_review_score
        FROM analytics.v_delivered_orders o
        """,
        engine,
    )
    orders["order_purchase_timestamp"] = pd.to_datetime(orders["order_purchase_timestamp"])

    # Primary category per order (highest-value item's English category).
    order_cats = pd.read_sql(
        """
        SELECT DISTINCT ON (oi.order_id)
            oi.order_id,
            COALESCE(p.product_category_name_english, p.product_category_name, 'uncategorized') AS top_category
        FROM clean.order_items oi
        JOIN clean.products p ON p.product_id = oi.product_id
        ORDER BY oi.order_id, oi.price DESC, oi.order_item_id ASC
        """,
        engine,
    )
    # Installments per order
    pay_inst = pd.read_sql(
        """
        SELECT order_id, MAX(payment_installments) AS max_installments
        FROM clean.payments
        GROUP BY order_id
        """,
        engine,
    )

    orders = orders.merge(order_cats, on="order_id", how="left").merge(pay_inst, on="order_id", how="left")

    cutoff_ts = pd.Timestamp(cutoff_date)
    horizon_end_ts = cutoff_ts + pd.Timedelta(days=horizon_days)
    pre = orders[orders["order_purchase_timestamp"] < cutoff_ts].copy()
    post_window = orders[
        (orders["order_purchase_timestamp"] >= cutoff_ts)
        & (orders["order_purchase_timestamp"] < horizon_end_ts)
    ]
    retained_ids = set(post_window["customer_unique_id"].unique())

    # Aggregate pre-cutoff customer features only.
    feat = (
        pre.sort_values("order_purchase_timestamp")
        .groupby("customer_unique_id", as_index=False)
        .agg(
            first_order_ts=("order_purchase_timestamp", "min"),
            last_order_ts=("order_purchase_timestamp", "max"),
            frequency=("order_id", "nunique"),
            monetary=("order_total", "sum"),
            avg_order_value=("order_total", "mean"),
            total_items=("item_count", "sum"),
            avg_freight_ratio=("freight_total", lambda s: float(s.sum())),
            avg_review_score=("avg_review_score", "mean"),
            avg_delivery_delay=("delivery_delay_days", "mean"),
            late_orders=("delivery_delay_days", lambda s: int((s > 0).sum())),
            max_installments=("max_installments", "mean"),
            primary_payment_type=("primary_payment_type", "last"),
            top_category=("top_category", "last"),
            customer_state=("customer_state", "last"),
        )
    )

    feat["recency_days"] = (cutoff_ts - feat["last_order_ts"]).dt.days.clip(lower=1)
    feat["tenure_days"] = (feat["last_order_ts"] - feat["first_order_ts"]).dt.days.clip(lower=0)
    feat["freight_share"] = (feat["avg_freight_ratio"] / feat["monetary"].replace(0, pd.NA)).fillna(0.0)
    feat["late_order_rate"] = feat["late_orders"] / feat["frequency"]
    feat = feat.drop(columns=["avg_freight_ratio"])

    # Target: 1 = rare positive class (repeat-purchased within 90 days), 0 = churned.
    feat["repeat_90d"] = feat["customer_unique_id"].isin(retained_ids).astype(int)
    return feat
