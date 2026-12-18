"""Generate 90 days of synthetic AWS CUR, Azure Cost Management, and DAU datasets."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
NUM_DAYS = 90
END_DATE = date(2026, 12, 18)
START_DATE = END_DATE - timedelta(days=NUM_DAYS - 1)

AWS_TARGET_ROWS = 15_000
AZURE_TARGET_ROWS = 10_000

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

ENVIRONMENTS = ("prod", "staging", "dev")
ENV_WEIGHTS = (0.62, 0.22, 0.16)
ENV_COST_FACTOR = {"prod": 1.0, "staging": 0.34, "dev": 0.18}

# Specific dates and multipliers for synthetic infrastructure cost spikes.
AWS_ANOMALIES: dict[tuple[date, str, str], float] = {
    (date(2026, 10, 14), "prod", "AmazonEC2"): 3.4,
    (date(2026, 11, 11), "prod", "AmazonRDS"): 3.8,
    (date(2026, 12, 5), "prod", "AmazonEC2"): 3.1,
    (date(2026, 12, 5), "prod", "AmazonRDS"): 2.6,
}

AZURE_ANOMALIES: dict[tuple[date, str, str], float] = {
    (date(2026, 11, 24), "prod", "Virtual Machines"): 3.2,
    (date(2026, 11, 24), "prod", "Azure Kubernetes Service"): 2.5,
}


@dataclass(frozen=True)
class AwsUsageSpec:
    product_code: str
    usage_type_suffix: str
    pricing_unit: str
    unit_rate: float
    base_quantity: float


AWS_CATALOG: tuple[AwsUsageSpec, ...] = (
    AwsUsageSpec("AmazonEC2", "BoxUsage:m5.xlarge", "Hrs", 0.192, 58.0),
    AwsUsageSpec("AmazonEC2", "BoxUsage:c5.2xlarge", "Hrs", 0.340, 42.0),
    AwsUsageSpec("AmazonEC2", "BoxUsage:r5.large", "Hrs", 0.126, 48.0),
    AwsUsageSpec("AmazonEC2", "EBS:VolumeUsage.gp3", "GB-Mo", 0.080, 180.0),
    AwsUsageSpec("AmazonRDS", "InstanceUsage:db.r5.xlarge", "Hrs", 0.500, 26.0),
    AwsUsageSpec("AmazonRDS", "InstanceUsage:db.m5.large", "Hrs", 0.171, 34.0),
    AwsUsageSpec("AmazonRDS", "RDS:GP3-Storage", "GB-Mo", 0.115, 140.0),
    AwsUsageSpec("AmazonS3", "TimedStorage-ByteHrs", "GB-Mo", 0.023, 620.0),
    AwsUsageSpec("AmazonS3", "Requests-Tier1", "Requests", 0.005, 420.0),
    AwsUsageSpec("AmazonS3", "DataTransfer-Out-Bytes", "GB", 0.090, 75.0),
    AwsUsageSpec("AWSLambda", "Lambda-GB-Second", "Lambda-GB-Second", 0.00001667, 260_000.0),
    AwsUsageSpec("AWSLambda", "Request", "Requests", 0.0000002, 1_400_000.0),
    AwsUsageSpec("AmazonEKS", "AmazonEKS-Hours:perCluster", "Hrs", 0.100, 24.0),
    AwsUsageSpec("AmazonEKS", "Fargate-vCPU-Hours:perCPU", "Hrs", 0.04048, 130.0),
)

AWS_REGIONS: tuple[tuple[str, str, float], ...] = (
    ("us-east-1", "USE1", 0.45),
    ("us-west-2", "USW2", 0.28),
    ("eu-west-1", "EU", 0.17),
    ("ap-south-1", "APS1", 0.10),
)


@dataclass(frozen=True)
class AzureMeterSpec:
    category: str
    subcategory: str
    unit_of_measure: str
    unit_rate: float
    base_quantity: float


AZURE_CATALOG: tuple[AzureMeterSpec, ...] = (
    AzureMeterSpec("Virtual Machines", "Dv4/Dsv4 Series", "1 Hour", 0.192, 46.0),
    AzureMeterSpec("Virtual Machines", "Ev4/Esv4 Series", "1 Hour", 0.252, 34.0),
    AzureMeterSpec("Virtual Machines", "Standard SSD Managed Disks", "1 GB/Month", 0.075, 160.0),
    AzureMeterSpec("SQL Database", "Single Database General Purpose", "1 vCore Hour", 0.340, 24.0),
    AzureMeterSpec("SQL Database", "Elastic Pool Business Critical", "1 vCore Hour", 0.680, 14.0),
    AzureMeterSpec("Storage", "Blob Storage Hot LRS", "1 GB/Month", 0.0184, 520.0),
    AzureMeterSpec("Storage", "Blob Storage Cool GRS", "1 GB/Month", 0.020, 280.0),
    AzureMeterSpec("Storage", "Blob Operations", "10K Transactions", 0.004, 310.0),
    AzureMeterSpec("Azure Kubernetes Service", "AKS Node Pool D4s_v5", "1 Hour", 0.192, 38.0),
    AzureMeterSpec("Azure Kubernetes Service", "AKS Standard Tier Control Plane", "1 Hour", 0.100, 24.0),
)

AZURE_LOCATIONS: tuple[tuple[str, float], ...] = (
    ("eastus", 0.44),
    ("westus2", 0.28),
    ("westeurope", 0.18),
    ("centralindia", 0.10),
)

AZURE_TEAMS = ("core-platform", "data-eng", "ml-ops", "growth")


def _seasonality_factor(current_date: date, env: str) -> float:
    """Return weekday/weekend demand multiplier adjusted by environment."""
    is_weekend = current_date.weekday() >= 5
    if not is_weekend:
        return 1.0
    return {"prod": 0.92, "staging": 0.68, "dev": 0.45}[env]


def _daily_row_counts(total_rows: int, num_days: int) -> list[int]:
    """Split target row count evenly across all days in the window."""
    base, remainder = divmod(total_rows, num_days)
    return [base + (1 if idx < remainder else 0) for idx in range(num_days)]


def generate_daily_active_users(rng: np.random.Generator) -> pd.DataFrame:
    """Generate 90 days of DAU, tier breakdown, and API request volume."""
    rows: list[dict[str, object]] = []

    for day_idx in range(NUM_DAYS):
        current_date = START_DATE + timedelta(days=day_idx)
        growth = 1.0 + 0.38 * (day_idx / (NUM_DAYS - 1))
        weekday_mult = 0.88 if current_date.weekday() >= 5 else 1.04
        promo_boost = 1.18 if current_date == date(2026, 12, 5) else 1.0

        total_dau = int(round(36_500 * growth * weekday_mult * promo_boost * rng.normal(1.0, 0.025)))
        premium_share = min(0.24, 0.18 + 0.035 * (day_idx / (NUM_DAYS - 1)) + rng.normal(0.0, 0.004))
        premium_users = int(round(total_dau * premium_share))
        free_tier_users = total_dau - premium_users

        api_requests = int(
            round(
                premium_users * rng.uniform(72.0, 84.0)
                + free_tier_users * rng.uniform(20.0, 26.0)
            )
        )

        rows.append(
            {
                "date": current_date.isoformat(),
                "total_dau": total_dau,
                "premium_users": premium_users,
                "free_tier_users": free_tier_users,
                "api_requests_count": api_requests,
            }
        )

    return pd.DataFrame(rows)


def generate_aws_cur(rng: np.random.Generator, dau_df: pd.DataFrame) -> pd.DataFrame:
    """Generate ~15,000 rows matching AWS Cost and Usage Report columns."""
    rows: list[dict[str, object]] = []
    counts_per_day = _daily_row_counts(AWS_TARGET_ROWS, NUM_DAYS)
    region_names = [r[0] for r in AWS_REGIONS]
    region_prefixes = {r[0]: r[1] for r in AWS_REGIONS}
    region_probs = [r[2] for r in AWS_REGIONS]

    base_dau = float(dau_df["total_dau"].iloc[0])

    for day_idx, row_count in enumerate(counts_per_day):
        current_date = START_DATE + timedelta(days=day_idx)
        demand_scale = 0.65 + 0.35 * (float(dau_df["total_dau"].iloc[day_idx]) / base_dau)

        env_choices = rng.choice(ENVIRONMENTS, size=row_count, p=ENV_WEIGHTS)
        region_choices = rng.choice(region_names, size=row_count, p=region_probs)
        spec_indices = rng.integers(0, len(AWS_CATALOG), size=row_count)
        hour_choices = rng.choice((0, 6, 12, 18), size=row_count)

        for i in range(row_count):
            env = str(env_choices[i])
            region = str(region_choices[i])
            spec = AWS_CATALOG[int(spec_indices[i])]
            hour = int(hour_choices[i])

            spike = AWS_ANOMALIES.get((current_date, env, spec.product_code), 1.0)
            season = _seasonality_factor(current_date, env)
            noise = float(rng.lognormal(mean=0.0, sigma=0.14))

            usage_amount = round(
                spec.base_quantity * ENV_COST_FACTOR[env] * demand_scale * season * spike * noise,
                4,
            )
            unblended_cost = round(usage_amount * spec.unit_rate, 4)
            blended_cost = round(unblended_cost * float(rng.uniform(0.92, 0.99)), 4)

            rows.append(
                {
                    "line_item_usage_start_date": f"{current_date.isoformat()}T{hour:02d}:00:00Z",
                    "line_item_product_code": spec.product_code,
                    "line_item_usage_type": f"{region_prefixes[region]}-{spec.usage_type_suffix}",
                    "product_region": region,
                    "line_item_unblended_cost": unblended_cost,
                    "line_item_blended_cost": blended_cost,
                    "pricing_unit": spec.pricing_unit,
                    "line_item_usage_amount": usage_amount,
                    "resource_tags_user_environment": env,
                }
            )

    return pd.DataFrame(rows)


def generate_azure_billing(rng: np.random.Generator, dau_df: pd.DataFrame) -> pd.DataFrame:
    """Generate ~10,000 rows matching Azure Cost Management export columns."""
    rows: list[dict[str, object]] = []
    counts_per_day = _daily_row_counts(AZURE_TARGET_ROWS, NUM_DAYS)
    loc_names = [loc[0] for loc in AZURE_LOCATIONS]
    loc_probs = [loc[1] for loc in AZURE_LOCATIONS]

    base_dau = float(dau_df["total_dau"].iloc[0])

    for day_idx, row_count in enumerate(counts_per_day):
        current_date = START_DATE + timedelta(days=day_idx)
        demand_scale = 0.65 + 0.35 * (float(dau_df["total_dau"].iloc[day_idx]) / base_dau)

        env_choices = rng.choice(ENVIRONMENTS, size=row_count, p=ENV_WEIGHTS)
        loc_choices = rng.choice(loc_names, size=row_count, p=loc_probs)
        spec_indices = rng.integers(0, len(AZURE_CATALOG), size=row_count)
        team_choices = rng.choice(AZURE_TEAMS, size=row_count)

        for i in range(row_count):
            env = str(env_choices[i])
            location = str(loc_choices[i])
            spec = AZURE_CATALOG[int(spec_indices[i])]
            team = str(team_choices[i])

            spike = AZURE_ANOMALIES.get((current_date, env, spec.category), 1.0)
            season = _seasonality_factor(current_date, env)
            noise = float(rng.lognormal(mean=0.0, sigma=0.14))

            quantity = round(
                spec.base_quantity * ENV_COST_FACTOR[env] * demand_scale * season * spike * noise,
                4,
            )
            cost = round(quantity * spec.unit_rate, 4)
            tags = json.dumps({"env": env, "team": team}, separators=(",", ":"))

            rows.append(
                {
                    "Date": current_date.isoformat(),
                    "MeterCategory": spec.category,
                    "MeterSubCategory": spec.subcategory,
                    "ResourceLocation": location,
                    "CostInBillingCurrency": cost,
                    "Quantity": quantity,
                    "UnitOfMeasure": spec.unit_of_measure,
                    "Tags": tags,
                }
            )

    return pd.DataFrame(rows)


def main() -> None:
    """Generate all sample datasets in data/raw/ and print a verification summary."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    dau_df = generate_daily_active_users(rng)
    aws_df = generate_aws_cur(rng, dau_df)
    azure_df = generate_azure_billing(rng, dau_df)

    outputs = {
        "aws_cur_billing.csv": aws_df,
        "azure_billing.csv": azure_df,
        "daily_active_users.csv": dau_df,
    }

    total_bytes = 0
    print(f"Generated FinOpsFlow datasets ({START_DATE} to {END_DATE}, {NUM_DAYS} days):")
    for filename, df in outputs.items():
        out_path = RAW_DIR / filename
        df.to_csv(out_path, index=False)
        size_bytes = out_path.stat().st_size
        total_bytes += size_bytes
        print(f"  - {out_path.name}: {len(df):,} rows ({size_bytes / 1024:.1f} KB)")

    print(f"Total raw dataset size: {total_bytes / (1024 * 1024):.2f} MB")


if __name__ == "__main__":
    main()
