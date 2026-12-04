"""Basic sanity tests for Phase 5/6 feature engineering against Postgres."""
from __future__ import annotations

import pandas as pd

from src.features import build_churn_dataset, build_rfm_features


def test_rfm_uses_unique_customer_grain():
    rfm = build_rfm_features()
    assert len(rfm) == 93358
    assert rfm["customer_unique_id"].is_unique
    assert (rfm["recency_days"] >= 1).all()
    assert (rfm["frequency"] >= 1).all()
    assert (rfm["monetary"] > 0).all()


def test_churn_dataset_has_no_post_cutoff_leakage():
    df = build_churn_dataset(cutoff_date="2018-02-01", horizon_days=90)
    assert len(df) == 49237
    assert (df["last_order_ts"] < pd.Timestamp("2018-02-01")).all()
    assert set(df["repeat_90d"].unique()) == {0, 1}
