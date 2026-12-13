# System Architecture — Business Sales & Performance Analytics System

## 1. End-to-End Layered Data Flow

```text
Synthetic & Raw CSV Sources (data/raw/ — Immutable)
        │
        ▼
Validation & Cleaning Pipeline (analytics/data_cleaning.py -> data/processed/)
        │
        ▼
PostgreSQL 18 Relational Warehouse (business_sales_db)
  ├─ Tables: dim_date, customers, products, orders, order_details, payments
  └─ Analytical Views: vw_order_line_enriched, vw_sales_performance,
     vw_monthly_revenue, vw_product_performance, vw_customer_performance,
     vw_regional_performance, vw_profit_analysis, vw_payment_order_audit
        │
        ├──────────────────────────────────────────────┐
        ▼                                              ▼
SQL Business Analysis Layer (sql/*.sql)        Power BI Direct PostgreSQL
  └─ 45 queries (Basic, Intermediate,          Connection (Phase 7 DAX & Model)
     Advanced, Executive Audit)
        │
        ▼
Python Analytics Engine (analytics/*.py — Read-Only SQLAlchemy Pool)
  ├─ Extraction & Filtering (data_extraction.py)
  ├─ Single-Source KPIs (kpi_calculations.py)
  ├─ Domain Analytics (sales, product, customer/RFM, regional, order/payment)
  ├─ EDA & SciPy Statistics (eda.py, statistical_analysis.py)
  ├─ Dynamic Insights (insights.py)
  └─ Charts & Reports (visualizations.py, report_generator.py)
        │
        ▼
Streamlit BI Web Dashboard (app.py + pages/*.py + utils/*.py)
  ├─ 7 Interactive Pages (Executive, Sales, Product, Customer/RFM, Regional, Order/Payment, Reports)
  ├─ Validated Global Filters (utils/filters.py) & Cached Read-Only Loaders (utils/helpers.py)
  └─ Interactive Plotly & Geo Visualizations (utils/charts.py)
```

## 2. Separation of Concerns

| Layer | Directory / Files | Responsibility |
|---|---|---|
| **Configuration & Security** | `config/settings.py`, `.env`, `.env.example` | Environment-driven credentials, password masking, path constants, UI/chart colour tokens |
| **Database & Schema** | `database/schema.sql`, `database/views.sql`, `database/connection.py`, `database/seed_data.py` | Relational DDL, `dim_date`, constraints, pooled read-only/admin SQLAlchemy engines, atomic bulk loading |
| **SQL Analytics** | `sql/*.sql` | 45 standalone documented queries across 8 business domains |
| **Python Analytics Engine** | `analytics/*.py` | Pure analytical transformations, KPI parity, RFM, cohort retention, SciPy testing, dynamic insights, exports |
| **UI & Interactive Filters** | `app.py`, `pages/*.py`, `utils/*.py`, `.streamlit/config.toml` | 7-page Streamlit presentation layer consuming analytics modules (no business math duplicated in UI) |
| **BI Semantic Docs** | `powerbi/*.md` | Power BI star schema, Date table, DAX measures, and 4-page layout guide |
| **Automated Quality Gate** | `tests/*.py` | Unit, integration, schema, cleaning, SQL execution, and SQL-vs-Python parity tests |
