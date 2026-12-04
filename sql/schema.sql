-- RetailPulse schema design: raw -> clean -> analytics
-- Run once after Postgres is up: psql -U retailpulse -d retailpulse -f sql/schema.sql
-- Safe to re-run: all statements are IF NOT EXISTS.

-- Layer 1: raw — 1:1 landing zone, exactly as the CSVs come.
-- All columns are TEXT on purpose: no type coercion, no cleaning, no constraints.
-- This is the immutable audit layer; clean.py reads from here.
CREATE SCHEMA IF NOT EXISTS raw;

-- Layer 2: clean — typed, deduplicated, FK-enforced source of truth.
-- clean.py writes here; every other consumer reads from here or from analytics.
CREATE SCHEMA IF NOT EXISTS clean;

-- Layer 3: analytics — reporting layer for SQL analysis, notebooks and Power BI.
-- Holds reusable views plus fact tables (RFM segments, churn scores).
-- Rebuilt by later phases; nothing here is hand-edited.
CREATE SCHEMA IF NOT EXISTS analytics;
