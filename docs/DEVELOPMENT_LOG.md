# Development Log — Business Sales & Performance Analytics System

**Runtime Target:** Python 3.13.2 | PostgreSQL 18 (`postgresql-x64-18`)

---

## Core Design Principles & Additional Requirements
1. **Proper Date Dimension (`dim_date`)**: Dedicated PostgreSQL date dimension table supporting fiscal/calendar time intelligence and Power BI relationships.
2. **Data Validation & Quality Checks**: Comprehensive schema constraints + Python validation/cleaning pipeline with dedicated dirty-data test set.
3. **Customer Metrics**: Customer retention rate, repeat purchase rate, CLV, and 5-tier RFM segmentation.
4. **Dynamic Business Insights**: Generated programmatically from live database aggregations.
5. **Immutable Raw Data**: Raw datasets under `data/raw/` are never overwritten during cleaning; cleaned outputs go to `data/processed/`.
6. **Cross-Layer KPI Consistency**: Single revenue & profit definition shared across SQL views, Python KPI engine, and Streamlit UI.
7. **Compatibility**: Verified against Python 3.13.2 and PostgreSQL 18.
8. **Credential Security**: Environment-based credentials via `.env`, `.env.example`, and masked connection summaries.
9. **Phase-Gate Testing**: Every major component tested before advancing.
10. **Development Traceability**: Maintained in this log after every phase.

---

## Phase Status Tracker

| Phase | Scope | Status | Verification |
|---|---|---|---|
| Phase 1 | Project scaffolding, `.env.example`, `.gitignore`, `requirements.txt`, `config/settings.py`, dependency install | **Completed** | `pytest tests/test_config.py` (18/18 passed) |
| Phase 2 | PostgreSQL schema (`dim_date` + 5 core tables), ER diagram, `database/connection.py` | **Completed** | `python -m database.connection --check` + `pytest` (28/28 passed, 0 skipped) |
| Phase 3 | Synthetic dataset generation (>=1k customers, >=100 products, >=10k orders, >=20k details, payments), dirty dataset, data dictionary, DB seeding | **Completed** | `python -m database.seed_data --sync` + `pytest` (37/37 passed, 0 skipped) |
| Phase 4 | 40+ SQL business queries (`sql/*.sql`) + analytical views (`database/views.sql`) | **Completed** | 45/45 queries + 8 views + SQL-vs-Python parity (`pytest`: 42/42 passed) |
| Phase 5 | Python analytics engine (`analytics/*.py`: extraction, cleaning, EDA, KPIs, sales, products, customers/RFM, dynamic insights, PDF/CSV reports) | **Completed** | `python -m analytics.report_generator` + `pytest` (44/44 passed) |
| Phase 6 | 7-page Streamlit BI application (`app.py`, `pages/*.py`, `utils/*.py`) | **Completed** | `AppTest` 7-page boot + local server HTTP 200 + `pytest` (48/48 passed) |
| Phase 7 | Power BI integration docs, data model, Date table, DAX measures (`powerbi/*.md`) | Pending | Cross-check against DB views |
| Phase 8 | End-to-end automated test suite (`tests/test_database.py`, `tests/test_analytics.py`, `tests/test_kpis.py`) | Pending | Full `pytest` pass |
| Phase 9 | Comprehensive `README.md`, business insights summary, final verification | Pending | Final link & command audit |

---

## Phase 6 Log (2026-12-13)
- **Completed**:
  - Created `.streamlit/config.toml` and UI utilities ([helpers.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/utils/helpers.py), [filters.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/utils/filters.py), [charts.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/utils/charts.py)) implementing the Navy/Royal Blue/Teal BI palette, KPI cards, `@st.cache_data` loaders, input validation, and safe read-only error handling.
  - Built [app.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/app.py) and all 7 interactive pages: [executive_overview.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/executive_overview.py), [sales_analytics.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/sales_analytics.py), [product_analytics.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/product_analytics.py), [customer_analytics.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/customer_analytics.py), [regional_analytics.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/regional_analytics.py), [order_payment_analytics.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/order_payment_analytics.py), and [reports.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/reports.py).
  - Created [tests/test_streamlit.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/tests/test_streamlit.py) covering 7-page `AppTest` navigation, filter validation, filtered exports, and DB outage safety.
  - Verified live local launch (`streamlit run app.py`: `/_stcore/health` 200 ok, `/` 200).
  - Created [docs/streamlit_app.md](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/docs/streamlit_app.md), [docs/user_guide.md](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/docs/user_guide.md), and updated [docs/architecture.md](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/docs/architecture.md).
- **Issues Resolved**:
  - Updated `use_container_width=True` to Streamlit 1.64's non-deprecated `width="stretch"` across widgets.
  - Resolved `AppTest.from_file()` relative path lookup by passing the absolute path to `app.py`.
- **Next**:
  - Await approval to proceed to Phase 7 (Power BI Integration Package).

---

## Phase 5 Log (2026-12-13)
- **Completed**:
  - Implemented modular Python analytics engine across [data_extraction.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/data_extraction.py), [kpi_calculations.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/kpi_calculations.py), [sales_analysis.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/sales_analysis.py), [product_analysis.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/product_analysis.py), [customer_analysis.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/customer_analysis.py), [regional_analysis.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/regional_analysis.py), [order_payment_analysis.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/order_payment_analysis.py), [statistical_analysis.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/statistical_analysis.py), [eda.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/eda.py), [insights.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/insights.py), [visualizations.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/visualizations.py), and [report_generator.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/report_generator.py).
  - Added deterministic `customer_id ASC` tie-breaking in SQL `Q36` and Python `_assign_ntile_5()` so 5-tier RFM segmentation matches 100% identically between SQL and Python.
  - Generated 6 analytical reports (CSV, multi-sheet `.xlsx`, JSON, Markdown, Executive PDF) in `data/exports/reports/`, 7 static Matplotlib/Seaborn `.png` figures in `data/exports/charts/static/`, and 10 interactive Plotly `.html` visualizations in `data/exports/charts/interactive/`.
  - Created [docs/python_analytics.md](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/docs/python_analytics.md) and [docs/architecture.md](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/docs/architecture.md).
  - Expanded [tests/test_analytics.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/tests/test_analytics.py) and [tests/test_kpis.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/tests/test_kpis.py) verifying SQL-vs-Python parity across KPIs, MoM growth, RFM segments, retention cadence, and exports.
- **Issues Resolved**:
  - Fixed `fpdf2` `multi_cell(0, ...)` horizontal cursor exhaustion and `ln=True` deprecation warnings by migrating to `pdf.epw` and `XPos.LMARGIN`/`YPos.NEXT`.
- **Next**:
  - Await approval to proceed to Phase 6 (7-page Streamlit BI Web Application).

---

## Phase 4 Log (2026-12-13)
- **Completed**:
  - Created 8 PostgreSQL analytical views in [database/views.sql](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/database/views.sql) (`vw_order_line_enriched`, `vw_sales_performance`, `vw_monthly_revenue`, `vw_product_performance`, `vw_customer_performance`, `vw_regional_performance`, `vw_profit_analysis`, `vw_payment_order_audit`) and integrated `apply_views()` in [database/connection.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/database/connection.py).
  - Authored **45 documented SQL business analysis queries** (`Q01`–`Q45`) across [basic_queries.sql](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/sql/basic_queries.sql), [intermediate_queries.sql](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/sql/intermediate_queries.sql), [advanced_queries.sql](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/sql/advanced_queries.sql), and [business_analysis.sql](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/sql/business_analysis.sql), covering `INNER/LEFT/RIGHT JOIN`, `CASE`, subqueries, `CTE`, `WITH RECURSIVE`, `ROW_NUMBER`, `RANK`, `DENSE_RANK`, `LAG`, `LEAD`, `NTILE`, running totals, rolling averages, MoM/YoY growth, cohort retention, Pareto 80/20, and RFM segmentation.
  - Ran `EXPLAIN ANALYZE` benchmarks on heavy aggregations (all under `100 ms` with existing indexes; no redundant indexes added).
  - Authored [docs/sql_analysis.md](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/docs/sql_analysis.md) documenting every query, SQL concept, business question, and interpretation.
  - Created [tests/test_kpis.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/tests/test_kpis.py) executing all 45 queries, verifying exact cross-view precision, and asserting independent Pandas-vs-SQL KPI parity.
- **Issues Resolved**:
  - Detected a `$3.58` intermediate rounding drift in `vw_payment_order_audit` and `$0.31` drift in `Q36` caused by premature `ROUND(..., 2)` before multi-row aggregation. Removed premature rounding inside aggregatable view/CTE columns so all views and queries match `Q01` (`$8,321,547.28` revenue, `$2,354,176.81` profit) to the exact cent.
- **Next**:
  - Await approval to proceed to Phase 5 (Modular Python Data Analytics Engine).

---

## Phase 3 Log (2026-12-13)
- **Completed**:
  - Built [database/generate_datasets.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/database/generate_datasets.py) (`RANDOM_SEED=42`) generating clean multi-year (2023–2026) retail datasets inside `data/raw/`, later scaled to `10,500` orders: `customers.csv` (`1,200`), `products.csv` (`120`), `orders.csv` (`10,500`), `order_details.csv` (`26,846`), `payments.csv` (`11,087`).
  - Generated intentionally dirty test datasets inside `data/raw/dirty_sales_data/` (`dirty_customers.csv`, `dirty_products.csv`, `dirty_orders.csv`, `dirty_order_details.csv`, `dirty_payments.csv`) with nulls, duplicates, casing/whitespace noise, invalid dates, negative/invalid numeric bounds, and orphaned FKs.
  - Built [analytics/data_cleaning.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/data_cleaning.py) enforcing raw-directory immutability, validating primary & dirty bundles, and writing cleaned outputs plus `data_quality_report.json` / `data_quality_report.md` into `data/processed/`.
  - Authored and updated [data/DATA_DICTIONARY.md](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/data/DATA_DICTIONARY.md).
  - Built [database/seed_data.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/database/seed_data.py) with idempotent append mode (`ON CONFLICT DO NOTHING`) and atomic `--sync` resynchronization (preserving `dim_date`), sequence syncing, and post-load integrity verification (`0` integrity violations; Realized Revenue `$8,321,547.28`, Realized Profit `$2,354,176.81`, AOV `$1,022.68`, Profit Margin `28.29%`).
  - Added Phase 3 tests in [tests/test_analytics.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/tests/test_analytics.py) and [tests/test_database.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/tests/test_database.py); ran `python -m pytest -v`: **37 passed, 0 failed, 0 skipped**.
- **Issues Resolved**:
  - Initially sampled dirty child tables independently from the full order pool, causing excessive FK drops during dirty cleaning; refined `_generate_dirty_datasets` to sample child rows from the sampled parent subset before injecting targeted orphaned FKs.
  - Added atomic `--sync` transaction support in `seed_data.py` so scaling from 5,500 to 10,500 orders replaced the earlier synthetic snapshot cleanly without duplicate or mismatched IDs.
- **Next**:
  - Await approval to proceed to Phase 4 (40+ SQL Business Analysis Queries & Analytical PostgreSQL Views).

---

## Phase 2 Log (2026-12-13)
- **Completed**:
  - Verified PostgreSQL `18.6` connectivity on `localhost:5432` via `.env` without exposing credentials.
  - Created `business_sales_db` safely via `python -m database.connection --init` and applied [database/schema.sql](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/database/schema.sql).
  - Verified 6 base tables (`dim_date`, `customers`, `products`, `orders`, `order_details`, `payments`), `4,018` `dim_date` rows (`2020-01-01` to `2030-12-31`), 6 PKs, 5 FKs, 2 UNIQUE constraints, 21 CHECK constraints, and 21 indexes.
  - Expanded [tests/test_database.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/tests/test_database.py) to test live connection pooling (`QueuePool`), FK/CHECK/UNIQUE enforcement, read-only transaction blocking, and Completed-only revenue/profit SQL standards using rolled-back transactions.
  - Updated [docs/er_diagram.md](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/docs/er_diagram.md).
  - Ran `python -m pytest -v tests/test_config.py tests/test_database.py`: **28 passed, 0 failed, 0 skipped**.
- **Issues Resolved**:
  - None in application code; during ad-hoc metadata inspection, an `ORDER BY table_name::text` alias was corrected to `ORDER BY conrelid::regclass::text`.
- **Next**:
  - Await approval to begin Phase 3 (synthetic dataset generation, dirty dataset for cleaning validation, data dictionary, and seeding `business_sales_db`).

---

## Phase 1 Log (2026-12-13)
- **Completed**:
  - Inspected workspace and verified Python `3.13.2` and `PostgreSQL 18.6` (`postgresql-x64-18` service running).
  - Created full modular directory layout (`config/`, `database/`, `data/raw/`, `data/raw/dirty_sales_data/`, `data/processed/`, `data/exports/`, `analytics/`, `sql/`, `pages/`, `utils/`, `powerbi/`, `tests/`, `docs/`, `screenshots/`).
  - Created `.env.example`, `.gitignore`, `requirements.txt`, `config/settings.py`, `config/__init__.py`, and `tests/test_config.py`.
  - Installed missing Python packages (`plotly`, `sqlalchemy`, `psycopg2-binary`, `python-dotenv`, `pytest`, `fpdf2`) and verified compatibility on Python 3.13.2.
- **Next**:
  - Phase 2: Build `database/schema.sql` (including `dim_date` and the 5 normalized tables), `docs/er_diagram.md`, and `database/connection.py`, then initialize `business_sales_db` in PostgreSQL 18.
