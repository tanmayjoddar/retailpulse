"""Phase 2 (Transform): clean `raw` tables and write typed CSVs to `data/processed/`."""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy.engine import Engine

from src.db import PROCESSED_DIR, get_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
log = logging.getLogger(__name__)


@dataclass
class TableReport:
    """Row-count audit for one cleaned table."""

    table: str
    raw_rows: int
    clean_rows: int
    dropped_rows: int
    notes: list[str]


def _clean_text(series: pd.Series, *, lower: bool = False, upper: bool = False) -> pd.Series:
    """Strip whitespace and normalize empty strings to NA."""
    s = series.astype("string").str.strip()
    s = s.replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})
    if lower:
        s = s.str.lower()
    elif upper:
        s = s.str.upper()
    return s


def clean_category_translation(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    notes: list[str] = []
    out = df.copy()
    out["product_category_name"] = _clean_text(out["product_category_name"], lower=True)
    out["product_category_name_english"] = _clean_text(
        out["product_category_name_english"], lower=True
    )
    before = len(out)
    out = out.dropna(subset=["product_category_name", "product_category_name_english"])
    out = out.drop_duplicates(subset=["product_category_name"], keep="first")
    if len(out) != before:
        notes.append(f"Dropped {before - len(out)} null/duplicate translation rows")
    return out.reset_index(drop=True), notes


def clean_geolocation(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    notes: list[str] = []
    out = df.copy()
    out["geolocation_zip_code_prefix"] = pd.to_numeric(
        out["geolocation_zip_code_prefix"], errors="coerce"
    ).astype("Int64")
    out["geolocation_lat"] = pd.to_numeric(out["geolocation_lat"], errors="coerce")
    out["geolocation_lng"] = pd.to_numeric(out["geolocation_lng"], errors="coerce")
    out["geolocation_city"] = _clean_text(out["geolocation_city"], lower=True)
    out["geolocation_state"] = _clean_text(out["geolocation_state"], upper=True)

    before = len(out)
    out = out.dropna(
        subset=[
            "geolocation_zip_code_prefix",
            "geolocation_lat",
            "geolocation_lng",
            "geolocation_city",
            "geolocation_state",
        ]
    )
    null_dropped = before - len(out)
    if null_dropped:
        notes.append(f"Dropped {null_dropped} rows with missing key fields")

    before_dedup = len(out)
    out = out.drop_duplicates(
        subset=[
            "geolocation_zip_code_prefix",
            "geolocation_lat",
            "geolocation_lng",
            "geolocation_city",
            "geolocation_state",
        ],
        keep="first",
    )
    dup_dropped = before_dedup - len(out)
    if dup_dropped:
        notes.append(f"Removed {dup_dropped:,} exact duplicate coordinate rows")

    out["geolocation_zip_code_prefix"] = out["geolocation_zip_code_prefix"].astype(int)
    return out.reset_index(drop=True), notes


def clean_products(
    df: pd.DataFrame, translation_df: pd.DataFrame
) -> tuple[pd.DataFrame, list[str]]:
    notes: list[str] = []
    out = df.copy()

    # Fix Olist's original column-name typos ("lenght" -> "length").
    out = out.rename(
        columns={
            "product_name_lenght": "product_name_length",
            "product_description_lenght": "product_description_length",
        }
    )

    out["product_id"] = _clean_text(out["product_id"])
    out["product_category_name"] = _clean_text(out["product_category_name"], lower=True)

    int_cols = ["product_name_length", "product_description_length", "product_photos_qty"]
    for col in int_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce").astype("Int64")

    dim_cols = [
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ]
    for col in dim_cols:
        out[col] = pd.to_numeric(out[col], errors="coerce")

    zero_weights = int((out["product_weight_g"] <= 0).sum())
    if zero_weights:
        out.loc[out["product_weight_g"] <= 0, "product_weight_g"] = np.nan
        notes.append(f"Replaced {zero_weights} non-positive product_weight_g values with NULL")

    # Enrich with English category names from translation table.
    out = out.merge(
        translation_df[["product_category_name", "product_category_name_english"]],
        on="product_category_name",
        how="left",
    )

    missing_cat = int(out["product_category_name"].isna().sum())
    if missing_cat:
        notes.append(f"Kept {missing_cat} products with NULL category (no fabricated labels)")

    untranslated = int(
        (out["product_category_name"].notna() & out["product_category_name_english"].isna()).sum()
    )
    if untranslated:
        notes.append(f"{untranslated} products have categories not present in translation table")

    before = len(out)
    out = out.dropna(subset=["product_id"]).drop_duplicates(subset=["product_id"], keep="first")
    if len(out) != before:
        notes.append(f"Dropped {before - len(out)} null/duplicate product_id rows")

    ordered_cols = [
        "product_id",
        "product_category_name",
        "product_category_name_english",
        "product_name_length",
        "product_description_length",
        "product_photos_qty",
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ]
    return out[ordered_cols].reset_index(drop=True), notes


def clean_sellers(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    notes: list[str] = []
    out = df.copy()
    out["seller_id"] = _clean_text(out["seller_id"])
    out["seller_zip_code_prefix"] = pd.to_numeric(
        out["seller_zip_code_prefix"], errors="coerce"
    ).astype("Int64")
    out["seller_city"] = _clean_text(out["seller_city"], lower=True)
    out["seller_state"] = _clean_text(out["seller_state"], upper=True)

    before = len(out)
    out = out.dropna(subset=["seller_id", "seller_zip_code_prefix", "seller_city", "seller_state"])
    out = out.drop_duplicates(subset=["seller_id"], keep="first")
    if len(out) != before:
        notes.append(f"Dropped {before - len(out)} invalid/duplicate seller rows")

    out["seller_zip_code_prefix"] = out["seller_zip_code_prefix"].astype(int)
    return out.reset_index(drop=True), notes


def clean_customers(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    notes: list[str] = []
    out = df.copy()
    out["customer_id"] = _clean_text(out["customer_id"])
    out["customer_unique_id"] = _clean_text(out["customer_unique_id"])
    out["customer_zip_code_prefix"] = pd.to_numeric(
        out["customer_zip_code_prefix"], errors="coerce"
    ).astype("Int64")
    out["customer_city"] = _clean_text(out["customer_city"], lower=True)
    out["customer_state"] = _clean_text(out["customer_state"], upper=True)

    before = len(out)
    out = out.dropna(
        subset=[
            "customer_id",
            "customer_unique_id",
            "customer_zip_code_prefix",
            "customer_city",
            "customer_state",
        ]
    )
    out = out.drop_duplicates(subset=["customer_id"], keep="first")
    if len(out) != before:
        notes.append(f"Dropped {before - len(out)} invalid/duplicate customer rows")

    out["customer_zip_code_prefix"] = out["customer_zip_code_prefix"].astype(int)
    return out.reset_index(drop=True), notes


def clean_orders(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    notes: list[str] = []
    out = df.copy()
    out["order_id"] = _clean_text(out["order_id"])
    out["customer_id"] = _clean_text(out["customer_id"])
    out["order_status"] = _clean_text(out["order_status"], lower=True)

    ts_cols = [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ]
    for col in ts_cols:
        out[col] = pd.to_datetime(out[col], errors="coerce")

    before = len(out)
    out = out.dropna(
        subset=[
            "order_id",
            "customer_id",
            "order_status",
            "order_purchase_timestamp",
            "order_estimated_delivery_date",
        ]
    )
    out = out.drop_duplicates(subset=["order_id"], keep="first")
    if len(out) != before:
        notes.append(f"Dropped {before - len(out)} invalid/duplicate order rows")

    # Log legitimate process nulls (e.g., canceled or unshipped orders).
    for col in ["order_approved_at", "order_delivered_carrier_date", "order_delivered_customer_date"]:
        null_cnt = int(out[col].isna().sum())
        if null_cnt:
            notes.append(f"Preserved {null_cnt:,} NULLs in {col} (process gaps)")

    return out.reset_index(drop=True), notes


def clean_order_items(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    notes: list[str] = []
    out = df.copy()
    out["order_id"] = _clean_text(out["order_id"])
    out["order_item_id"] = pd.to_numeric(out["order_item_id"], errors="coerce").astype("Int64")
    out["product_id"] = _clean_text(out["product_id"])
    out["seller_id"] = _clean_text(out["seller_id"])
    out["shipping_limit_date"] = pd.to_datetime(out["shipping_limit_date"], errors="coerce")
    out["price"] = pd.to_numeric(out["price"], errors="coerce")
    out["freight_value"] = pd.to_numeric(out["freight_value"], errors="coerce")

    before = len(out)
    out = out.dropna(
        subset=[
            "order_id",
            "order_item_id",
            "product_id",
            "seller_id",
            "shipping_limit_date",
            "price",
            "freight_value",
        ]
    )
    out = out[(out["price"] > 0) & (out["freight_value"] >= 0)]
    out = out.drop_duplicates(subset=["order_id", "order_item_id"], keep="first")
    if len(out) != before:
        notes.append(f"Dropped {before - len(out)} invalid/duplicate order_item rows")

    out["order_item_id"] = out["order_item_id"].astype(int)
    return out.reset_index(drop=True), notes


def clean_payments(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    notes: list[str] = []
    out = df.copy()
    out["order_id"] = _clean_text(out["order_id"])
    out["payment_sequential"] = pd.to_numeric(
        out["payment_sequential"], errors="coerce"
    ).astype("Int64")
    out["payment_type"] = _clean_text(out["payment_type"], lower=True)
    out["payment_installments"] = pd.to_numeric(
        out["payment_installments"], errors="coerce"
    ).astype("Int64")
    out["payment_value"] = pd.to_numeric(out["payment_value"], errors="coerce")

    zero_inst = int((out["payment_installments"] == 0).sum())
    if zero_inst:
        out.loc[out["payment_installments"] == 0, "payment_installments"] = pd.NA
        notes.append(f"Replaced {zero_inst} zero payment_installments values with NULL")

    before = len(out)
    out = out.dropna(subset=["order_id", "payment_sequential", "payment_type", "payment_value"])
    zero_val = int((out["payment_value"] <= 0).sum())
    out = out[out["payment_value"] > 0]
    if zero_val:
        notes.append(f"Dropped {zero_val} rows with payment_value <= 0")

    before_dedup = len(out)
    out = out.drop_duplicates(subset=["order_id", "payment_sequential"], keep="first")
    if len(out) != before_dedup:
        notes.append(f"Dropped {before_dedup - len(out)} duplicate (order_id, payment_sequential)")
    if len(out) != before and not zero_val:
        notes.append(f"Dropped {before - len(out)} invalid rows")

    out["payment_sequential"] = out["payment_sequential"].astype(int)
    return out.reset_index(drop=True), notes


def clean_reviews(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    notes: list[str] = []
    out = df.copy()
    out["review_id"] = _clean_text(out["review_id"])
    out["order_id"] = _clean_text(out["order_id"])
    out["review_score"] = pd.to_numeric(out["review_score"], errors="coerce").astype("Int64")
    out["review_comment_title"] = _clean_text(out["review_comment_title"])
    out["review_comment_message"] = _clean_text(out["review_comment_message"])
    out["review_creation_date"] = pd.to_datetime(
        out["review_creation_date"], errors="coerce"
    ).dt.date
    out["review_answer_timestamp"] = pd.to_datetime(
        out["review_answer_timestamp"], errors="coerce"
    )

    before = len(out)
    out = out.dropna(subset=["review_id", "order_id", "review_score"])
    out = out[out["review_score"].between(1, 5)]
    out = out.drop_duplicates(subset=["review_id", "order_id"], keep="first")
    if len(out) != before:
        notes.append(f"Dropped {before - len(out)} invalid/duplicate review rows")

    out["review_score"] = out["review_score"].astype(int)
    return out.reset_index(drop=True), notes


def run_cleaning(
    engine: Engine | None = None, processed_dir: Path = PROCESSED_DIR
) -> list[TableReport]:
    """Read all tables from `raw`, clean them, and save to `data/processed/*.csv`."""
    engine = engine or get_engine()
    processed_dir.mkdir(parents=True, exist_ok=True)
    reports: list[TableReport] = []

    raw_trans = pd.read_sql("SELECT * FROM raw.category_translation", engine)
    clean_trans, notes = clean_category_translation(raw_trans)
    reports.append(
        TableReport("category_translation", len(raw_trans), len(clean_trans), len(raw_trans) - len(clean_trans), notes)
    )
    clean_trans.to_csv(processed_dir / "category_translation.csv", index=False)

    # Order of cleaning doesn't affect others except products needs category_translation.
    raw_prod = pd.read_sql("SELECT * FROM raw.products", engine)
    clean_prod, notes = clean_products(raw_prod, clean_trans)
    reports.append(
        TableReport("products", len(raw_prod), len(clean_prod), len(raw_prod) - len(clean_prod), notes)
    )
    clean_prod.to_csv(processed_dir / "products.csv", index=False)

    table_cleaners = [
        ("geolocation", clean_geolocation),
        ("sellers", clean_sellers),
        ("customers", clean_customers),
        ("orders", clean_orders),
        ("order_items", clean_order_items),
        ("payments", clean_payments),
        ("reviews", clean_reviews),
    ]

    for name, fn in table_cleaners:
        raw_df = pd.read_sql(f"SELECT * FROM raw.{name}", engine)
        cleaned_df, notes = fn(raw_df)
        reports.append(
            TableReport(name, len(raw_df), len(cleaned_df), len(raw_df) - len(cleaned_df), notes)
        )
        cleaned_df.to_csv(processed_dir / f"{name}.csv", index=False)

    for rep in reports:
        log.info(
            "%-22s raw=%9d | clean=%9d | dropped=%7d | %s",
            rep.table,
            rep.raw_rows,
            rep.clean_rows,
            rep.dropped_rows,
            "; ".join(rep.notes) if rep.notes else "OK",
        )

    report_path = processed_dir / "cleaning_report.json"
    report_path.write_text(
        json.dumps([asdict(r) for r in reports], indent=2), encoding="utf-8"
    )
    return reports


if __name__ == "__main__":
    run_cleaning()
