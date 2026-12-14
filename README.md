# FinOpsFlow — Cloud Cost Intelligence & Unit Economics Engine

**FinOpsFlow** is a cloud cost intelligence and unit economics engine that ingests billing and usage telemetry into an analytical lakehouse, models cost allocation and unit metrics, detects anomalous spend spikes, and serves actionable insights via an API and interactive dashboard.

---

## Problem Statement

Engineering and finance teams often struggle to connect cloud infrastructure bills to business outcomes:

- **Opaque Cloud Spend:** Raw billing exports are massive, fragmented across services/tags, and difficult to query quickly.
- **Missing Unit Economics:** Teams track total monthly spend without knowing cost per customer, API request, tenant, or deployment.
- **Delayed Anomaly Detection:** Runaway clusters, misconfigured autoscaling, or orphaned resources are frequently discovered weeks later on the invoice.

FinOpsFlow transforms raw cloud billing and usage data into queryable Parquet tables in DuckDB, applies dbt transformations for unit-economics modeling, flags anomalies with machine learning, and exposes everything through FastAPI and React.

---

## Architecture

FinOpsFlow separates raw storage, analytical modeling, anomaly detection, serving APIs, and visualization:

```text
+-------------------+       +------------------------+       +----------------------+
|  data/raw/        | ----> |  ingestion/            | ----> |  data/parquet/       |
|  Raw Billing Data |       |  Pandas + PyArrow ETL  |       |  Columnar Lakehouse  |
+-------------------+       +------------------------+       +----------------------+
                                                                        |
                                                                        v
+-------------------+       +------------------------+       +----------------------+
|  frontend/        | <---- |  api/                  | <---- |  dbt_models/         |
|  React Dashboard  |       |  FastAPI + DuckDB API  |       |  dbt-duckdb Models   |
+-------------------+       +------------------------+       +----------------------+
                                       ^
                                       |
                            +------------------------+
                            |  anomaly/              |
                            |  scikit-learn Detector |
                            +------------------------+
```

### Repository Layout

- `data/raw/` — Raw cloud billing, usage, and business-metric datasets prior to processing.
- `data/parquet/` — Optimized Parquet files queried by DuckDB and downstream pipelines.
- `ingestion/` — Python ingestion pipelines (`pandas`, `pyarrow`, `duckdb`) converting raw billing exports into Parquet.
- `dbt_models/` — `dbt-core` and `dbt-duckdb` SQL models transforming cost tables into service, team, and unit-economics metrics.
- `anomaly/` — Spend anomaly detection using `scikit-learn` to flag abnormal cost spikes and drift.
- `api/` — `FastAPI` + `uvicorn` backend exposing cost breakdowns, unit economics, and anomaly endpoints.
- `frontend/` — React web interface for exploring cloud spend, unit economics, and cost anomalies.

---

## Tech Stack

- **Analytical Lakehouse & ETL:** DuckDB, PyArrow, Pandas
- **Data Modeling:** dbt (`dbt-core`, `dbt-duckdb`)
- **Anomaly Detection:** scikit-learn
- **Backend API:** Python, FastAPI, Uvicorn, Requests
- **Frontend:** Node.js, React

---

## Local Setup

### Prerequisites

- Python 3.10+
- Git
- Node.js & npm (for the frontend, once initialized)

### Setup Python Environment

1. Clone the repository and navigate to the project root:

   ```bash
   git clone https://github.com/Vaishnavi45-code/FinOpsFlow.git
   cd FinOpsFlow
   ```

2. Create and activate a virtual environment:

   **Windows (PowerShell):**
   ```powershell
   python -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

   **Windows (Git Bash):**
   ```bash
   python -m venv venv
   source venv/Scripts/activate
   ```

   **macOS / Linux:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. Install Python dependencies:

   ```bash
   pip install -r requirements.txt
   ```
