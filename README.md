# DataPact — Automated Data Contract & Lineage Gateway

**DataPact** is an automated data contract enforcement and SQL lineage gateway designed to prevent silent schema drift and breaking downstream pipeline failures before SQL changes reach production.

---

## Problem Statement

Modern data platforms evolve rapidly through SQL migrations and ad-hoc schema changes. Without automated governance:

- **Silent Breaking Changes:** Dropping, renaming, or altering column types in upstream tables frequently breaks downstream dashboards, ML features, and ETL jobs.
- **Disconnected Documentation:** Static wikis and spreadsheets quickly fall out of sync with actual database schemas and dependencies.
- **Late Failure Detection:** Schema mismatches are typically discovered in production after pipelines fail rather than during code review.

DataPact solves this by treating schemas as versioned **YAML data contracts** and acting as a **gateway** that parses SQL migrations, maps column/table lineage, and blocks unapproved breaking changes in CI/CD.

---

## Architecture

DataPact connects declarative contract definitions, a centralized metadata registry, a SQL-aware CLI, CI/CD automation, and a visual lineage dashboard:

```text
+-------------------+       +------------------------+       +----------------------+
|  contracts/       | ----> |  cli/                  | ----> |  registry/           |
|  YAML Contracts   |       |  SQL Parser & Checker  |       |  FastAPI + SQLAlchemy |
+-------------------+       +------------------------+       +----------------------+
                                       ^                                |
                                       |                                v
                            +------------------------+       +----------------------+
                            |  .github/workflows/    |       |  frontend/           |
                            |  PR Migration Gate     |       |  React Lineage UI    |
                            +------------------------+       +----------------------+
```

### Repository Layout

- `contracts/` — Declarative YAML data contracts specifying datasets, schema definitions, owners, and compatibility rules.
- `registry/` — FastAPI service backed by SQLAlchemy for storing contract versions, table schemas, and upstream/downstream lineage metadata.
- `cli/` — Command-line gateway tool using `sqlparse` and `click` to analyze SQL migrations, extract lineage, and validate changes against the registry.
- `migrations/` — SQL migration files validated by DataPact prior to deployment.
- `frontend/` — React web interface for exploring dataset contracts, schema versions, and interactive lineage graphs.
- `.github/workflows/` — GitHub Actions workflows for automated pull-request contract and lineage verification.

---

## Tech Stack

- **Backend API & Registry:** Python, FastAPI, Uvicorn, SQLAlchemy, Pydantic
- **CLI & SQL Analysis:** Click, `sqlparse`, PyYAML, Requests
- **Frontend:** Node.js, React
- **Automation:** GitHub Actions

---

## Local Setup

### Prerequisites

- Python 3.10+
- Git
- Node.js & npm (for the frontend, once initialized)

### Setup Python Environment

1. Clone the repository and navigate to the project root:

   ```bash
   git clone <repository-url>
   cd <repository-directory>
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
