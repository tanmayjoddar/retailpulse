"""Phase 2 (Load to clean): create `clean` schema tables and load processed CSVs."""
from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.db import PROCESSED_DIR, PROJECT_ROOT, get_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
log = logging.getLogger(__name__)

# Parent-before-child load order to satisfy all foreign keys in clean_tables.sql.
LOAD_ORDER: list[str] = [
    "category_translation",
    "geolocation",
    "products",
    "sellers",
    "customers",
    "orders",
    "order_items",
    "payments",
    "reviews",
]


def load_clean(
    processed_dir: Path = PROCESSED_DIR,
    engine: Engine | None = None,
) -> dict[str, int]:
    """Ensure `clean` tables exist, truncate them, and load `data/processed/*.csv`.

    Idempotent: truncating inside a single transaction before COPY means re-runs
    produce the exact same row counts with zero duplicates.
    """
    engine = engine or get_engine()
    schema_sql = (PROJECT_ROOT / "sql" / "schema.sql").read_text(encoding="utf-8")
    clean_ddl = (PROJECT_ROOT / "sql" / "clean_tables.sql").read_text(encoding="utf-8")

    with engine.begin() as conn:
        conn.execute(text(schema_sql))
        conn.execute(text(clean_ddl))

    counts: dict[str, int] = {}
    raw_conn = engine.raw_connection()
    try:
        with raw_conn.cursor() as cur:
            truncate_list = ", ".join(f"clean.{t}" for t in reversed(LOAD_ORDER))
            cur.execute(f"TRUNCATE TABLE {truncate_list} CASCADE;")

            for table in LOAD_ORDER:
                csv_path = processed_dir / f"{table}.csv"
                if not csv_path.exists():
                    raise FileNotFoundError(f"Missing processed CSV: {csv_path}")

                with csv_path.open("r", encoding="utf-8") as f:
                    cur.copy_expert(
                        f"COPY clean.{table} FROM STDIN WITH (FORMAT CSV, HEADER TRUE, NULL '')",
                        f,
                    )

                cur.execute(f"SELECT COUNT(*) FROM clean.{table};")
                row_count = int(cur.fetchone()[0])
                counts[table] = row_count
                log.info("Loaded clean.%-22s %9d rows", table, row_count)

        raw_conn.commit()
    except Exception:
        raw_conn.rollback()
        raise
    finally:
        raw_conn.close()

    return counts


if __name__ == "__main__":
    load_clean()
