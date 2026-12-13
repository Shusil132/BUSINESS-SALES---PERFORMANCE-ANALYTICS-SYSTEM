# Streamlit Application Documentation — BUSINESS SALES & PERFORMANCE ANALYTICS

## 1. Overview & Architecture
The Streamlit Business Intelligence web application ([app.py](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/app.py)) provides a 7-page interactive dashboard backed directly by PostgreSQL `business_sales_db` over read-only SQLAlchemy connections.

### Design System (`.streamlit/config.toml` & `utils/helpers.py`)
- **Primary**: Navy Blue (`#14213D`)
- **Secondary**: Royal Blue (`#2563EB`)
- **Background / Cards**: Light Grey (`#F5F7FB`) / Pure White (`#FFFFFF`)
- **Accent / Status**: Teal (`#14B8A6`), Green (`#16A34A`), Red (`#DC2626`)

### Navigation & Shared Modules
| File | Role |
|---|---|
| [`app.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/app.py) | Configures `st.set_page_config`, theme CSS, DB status badge, global filters, and `st.navigation` |
| [`utils/filters.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/utils/filters.py) | Validates date ranges and allowlists region, category, and order status selections |
| [`utils/helpers.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/utils/helpers.py) | `@st.cache_data(ttl=600)` loaders, KPI cards, safe DB error handling, refresh button |
| [`utils/charts.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/utils/charts.py) | Shared Plotly builders including interactive city geo scatter map and Pareto 80/20 chart |

---

## 2. Seven Interactive Dashboard Pages
1. **Executive Overview** ([`pages/executive_overview.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/executive_overview.py)): 8 KPI cards with period comparisons, 6 core interactive charts, and dynamic business insights.
2. **Sales Analytics** ([`pages/sales_analytics.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/sales_analytics.py)): Daily, monthly (MoM/YoY), quarterly, and yearly trends, category & regional splits, weekday vs weekend, and discount band impact.
3. **Product Analytics** ([`pages/product_analytics.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/product_analytics.py)): Top/bottom products, searchable SKU table, sub-category margin matrix, Pareto 80/20 concentration, and declining SKU detection.
4. **Customer Analytics** ([`pages/customer_analytics.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/customer_analytics.py)): Repeat rate, CLV, purchase cadence, 5-tier RFM segmentation, annual cohort retention heatmap, and At-Risk watchlist.
5. **Regional Analytics** ([`pages/regional_analytics.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/regional_analytics.py)): Regional comparison, monthly trends by region, top 20 cities, and interactive geographic city map.
6. **Order & Payment Analytics** ([`pages/order_payment_analytics.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/order_payment_analytics.py)): Status breakdown, cancellation rate, payment methods & success rates, and anti-double-counting audit.
7. **Reports & Downloads** ([`pages/reports.py`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/pages/reports.py)): Dynamic filtered CSV, multi-sheet Excel (`.xlsx`), Executive PDF report, insights export, and chart downloads.

---

## 3. Running Locally
```powershell
streamlit run app.py
```
The dashboard connects using credentials in `.env` over read-only PostgreSQL transactions (`SET TRANSACTION READ ONLY`).
