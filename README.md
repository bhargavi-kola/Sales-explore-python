# Sales Explorer — Python / SQL / Streamlit

A portfolio **learning project** that turns transactional sales records into an interactive KPI and performance dashboard. It demonstrates Python, Pandas, relational-data querying, filters, ETL validation, visualization, and regression testing. It does not use real customer or employer data.

> Attribution: the initial implementation and study guide were generated with AI assistance. To use this as a personal portfolio project, first run it, study it, make and test meaningful changes yourself, and document those contributions. Do not present the starter code or synthetic data as independent professional experience.

## Features

- 1,800 deterministically generated fictional transactions for 2025; INR amounts; integer paise storage for monetary accuracy.
- Date, region, sales channel, and category filters use parameterized SQLite statements.
- Revenue, gross profit, order count, gross margin, units, and average order value.
- Monthly trend, region/category performance, product ranking, channel mix.
- Download filtered transactions as CSV. Validated CSV ingestion and atomic database replacement.
- Tests for known KPI totals, filter combinations, SQL injection-like input, import validation, idempotent seeding, and Streamlit UI rendering/filtering.

## Run locally (Python 3.10+)

From the project directory:

Linux/macOS:
    
    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m streamlit run app.py

Windows PowerShell:
    
    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python -m streamlit run app.py

Open the local URL printed by Streamlit. Data is created in data/sales.sqlite3 on first use. No account, external API, or credentials are required. By default the app binds as Streamlit config dictates; use --server.address 127.0.0.1 for local-only access.

Run tests from the same project directory:

    python -m unittest discover -s tests -v

## Data pipeline

- analytics.py owns schema, deterministic sample generation, ingestion, SQL query and Pandas aggregations.
- app.py composes those reusable functions into a dashboard with shared filters and export.
- tests/ verifies the library and actual Streamlit user-facing entry point.
- data/sales.sqlite3 is generated locally and ignored by Git.

Relationship: each sales row is one independent order (one primary key). A production system with multi-line orders would normalize orders, customers, and products into separate tables; a simple transaction table is appropriate for this learning scope.

CSV import:

    python analytics.py --db data/sales.sqlite3 --import-csv sample_import.csv

CSV header (exact columns, order may differ):

    order_id,order_date,region,channel,category,product,quantity,unit_price_paise,unit_cost_paise
    SAMPLE-001,2025-01-01,South,Online,Electronics,Wireless mouse,2,89900,46000

The import **replaces** the existing local dataset only after every row validates. Dates are YYYY-MM-DD, IDs unique, quantities positive integers, and prices/costs nonnegative integer paise. Back up important data first. Reset to synthetic records when finished:

    python analytics.py --reset-demo

The dashboard uses the default database unless the SALES_DB environment variable specifies a different path. Do not publish private datasets or secrets.

## Interview guide

1. Why SQLite? Local reproducibility, SQL semantics and no server. Production scale may call for PostgreSQL, indexes, and connection pooling.
2. Why use placeholders rather than string interpolation? Prepared statement parameters preserve values as data and defend against SQL injection. Dynamic grouping identifiers come from a hard-coded allowlist.
3. Why use paise integers? Financial arithmetic stays exact at the stored unit. Conversion for chart/metrics occurs at display time.
4. What is gross margin? Gross profit divided by revenue × 100. This is not net profit because operating expenses are absent.
5. How is the dataset validated? CSV headers, required values, date format, unique order IDs, quantity and money ranges; all validation occurs before transaction replacement.
6. Why no data leakage? The dashboard is descriptive, not predictive. Data source is explicitly synthetic. Do not claim business impact from fictitious records.
7. What changes if one order contains several products? Separate order and order-line rows, aggregate distinct order IDs carefully for average order value.

## Learn by extending this starter

Complete at least these tasks, add a test for each, and document your work in your commit messages before citing the project as your own learning work:

- Add a period comparison for current vs previous quarter and proof of correct date boundaries.
- Create a product-level table including profit and margin; handle zero revenue.
- Add a unit-cost anomaly report and a test with negative profit.
- Normalize the schema into order and product tables and compare KPI correctness.
- Improve chart labels or add a filter-clear button; demonstrate behavior in a screenshot.

After you have implemented, run, and understood the project, a truthful résumé bullet might read: "Built and extended an AI-assisted Python/SQLite analytics dashboard with parameterized filters, tested KPI calculations and CSV export; implemented [your actual contribution]." Include only the features you personally understand and can explain.

## Limitations

Synthetic single-line orders; no authentication, customer data, access controls, tax/shipping, production deployment, forecasting, or claims of actual sales results. Dashboard calculations use integer paise but chart values use floating-point display. Sample dataset is deliberately small.
