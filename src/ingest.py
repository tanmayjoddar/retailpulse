"""Phase 2 (Extract/Load to raw): load raw Olist CSVs into Postgres `raw` schema as-is."""
from __future__ import annotations

import csv
import io
import logging
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.db import RAW_DIR, get_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
log = logging.getLogger(__name__)

# Mapping from raw CSV filename to target table name in the `raw` schema.
RAW_TABLES: dict[str, str] = {
    "olist_customers_dataset.csv": "customers",
    "olist_geolocation_dataset.csv": "geolocation",
    "olist_order_items_dataset.csv": "order_items",
    "olist_order_payments_dataset.csv": "payments",
    "olist_order_reviews_dataset.csv": "reviews",
    "olist_orders_dataset.csv": "orders",
    "olist_products_dataset.csv": "products",
    "olist_sellers_dataset.csv": "sellers",
    "product_category_name_translation.csv": "category_translation",
}


def _copy_text_table(engine: Engine, schema: str, table: str, df: pd.DataFrame) -> None:
    """Replace `schema.table` with all columns stored as TEXT using Postgres COPY."""
    cols_ddl = ", ".join(f'"{col}" TEXT' for col in df.columns)
    col_list = ", ".join(f'"{col}"' for col in df.columns)

    buf = io.StringIO()
    df.to_csv(buf, index=False, header=False, na_rep="\\N", quoting=csv.QUOTE_MINIMAL)
    buf.seek(0)

    raw_conn = engine.raw_connection()
    try:
        with raw_conn.cursor() as cur:
            cur.execute(f"CREATE SCHEMA IF NOT EXISTS {schema};")
            cur.execute(f'DROP TABLE IF EXISTS {schema}."{table}" CASCADE;')
            cur.execute(f'CREATE TABLE {schema}."{table}" ({cols_ddl});')
            cur.copy_expert(
                f'COPY {schema}."{table}" ({col_list}) FROM STDIN WITH (FORMAT CSV, NULL \'\\N\')',
                buf,
            )
        raw_conn.commit()
    except Exception:
        raw_conn.rollback()
        raise
    finally:
        raw_conn.close()


def ingest_raw(raw_dir: Path = RAW_DIR, engine: Engine | None = None) -> dict[str, int]:
    """Load every raw CSV into `raw.<table>` as all-TEXT columns.

    Idempotent: drops and recreates each raw table so re-runs never duplicate rows.
    Returns a dict of {table_name: row_count}.
    """
    engine = engine or get_engine()
    counts: dict[str, int] = {}

    with engine.begin() as conn:
        conn.execute(text("CREATE SCHEMA IF NOT EXISTS raw;"))

    for filename, table_name in RAW_TABLES.items():
        csv_path = raw_dir / filename
        if not csv_path.exists():
            raise FileNotFoundError(f"Missing raw CSV: {csv_path}")

        # Keep every field as string so raw preserves exact source values.
        df = pd.read_csv(csv_path, dtype=str, keep_default_na=False)
        df = df.replace({"": None})
        _copy_text_table(engine, "raw", table_name, df)
        counts[table_name] = len(df)
        log.info("Loaded raw.%-22s %9d rows (from %s)", table_name, len(df), filename)

    return counts


if __name__ == "__main__":
    ingest_raw()
