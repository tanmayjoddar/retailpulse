"""Shared database helpers for the RetailPulse pipeline."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

# Dev-only defaults matching docker-compose.yml; real settings live in .env (never committed).
load_dotenv(PROJECT_ROOT / ".env")
DEFAULT_DATABASE_URL = (
    "postgresql+psycopg2://retailpulse:retailpulse@localhost:5432/retailpulse"
)


def get_engine() -> Engine:
    """Create a SQLAlchemy engine from DATABASE_URL (or safe local defaults)."""
    url = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)
    return create_engine(url)
