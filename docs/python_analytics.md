# Python Data Analytics Engine Documentation

**Runtime:** Python 3.13.2 | Pandas | NumPy | SciPy | SQLAlchemy | Plotly | Matplotlib | Seaborn | FPDF2

---

## 1. Module Inventory (`analytics/`)

| Module | Responsibility | Key Functions / Classes |
|---|---|---|
| [`data_extraction.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/data_extraction.py) | Parameterized read-only extraction from PostgreSQL analytical views & tables | `AnalyticsFilter`, `fetch_order_lines`, `fetch_orders_summary`, `fetch_payment_audit_view`, `fetch_filter_options` |
| [`data_cleaning.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/data_cleaning.py) | Validation, cleaning, quality auditing, raw-dir immutability guard | `validate_and_clean_bundle`, `save_processed_bundle`, `run_quality_pipeline` |
| [`kpi_calculations.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/kpi_calculations.py) | Single-source-of-truth KPIs, period comparisons, discount-band margin analysis | `ExecutiveKPIs`, `calculate_executive_kpis`, `calculate_period_comparison`, `calculate_profitability_by_discount_band` |
| [`sales_analysis.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/sales_analysis.py) | Time-series trends (daily, monthly, quarterly, yearly), MoM/YoY, 3M rolling avg, category mix | `analyze_daily_sales`, `analyze_monthly_sales`, `analyze_quarterly_sales`, `analyze_yearly_sales`, `analyze_sales_by_category` |
| [`product_analysis.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/product_analysis.py) | SKU performance, top/bottom rankings, sub-category margins, declining SKU detection, Pareto 80/20 | `analyze_product_performance`, `get_top_and_bottom_products`, `analyze_subcategory_profitability`, `detect_declining_products`, `compute_pareto_80_20` |
| [`customer_analysis.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/customer_analysis.py) | CLV, repeat purchase rate, multi-year cohort retention, cadence, 5-tier RFM segmentation | `analyze_customer_lifetime`, `compute_rfm_segmentation`, `analyze_customer_retention_cohorts`, `analyze_retention_and_cadence` |
| [`regional_analysis.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/regional_analysis.py) | Regional revenue/profit/AOV/cancellation comparison & top cities | `analyze_regional_performance`, `analyze_top_cities` |
| [`order_payment_analysis.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/order_payment_analysis.py) | Order status breakdown, payment method success rates, anti-double-counting audit | `analyze_order_statuses`, `analyze_payment_methods`, `audit_revenue_vs_payments` |
| [`statistical_analysis.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/statistical_analysis.py) | Mean/median/mode/variance/std/CI, IQR & Z-score outliers, Pearson correlations, SciPy hypothesis tests | `compute_descriptive_statistics`, `compute_correlation_matrix`, `run_business_hypothesis_tests` |
| [`eda.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/eda.py) | Dataset shape, missing values, duplicates, dtypes, distributions, categorical profiles | `inspect_table_profile`, `run_exploratory_data_analysis` |
| [`insights.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/insights.py) | Dynamic, non-hardcoded insights & recommendations from live PostgreSQL metrics | `BusinessInsight`, `generate_dynamic_insights` |
| [`visualizations.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/visualizations.py) | Static Matplotlib/Seaborn PNGs + reusable interactive Plotly HTML & dashboard figures | `generate_all_charts`, `build_*_plotly` |
| [`report_generator.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/analytics/report_generator.py) | Generates EDA, Sales, Product, Customer, Statistical, and Insights exports (CSV, Excel, JSON, MD, PDF) | `generate_all_analytical_reports`, `build_executive_pdf_bytes` |

---

## 2. RFM Segmentation Logic (`compute_rfm_segmentation`)
Each active buyer (`order_status = 'Completed'`) is scored 1–5 using deterministic `NTILE(5)` buckets matching SQL [`Q36`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/sql/advanced_queries.sql#L334-L384):
- **Recency (`r_score`)**: Days since last completed order (`5` = most recent).
- **Frequency (`f_score`)**: Count of distinct completed orders (`5` = most frequent).
- **Monetary (`m_score`)**: Total lifetime realized revenue (`5` = highest spend).

Segment rules:
1. **Champions**: `R >= 4`, `F >= 4`, `M >= 4`
2. **Loyal Customers**: `R >= 3`, `F >= 3`, `M >= 3` (excluding Champions)
3. **New Customers**: `R >= 4`, `F <= 2`
4. **At Risk**: `R <= 2`, (`F >= 3` or `M >= 3`)
5. **Potential Loyalists**: All remaining active buyers

---

## 3. Statistical & Hypothesis Testing Methods
- **Descriptive Statistics**: Sample mean, median, mode, variance, sample standard deviation, skewness, Q1/Q3/P90/P95, IQR, 95% t-distribution confidence intervals, IQR outliers, and `|Z| > 3` outliers.
- **Hypothesis Tests**:
  1. *Weekend vs Weekday Order Value*: Welch's t-test & Mann-Whitney U test.
  2. *Discounted vs Full-Price Order Margin %*: Welch's t-test quantifying margin erosion from promotions.
  3. *Regional Order Value Variance*: One-Way ANOVA across the 5 sales regions.

---

## 4. Generating All Reports & Charts via CLI
```powershell
python -m analytics.report_generator
```
Outputs are saved cleanly inside:
- `data/exports/reports/` (CSV, `.xlsx`, JSON, Markdown, Executive PDF)
- `data/exports/charts/static/` (7 Matplotlib/Seaborn `.png` figures)
- `data/exports/charts/interactive/` (10 Plotly `.html` interactive visualizations)
