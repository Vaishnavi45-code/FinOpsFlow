"""Load unified FOCUS 1.0 Parquet and DAU CSV data into a local DuckDB OLAP database."""

from __future__ import annotations

import time
from pathlib import Path

import duckdb
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
PARQUET_PATH = BASE_DIR / "data" / "parquet" / "unified_focus_billing.parquet"
DAU_CSV_PATH = BASE_DIR / "data" / "raw" / "daily_active_users.csv"
DB_PATH = BASE_DIR / "data" / "finops.duckdb"

BENCHMARK_QUERIES: tuple[tuple[str, str, int | None], ...] = (
    (
        "Benchmark 1: Total EffectiveCost by ProviderName (AWS vs Azure)",
        """
        SELECT
            ProviderName,
            COUNT(*) AS line_items,
            ROUND(SUM(EffectiveCost), 2) AS total_effective_cost,
            ROUND(SUM(BilledCost), 2) AS total_billed_cost
        FROM focus_billing
        GROUP BY ProviderName
        ORDER BY total_effective_cost DESC
        """,
        None,
    ),
    (
        "Benchmark 2: Top 5 Most Expensive ServiceNames Overall",
        """
        SELECT
            ServiceName,
            ProviderName,
            COUNT(*) AS line_items,
            ROUND(SUM(EffectiveCost), 2) AS total_effective_cost
        FROM focus_billing
        GROUP BY ServiceName, ProviderName
        ORDER BY total_effective_cost DESC
        LIMIT 5
        """,
        None,
    ),
    (
        "Benchmark 3: Daily Total Cloud Spend Ordered by ChargePeriodStart",
        """
        SELECT
            ChargePeriodStart,
            COUNT(*) AS line_items,
            ROUND(SUM(EffectiveCost), 2) AS daily_effective_cost,
            ROUND(SUM(BilledCost), 2) AS daily_billed_cost
        FROM focus_billing
        GROUP BY ChargePeriodStart
        ORDER BY ChargePeriodStart ASC
        """,
        10,
    ),
)


def load_tables(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Create or replace focus_billing and daily_active_users tables in DuckDB."""
    if not PARQUET_PATH.exists():
        raise FileNotFoundError(f"Missing Parquet file: {PARQUET_PATH}")
    if not DAU_CSV_PATH.exists():
        raise FileNotFoundError(f"Missing DAU CSV file: {DAU_CSV_PATH}")

    con.execute(
        """
        CREATE OR REPLACE TABLE focus_billing AS
        SELECT
            * REPLACE (CAST(ChargePeriodStart AS DATE) AS ChargePeriodStart)
        FROM read_parquet(?)
        """,
        [PARQUET_PATH.as_posix()],
    )

    con.execute(
        """
        CREATE OR REPLACE TABLE daily_active_users AS
        SELECT *
        FROM read_csv_auto(?, header = true)
        """,
        [DAU_CSV_PATH.as_posix()],
    )

    con.execute("CHECKPOINT")

    focus_count = int(con.execute("SELECT COUNT(*) FROM focus_billing").fetchone()[0])
    dau_count = int(con.execute("SELECT COUNT(*) FROM daily_active_users").fetchone()[0])
    return {"focus_billing": focus_count, "daily_active_users": dau_count}


def run_benchmark(
    con: duckdb.DuckDBPyConnection,
    title: str,
    sql: str,
    preview_rows: int | None = None,
) -> pd.DataFrame:
    """Execute a DuckDB SQL query, measure latency in ms, and print sample output."""
    start = time.perf_counter()
    df = con.execute(sql).fetchdf()
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    print(f"\n{title}")
    print("-" * len(title))
    print(f"Execution time: {elapsed_ms:.2f} ms | Rows returned: {len(df)}")
    display_df = df.head(preview_rows) if preview_rows is not None else df
    print(display_df.to_string(index=False))
    if preview_rows is not None and len(df) > preview_rows:
        print(f"... ({len(df) - preview_rows} more rows; last row shown below)")
        print(df.tail(1).to_string(index=False, header=False))
    return df


def main() -> None:
    """Initialize DuckDB database, load OLAP tables, and run analytical benchmarks."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    load_start = time.perf_counter()

    with duckdb.connect(str(DB_PATH)) as con:
        counts = load_tables(con)
        load_ms = (time.perf_counter() - load_start) * 1000.0

        print("DuckDB OLAP Load Summary")
        print("=" * 40)
        print(f"Database path        : {DB_PATH}")
        print(f"Load duration        : {load_ms:.2f} ms")
        for table_name, row_count in counts.items():
            print(f"Table {table_name:<19}: {row_count:,} rows")

        for title, sql, preview_rows in BENCHMARK_QUERIES:
            run_benchmark(con, title, sql, preview_rows)

    db_size_kb = DB_PATH.stat().st_size / 1024.0
    print(f"\nDuckDB database size : {db_size_kb:.1f} KB ({db_size_kb / 1024.0:.2f} MB)")


if __name__ == "__main__":
    main()
