"""Normalize AWS CUR and Azure Cost Management CSVs into unified FOCUS 1.0 Parquet."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
PARQUET_DIR = BASE_DIR / "data" / "parquet"

AWS_CSV_PATH = RAW_DIR / "aws_cur_billing.csv"
AZURE_CSV_PATH = RAW_DIR / "azure_billing.csv"
OUTPUT_PARQUET_PATH = PARQUET_DIR / "unified_focus_billing.parquet"

FOCUS_COLUMNS = [
    "ChargePeriodStart",
    "ProviderName",
    "ServiceName",
    "RegionName",
    "EffectiveCost",
    "BilledCost",
    "ConsumedQuantity",
    "ConsumedUnit",
    "Environment",
]

FOCUS_SCHEMA = pa.schema(
    [
        pa.field("ChargePeriodStart", pa.string(), nullable=False),
        pa.field("ProviderName", pa.string(), nullable=False),
        pa.field("ServiceName", pa.string(), nullable=False),
        pa.field("RegionName", pa.string(), nullable=False),
        pa.field("EffectiveCost", pa.float64(), nullable=False),
        pa.field("BilledCost", pa.float64(), nullable=False),
        pa.field("ConsumedQuantity", pa.float64(), nullable=False),
        pa.field("ConsumedUnit", pa.string(), nullable=False),
        pa.field("Environment", pa.string(), nullable=False),
    ]
)


def _extract_azure_env(raw_tags: object) -> str:
    """Parse environment ('prod', 'staging', 'dev') from an Azure JSON Tags string."""
    if not isinstance(raw_tags, str) or not raw_tags.strip():
        return "unknown"
    try:
        parsed = json.loads(raw_tags)
    except json.JSONDecodeError:
        return "unknown"
    if not isinstance(parsed, dict):
        return "unknown"

    for key in ("env", "environment", "Environment", "ENV"):
        value = parsed.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip().lower()
    return "unknown"


def _normalize_date_series(series: pd.Series, *, utc: bool = False) -> pd.Series:
    """Standardize date or timestamp strings into YYYY-MM-DD format."""
    parsed = pd.to_datetime(series, utc=utc, errors="coerce")
    return parsed.dt.strftime("%Y-%m-%d")


def normalize_aws_cur(csv_path: Path) -> pd.DataFrame:
    """Read AWS CUR CSV and map columns into the FOCUS 1.0 schema."""
    df = pd.read_csv(csv_path)
    return pd.DataFrame(
        {
            "ChargePeriodStart": _normalize_date_series(df["line_item_usage_start_date"], utc=True),
            "ProviderName": "AWS",
            "ServiceName": df["line_item_product_code"].astype(str).str.strip(),
            "RegionName": df["product_region"].astype(str).str.strip(),
            "EffectiveCost": pd.to_numeric(df["line_item_unblended_cost"], errors="coerce").astype("float64"),
            "BilledCost": pd.to_numeric(df["line_item_blended_cost"], errors="coerce").astype("float64"),
            "ConsumedQuantity": pd.to_numeric(df["line_item_usage_amount"], errors="coerce").astype("float64"),
            "ConsumedUnit": df["pricing_unit"].astype(str).str.strip(),
            "Environment": (
                df["resource_tags_user_environment"]
                .fillna("unknown")
                .astype(str)
                .str.strip()
                .str.lower()
            ),
        },
        columns=FOCUS_COLUMNS,
    )


def normalize_azure_billing(csv_path: Path) -> pd.DataFrame:
    """Read Azure Cost Management CSV and map columns into the FOCUS 1.0 schema."""
    df = pd.read_csv(csv_path)
    cost = pd.to_numeric(df["CostInBillingCurrency"], errors="coerce").astype("float64")
    return pd.DataFrame(
        {
            "ChargePeriodStart": _normalize_date_series(df["Date"], utc=False),
            "ProviderName": "Azure",
            "ServiceName": df["MeterCategory"].astype(str).str.strip(),
            "RegionName": df["ResourceLocation"].astype(str).str.strip(),
            "EffectiveCost": cost,
            "BilledCost": cost,
            "ConsumedQuantity": pd.to_numeric(df["Quantity"], errors="coerce").astype("float64"),
            "ConsumedUnit": df["UnitOfMeasure"].astype(str).str.strip(),
            "Environment": df["Tags"].map(_extract_azure_env),
        },
        columns=FOCUS_COLUMNS,
    )


def write_focus_parquet(df: pd.DataFrame, output_path: Path) -> None:
    """Write unified FOCUS 1.0 DataFrame to compressed Parquet using PyArrow."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pandas(df, schema=FOCUS_SCHEMA, preserve_index=False)
    pq.write_table(table, output_path, compression="snappy")


def print_summary(
    aws_df: pd.DataFrame,
    azure_df: pd.DataFrame,
    unified_df: pd.DataFrame,
    output_path: Path,
) -> None:
    """Print row counts, cost totals, and null-value diagnostics."""
    null_counts = unified_df.isna().sum()
    total_nulls = int(null_counts.sum())
    total_effective_cost = float(unified_df["EffectiveCost"].sum())
    aws_effective_cost = float(aws_df["EffectiveCost"].sum())
    azure_effective_cost = float(azure_df["EffectiveCost"].sum())
    parquet_kb = output_path.stat().st_size / 1024

    print("FOCUS 1.0 Normalization Summary")
    print("=" * 40)
    print(f"AWS row count        : {len(aws_df):,}")
    print(f"Azure row count      : {len(azure_df):,}")
    print(f"Total unified rows   : {len(unified_df):,}")
    print(f"AWS EffectiveCost    : ${aws_effective_cost:,.2f}")
    print(f"Azure EffectiveCost  : ${azure_effective_cost:,.2f}")
    print(f"Total EffectiveCost  : ${total_effective_cost:,.2f}")
    print(f"Output Parquet       : {output_path} ({parquet_kb:.1f} KB)")
    if total_nulls == 0:
        print("Null values check    : PASS (0 nulls across all columns)")
    else:
        print(f"Null values check    : WARNING ({total_nulls} nulls detected)")
        for col, cnt in null_counts.items():
            if cnt > 0:
                print(f"  - {col}: {int(cnt)}")


def main() -> None:
    """Execute FOCUS 1.0 normalization pipeline and save unified Parquet dataset."""
    aws_df = normalize_aws_cur(AWS_CSV_PATH)
    azure_df = normalize_azure_billing(AZURE_CSV_PATH)

    unified_df = pd.concat([aws_df, azure_df], ignore_index=True)
    unified_df = unified_df.sort_values(
        by=["ChargePeriodStart", "ProviderName", "ServiceName", "Environment"],
        kind="mergesort",
    ).reset_index(drop=True)

    write_focus_parquet(unified_df, OUTPUT_PARQUET_PATH)
    print_summary(aws_df, azure_df, unified_df, OUTPUT_PARQUET_PATH)


if __name__ == "__main__":
    main()
