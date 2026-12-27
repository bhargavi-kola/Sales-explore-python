"""SQLite ingestion and analytics for the Sales Explorer learning project."""
from __future__ import annotations

import argparse
import csv
import random
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from typing import Sequence

import pandas as pd

ROOT = Path(__file__).resolve().parent
DEFAULT_DB = ROOT / "data" / "sales.sqlite3"
FIELDS = ("order_id", "order_date", "region", "channel", "category", "product",
          "quantity", "unit_price_paise", "unit_cost_paise")
MONEY = 100
REGIONS = ("North", "South", "East", "West")
CHANNELS = ("Online", "Retail")
PRODUCTS = [
    ("Electronics", "Bluetooth speaker", 199900, 120000),
    ("Electronics", "Wireless mouse", 89900, 46000),
    ("Electronics", "USB-C hub", 149900, 85000),
    ("Home", "Desk lamp", 129900, 68000),
    ("Home", "Water bottle", 49900, 23000),
    ("Home", "Cookware set", 249900, 155000),
    ("Office", "Notebook pack", 34900, 14500),
    ("Office", "Backpack", 159900, 94000),
    ("Office", "Pen set", 27900, 11500),
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS sales (
  order_id TEXT PRIMARY KEY,
  order_date TEXT NOT NULL,
  region TEXT NOT NULL,
  channel TEXT NOT NULL,
  category TEXT NOT NULL,
  product TEXT NOT NULL,
  quantity INTEGER NOT NULL CHECK(quantity > 0),
  unit_price_paise INTEGER NOT NULL CHECK(unit_price_paise >= 0),
  unit_cost_paise INTEGER NOT NULL CHECK(unit_cost_paise >= 0)
);
CREATE INDEX IF NOT EXISTS sales_date ON sales(order_date);
CREATE INDEX IF NOT EXISTS sales_region_category ON sales(region, category);
CREATE TABLE IF NOT EXISTS metadata (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
"""

def generated_rows(count: int = 1800, seed: int = 42) -> list[tuple]:
    """Reproducible fictional transactions from 2025, one row per order."""
    if count <= 0:
        raise ValueError("count must be positive")
    rng = random.Random(seed)
    rows = []
    for i in range(count):
        day = date(2025, 1, 1) + timedelta(days=rng.randrange(365))
        category, product, price, cost = rng.choice(PRODUCTS)
        # A little seasonal/discount variation makes analysis interesting.
        if day.month in (10, 11, 12):
            quantity = rng.randint(2, 9)
        else:
            quantity = rng.randint(1, 6)
        price = price * rng.choice((90, 95, 100, 100, 105)) // 100
        rows.append((f"DEMO-{i+1:05d}", day.isoformat(), rng.choice(REGIONS),
                     rng.choice(CHANNELS), category, product, quantity, price, cost))
    return rows

def replace_dataset(db: Path | str, rows: Sequence[tuple], source: str) -> None:
    """Replace a dataset atomically; failure leaves the old dataset intact."""
    path = Path(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(SCHEMA)
        with conn:
            conn.execute("DELETE FROM sales")
            conn.executemany("INSERT INTO sales VALUES (?,?,?,?,?,?,?,?,?)", rows)
            conn.execute("INSERT OR REPLACE INTO metadata VALUES (?,?)", ("source", source))

def initialize(db: Path | str = DEFAULT_DB) -> Path:
    """Initialize on first use without overwriting an existing imported dataset."""
    path = Path(db)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as conn:
        conn.executescript(SCHEMA)
        # Keep the check and insert in the same write transaction in case
        # two dashboard sessions open on a fresh database simultaneously.
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            present = conn.execute("SELECT 1 FROM metadata WHERE key='source'").fetchone()
            if present is None:
                conn.executemany("INSERT INTO sales VALUES (?,?,?,?,?,?,?,?,?)", generated_rows())
                conn.execute("INSERT INTO metadata VALUES (?,?)", ("source", "Synthetic demo data (2025)"))
    return path

def import_csv(db: Path | str, csv_file: Path | str) -> int:
    """Validate a CSV completely before changing the database. Money is in paise."""
    rows = []
    ids = set()
    with open(csv_file, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or set(reader.fieldnames) != set(FIELDS) or len(reader.fieldnames) != len(FIELDS):
            raise ValueError("Expected exactly these CSV columns: " + ", ".join(FIELDS))
        for line, row in enumerate(reader, start=2):
            try:
                if None in row or any(row[field] is None for field in FIELDS):
                    raise ValueError("missing or additional values")
                values = [row[field].strip() for field in FIELDS]
                if any(not t for t in values[:6]):
                    raise ValueError("blank text field")
                if values[0] in ids:
                    raise ValueError("duplicate order_id")
                parsed = date.fromisoformat(values[1])
                if parsed.isoformat() != values[1]:
                    raise ValueError("date must use YYYY-MM-DD")
                quantity, price, cost = map(int, values[6:])
                if quantity < 1 or quantity > 100000 or not (0 <= price <= 100000000) or not (0 <= cost <= 100000000):
                    raise ValueError("quantity or unit money amount out of range")
                rows.append(tuple(values[:6]) + (quantity, price, cost))
                ids.add(values[0])
            except (ValueError, AttributeError) as exc:
                raise ValueError(f"CSV line {line}: {exc}") from exc
    if not rows:
        raise ValueError("CSV has no data rows")
    replace_dataset(db, rows, "User-imported CSV")
    return len(rows)

def dimensions(db: Path | str) -> dict:
    with closing(sqlite3.connect(db)) as conn:
        result = {}
        for col in ("region", "channel", "category"):
            # Column names come exclusively from this hard-coded tuple.
            result[col] = [r[0] for r in conn.execute(f"SELECT DISTINCT {col} FROM sales ORDER BY {col}")]
        lo, hi = conn.execute("SELECT MIN(order_date), MAX(order_date) FROM sales").fetchone()
        result["start"] = date.fromisoformat(lo) if lo else None
        result["end"] = date.fromisoformat(hi) if hi else None
        source = conn.execute("SELECT value FROM metadata WHERE key='source'").fetchone()
        result["source"] = source[0] if source else "Unknown"
        return result

def query_sales(db: Path | str, start: date, end: date,
                regions: Sequence[str], channels: Sequence[str], categories: Sequence[str]) -> pd.DataFrame:
    """Filter using SQL placeholders, including all user-supplied values."""
    if start > end:
        raise ValueError("start date must be before or equal to end date")
    conditions = ["order_date BETWEEN ? AND ?"]
    params: list[str] = [start.isoformat(), end.isoformat()]
    for column, selected in (("region", regions), ("channel", channels), ("category", categories)):
        if not selected:
            conditions.append("1=0")
        else:
            placeholders = ",".join("?" for _ in selected)
            conditions.append(f"{column} IN ({placeholders})")
            params.extend(selected)
    sql = "SELECT " + ", ".join(FIELDS) + " FROM sales WHERE " + " AND ".join(conditions) + " ORDER BY order_date, order_id"
    with closing(sqlite3.connect(db)) as conn:
        data = pd.read_sql_query(sql, conn, params=params, parse_dates=["order_date"])
    # Keep all calculations in integer paise until displaying INR values.
    data["revenue_paise"] = data.quantity * data.unit_price_paise
    data["cost_paise"] = data.quantity * data.unit_cost_paise
    data["profit_paise"] = data.revenue_paise - data.cost_paise
    return data

def summary(data: pd.DataFrame) -> dict:
    revenue = int(data.revenue_paise.sum())
    profit = int(data.profit_paise.sum())
    orders = int(len(data))
    return {
        "revenue": revenue / MONEY,
        "profit": profit / MONEY,
        "orders": orders,
        "units": int(data.quantity.sum()),
        "margin": profit / revenue * 100 if revenue else 0.0,
        "aov": revenue / MONEY / orders if orders else 0.0,
    }

def monthly(data: pd.DataFrame) -> pd.DataFrame:
    """Group by year-month (not just month number), preserving actual data periods."""
    if data.empty:
        return pd.DataFrame(columns=["Revenue (INR)", "Gross profit (INR)"])
    values = data.assign(month=data.order_date.dt.to_period("M").astype(str))
    return (values.groupby("month")[["revenue_paise", "profit_paise"]].sum() / MONEY
            ).rename(columns={"revenue_paise": "Revenue (INR)", "profit_paise": "Gross profit (INR)"})

def by_dimension(data: pd.DataFrame, key: str) -> pd.DataFrame:
    if key not in ("region", "category", "channel", "product"):
        raise ValueError("Unsupported grouping")
    return (data.groupby(key)["revenue_paise"].sum() / MONEY).sort_values(ascending=False).to_frame("Revenue (INR)")

def display_rows(data: pd.DataFrame) -> pd.DataFrame:
    out = data.copy()
    for col in ("unit_price", "unit_cost", "revenue", "cost", "profit"):
        out[col + "_inr"] = out.pop(col + "_paise") / MONEY
    out["order_date"] = out.order_date.dt.strftime("%Y-%m-%d")
    return out

def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--seed", action="store_true", help="Initialize database if not already populated")
    group.add_argument("--reset-demo", action="store_true", help="Replace database with fictional demo data")
    group.add_argument("--import-csv", type=Path, help="Replace dataset with a validated CSV")
    args = parser.parse_args()
    if args.seed:
        print("Database ready:", initialize(args.db))
    elif args.reset_demo:
        replace_dataset(args.db, generated_rows(), "Synthetic demo data (2025)")
        print("Replaced with synthetic demo data")
    else:
        try:
            count = import_csv(args.db, args.import_csv)
        except ValueError as exc:
            parser.error(str(exc))
        print(f"Imported {count} orders into {args.db}")

if __name__ == "__main__":
    main()
