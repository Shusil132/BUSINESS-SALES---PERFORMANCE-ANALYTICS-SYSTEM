# User Guide — Business Sales & Performance Analytics Dashboard

## 1. Launching the Application
1. Ensure PostgreSQL 18 (`business_sales_db`) is running and `.env` is configured.
2. From the project root directory, run:
   ```powershell
   streamlit run app.py
   ```
3. Open the local URL shown in your terminal (typically `http://localhost:8501`).

## 2. Sidebar Navigation & Global Filters
- **Connection Badge**: Displays live PostgreSQL read-only connection health.
- **Refresh Live Data**: Clears cached query results and reloads fresh metrics from PostgreSQL.
- **Order Date Range**: Restricts all KPIs, charts, and exports to orders placed inside the chosen dates.
- **Regions / Product Categories / Order Statuses**: Multi-select filters (leave blank for *All*). Every page and export reflects active filters automatically.

## 3. Navigating the 7 Pages
- **Executive Overview**: Monitor headline revenue, profit, margin, AOV, growth deltas, and automated recommendations.
- **Sales Analytics**: Switch between *Monthly & MoM/YoY*, *Daily*, *Quarterly*, and *Yearly* tabs to inspect seasonal peaks and discount margin impact.
- **Product Analytics**: Search SKUs, inspect Pareto 80/20 concentration, review sub-category margin tiers, and identify declining products.
- **Customer Analytics**: Explore CLV, repeat rate, RFM segments (*Champions*, *Loyal Customers*, *Potential Loyalists*, *At Risk*, *New Customers*), cohort retention, and At-Risk buyers inactive > 180 days.
- **Regional Analytics**: Compare regional KPIs and hover over the interactive geographic city map.
- **Order & Payment Analytics**: Track completion/cancellation rates, payment reliability, and the reconciliation reconciling realized revenue vs raw payment sums.
- **Reports & Downloads**: Download filtered CSVs, Excel workbooks, the formatted Executive Summary PDF, statistical tables, and PNG/HTML charts.
