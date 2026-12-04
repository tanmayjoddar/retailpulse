"""Unit tests for Phase 2 cleaning rules and duplicate handling."""
from __future__ import annotations

import pandas as pd

from src.clean import (
    clean_customers,
    clean_geolocation,
    clean_order_items,
    clean_orders,
    clean_payments,
    clean_products,
    clean_reviews,
)


def test_clean_geolocation_deduplicates_and_normalizes():
    raw = pd.DataFrame(
        {
            "geolocation_zip_code_prefix": ["01001", "01001", "01001", "bad"],
            "geolocation_lat": ["-23.549", "-23.549", "-23.550", "-23.5"],
            "geolocation_lng": ["-46.639", "-46.639", "-46.640", "-46.6"],
            "geolocation_city": [" Sao Paulo ", "sao paulo", "sao paulo", "rio"],
            "geolocation_state": ["sp", "SP", "sp", "rj"],
        }
    )
    cleaned, _ = clean_geolocation(raw)
    assert len(cleaned) == 2
    assert cleaned["geolocation_city"].tolist() == ["sao paulo", "sao paulo"]
    assert cleaned["geolocation_state"].tolist() == ["SP", "SP"]


def test_clean_payments_drops_zero_value_and_nulls_zero_installments():
    raw = pd.DataFrame(
        {
            "order_id": ["o1", "o1", "o2", "o1"],
            "payment_sequential": ["1", "1", "1", "2"],
            "payment_type": ["credit_card", "credit_card", "voucher", "boleto"],
            "payment_installments": ["3", "3", "0", "1"],
            "payment_value": ["100.50", "100.50", "0.00", "25.00"],
        }
    )
    cleaned, _ = clean_payments(raw)
    # o2 dropped (payment_value == 0), duplicate (o1, 1) dropped
    assert len(cleaned) == 2
    assert set(cleaned["payment_sequential"]) == {1, 2}

    raw_zero_inst = pd.DataFrame(
        {
            "order_id": ["o3"],
            "payment_sequential": ["1"],
            "payment_type": ["credit_card"],
            "payment_installments": ["0"],
            "payment_value": ["50.00"],
        }
    )
    cleaned_zero, _ = clean_payments(raw_zero_inst)
    assert pd.isna(cleaned_zero.loc[0, "payment_installments"])


def test_clean_products_renames_typos_and_nulls_zero_weight():
    trans = pd.DataFrame(
        {
            "product_category_name": ["beleza_saude"],
            "product_category_name_english": ["health_beauty"],
        }
    )
    raw = pd.DataFrame(
        {
            "product_id": ["p1", "p1", "p2"],
            "product_category_name": ["beleza_saude", "beleza_saude", None],
            "product_name_lenght": ["40", "40", "20"],
            "product_description_lenght": ["200", "200", "100"],
            "product_photos_qty": ["2", "2", "1"],
            "product_weight_g": ["0", "0", "350"],
            "product_length_cm": ["10", "10", "15"],
            "product_height_cm": ["5", "5", "5"],
            "product_width_cm": ["10", "10", "10"],
        }
    )
    cleaned, _ = clean_products(raw, trans)
    assert len(cleaned) == 2
    assert "product_name_length" in cleaned.columns
    assert pd.isna(cleaned.loc[cleaned["product_id"] == "p1", "product_weight_g"].iloc[0])
    assert cleaned.loc[cleaned["product_id"] == "p1", "product_category_name_english"].iloc[0] == "health_beauty"
    assert pd.isna(cleaned.loc[cleaned["product_id"] == "p2", "product_category_name"].iloc[0])


def test_clean_orders_preserves_process_nulls_and_deduplicates():
    raw = pd.DataFrame(
        {
            "order_id": ["o1", "o1", "o2"],
            "customer_id": ["c1", "c1", "c2"],
            "order_status": ["delivered", "delivered", "canceled"],
            "order_purchase_timestamp": ["2018-01-01 10:00:00", "2018-01-01 10:00:00", "2018-01-02 12:00:00"],
            "order_approved_at": ["2018-01-01 10:15:00", "2018-01-01 10:15:00", None],
            "order_delivered_carrier_date": ["2018-01-02 09:00:00", "2018-01-02 09:00:00", None],
            "order_delivered_customer_date": ["2018-01-05 14:00:00", "2018-01-05 14:00:00", None],
            "order_estimated_delivery_date": ["2018-01-10 00:00:00", "2018-01-10 00:00:00", "2018-01-12 00:00:00"],
        }
    )
    cleaned, _ = clean_orders(raw)
    assert len(cleaned) == 2
    assert pd.isna(cleaned.loc[cleaned["order_id"] == "o2", "order_delivered_customer_date"].iloc[0])


def test_clean_order_items_keeps_multi_quantity_lines():
    raw = pd.DataFrame(
        {
            "order_id": ["o1", "o1", "o1"],
            "order_item_id": ["1", "2", "2"],
            "product_id": ["p1", "p1", "p1"],
            "seller_id": ["s1", "s1", "s1"],
            "shipping_limit_date": ["2018-01-05 00:00:00"] * 3,
            "price": ["50.0", "50.0", "50.0"],
            "freight_value": ["10.0", "10.0", "10.0"],
        }
    )
    cleaned, _ = clean_order_items(raw)
    assert len(cleaned) == 2
    assert cleaned["order_item_id"].tolist() == [1, 2]


def test_clean_reviews_validates_score_and_composite_pk():
    raw = pd.DataFrame(
        {
            "review_id": ["r1", "r1", "r2"],
            "order_id": ["o1", "o2", "o3"],
            "review_score": ["5", "4", "9"],
            "review_comment_title": ["", "Good", "Bad"],
            "review_comment_message": ["  ", "Fast", "Invalid"],
            "review_creation_date": ["2018-01-06 00:00:00"] * 3,
            "review_answer_timestamp": ["2018-01-07 10:00:00"] * 3,
        }
    )
    cleaned, _ = clean_reviews(raw)
    # Same review_id for different order_id is kept; score=9 is dropped.
    assert len(cleaned) == 2
    assert pd.isna(cleaned.loc[cleaned["order_id"] == "o1", "review_comment_title"].iloc[0])


def test_clean_customers_normalizes_case():
    raw = pd.DataFrame(
        {
            "customer_id": ["c1", "c1"],
            "customer_unique_id": ["u1", "u1"],
            "customer_zip_code_prefix": ["22041", "22041"],
            "customer_city": [" Rio de Janeiro ", "rio de janeiro"],
            "customer_state": ["rj", "RJ"],
        }
    )
    cleaned, _ = clean_customers(raw)
    assert len(cleaned) == 1
    assert cleaned.loc[0, "customer_city"] == "rio de janeiro"
    assert cleaned.loc[0, "customer_state"] == "RJ"
