# SQL Business Analysis & Analytical Views Documentation

**Database:** `business_sales_db` (`PostgreSQL 18.6`)  
**Dataset Scale:** `1,200` Customers | `120` Products | `10,500` Orders | `26,846` Order Details | `11,087` Payments | `4,018` Calendar Dates (`dim_date`)

---

## 1. Canonical Revenue & Profit Rules

Every query and view enforces the same single source of truth:
- **Line Gross Sales** = `quantity * unit_price`
- **Line Net Revenue** = `quantity * unit_price * (1 - discount)`
- **Line Cost (COGS)** = `quantity * products.cost_price`
- **Line Profit** = `Line Net Revenue - Line Cost`
- **Realized Revenue & Profit** = Aggregated strictly over `orders.order_status = 'Completed'`
- **Anti-Double-Counting Rule**: Never sum `payments.amount` to compute revenue. In the live database (`Q43`), summing all `payments.amount` (`\$11,377,501.63`) would overstate revenue by **`\$3,055,950.77`**, and even summing `payment_status = 'Completed'` without checking `orders.order_status` (`\$8,440,933.08`) would overstate revenue by **`\$119,382.22`** due to refunded cancellations.

---

## 2. Analytical PostgreSQL Views (`database/views.sql`)

| View Name | Grain | Purpose |
|---|---|---|
| `vw_order_line_enriched` | 1 row per `order_detail_id` (`26,846` rows) | Canonical line-level join across `order_details`, `orders`, `customers`, `products`, and `dim_date` with unrounded `NUMERIC` revenue/cost/profit columns. |
| `vw_sales_performance` | 1 row per `order_id` (`10,500` rows) | Order-level revenue, cost, realized revenue/profit, line count, and units joined to customer & date attributes. |
| `vw_monthly_revenue` | 1 row per `year_month` (`47` rows) | Monthly realized revenue, profit, AOV, margin %, MoM growth %, YoY growth %, and YTD running total. |
| `vw_product_performance` | 1 row per `product_id` (`120` rows) | SKU-level units sold, average discount %, realized revenue, COGS, profit, and profit margin %. |
| `vw_customer_performance` | 1 row per `customer_id` (`1,200` rows) | Lifetime completed orders, revenue, profit, AOV, first/last purchase dates, recency days, and repeat-buyer flag. |
| `vw_regional_performance` | 1 row per `(region, city)` (`20` rows) | Geographic revenue, profit, margin %, active customers, and order status counts. |
| `vw_profit_analysis` | 1 row per `(year_month, category, sub_category)` (`827` rows) | Time-series category & sub-category gross sales, discounts, realized revenue, COGS, and profit. |
| `vw_payment_order_audit` | 1 row per `order_id` (`10,500` rows) | Reconciles order net value against payment attempts (`raw_payment_sum`, `completed_payment_sum`, latest payment method/status). |

---

## 3. Query Catalog (45 Queries Across 4 Modules)

### A. Basic SQL Queries — [`sql/basic_queries.sql`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/sql/basic_queries.sql) (`Q01`–`Q12`)

| ID | Category | Business Question Answered | SQL Concepts | Result Interpretation |
|---|---|---|---|---|
| `Q01` | Sales & Revenue | What are total realized revenue, profit, completed orders, units, and AOV? | `COUNT(DISTINCT)`, `SUM`, `ROUND`, `NULLIF`, `WHERE` | Headline baseline (`\$8,321,547.28` revenue, `\$2,354,176.81` profit, `8,137` orders, `\$1,022.68` AOV, `28.29%` margin). |
| `Q02` | Order & Payment | How are all 10,500 orders distributed across statuses? | `GROUP BY`, `SUM() OVER ()`, `ORDER BY` | Shows share of Completed vs Pending, Processing, and Cancelled orders. |
| `Q03` | Product Performance | What categories exist, how many SKUs each holds, and what are their price bounds? | `COUNT(DISTINCT)`, `MIN`, `AVG`, `MAX`, `SUM` | Evaluates catalog breadth and price positioning per category. |
| `Q04` | Regional Sales | How are registered customers distributed by region and city? | `COUNT(DISTINCT)`, `GROUP BY`, `SUM() OVER ()` | Identifies customer base concentration by region. |
| `Q05` | Order & Payment | How are payment transactions split across payment methods and statuses? | `GROUP BY`, `COUNT`, `SUM`, `AVG` | Surfaces failed/refunded/pending payment volumes per instrument. |
| `Q06` | Sales & Revenue | Which completed orders exceed `\$2,500` in net value? | `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT` | Highlights top high-ticket enterprise/bulk orders. |
| `Q07` | Product Performance | Which SKUs have fewer than 50 units in stock? | `SELECT`, `WHERE`, `ORDER BY`, `LIMIT` | Supports replenishment prioritization sorted by lowest stock and highest unit price. |
| `Q08` | Profitability | How much gross sales value is given away as discounts? | `WHERE`, `SUM`, `AVG`, `ROUND` | Quantifies gross-to-net revenue bridge and effective discount leakage %. |
| `Q09` | Customer Behavior | How many customers registered each year? | `EXTRACT(YEAR)`, `GROUP BY`, `ORDER BY` | Tracks annual customer acquisition cadence (2022–2026). |
| `Q10` | Time-Series | Do weekend orders differ from weekday orders in volume and AOV? | `JOIN dim_date`, `GROUP BY`, `ROUND` | Compares `is_weekend = TRUE` vs `FALSE` revenue and AOV. |
| `Q11` | Profitability | Which 15 order lines had the largest dollar discounts? | `WHERE`, arithmetic expressions, `LIMIT` | Audits large promotional discounts on completed orders. |
| `Q12` | Order & Payment | Which orders have multiple payment attempts? | `GROUP BY`, `HAVING COUNT(*) > 1`, `STRING_AGG` | Exposes retry (`Failed -> Completed`) and refund (`Completed -> Refunded`) chains. |

### B. Intermediate SQL Queries — [`sql/intermediate_queries.sql`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/sql/intermediate_queries.sql) (`Q13`–`Q26`)

| ID | Category | Business Question Answered | SQL Concepts | Result Interpretation |
|---|---|---|---|---|
| `Q13` | Profitability | Which categories drive the most revenue and highest profit margin? | Multi-table `INNER JOIN`, `SUM() OVER ()`, `ROUND` | Compares category revenue share % alongside profit margin %. |
| `Q14` | Product Performance | Which products generate the lowest revenue or zero sales? | `LEFT JOIN`, `COALESCE`, conditional aggregation | Surfaces bottom 15 SKUs for catalog rationalization or promotion. |
| `Q15` | Customer Behavior | Which registered customers have zero completed orders? | `RIGHT JOIN`, subquery, `COALESCE` | Finds `176` registered customers with 0 completed purchases for activation campaigns. |
| `Q16` | Order & Payment | How do completion and cancellation rates vary by region? | `CASE WHEN` conditional aggregation | Pinpoints regions with elevated cancellation risk. |
| `Q17` | Customer Behavior | Who are the top 10 customers by lifetime realized revenue? | Multi-table `INNER JOIN`, `GROUP BY`, `LIMIT` | Identifies VIP accounts with lifetime spend, profit, and AOV. |
| `Q18` | Regional Sales | How do the 5 sales regions compare in revenue, profit, and AOV? | `INNER JOIN`, `GROUP BY`, `SUM() OVER ()` | Ranks regions by realized revenue and revenue share %. |
| `Q19` | Regional Sales | Which 15 cities generate the highest realized revenue? | Multi-table `INNER JOIN`, `GROUP BY`, `LIMIT` | Identifies top urban revenue hubs. |
| `Q20` | Retention & RFM | What is the repeat purchase rate across buying customers? | Subquery, `CASE`, conditional aggregation | Shows `840` repeat customers (`82.03%`) vs `184` one-time buyers (`17.97%`). |
| `Q21` | Sales & Revenue | How are completed orders distributed by ticket-size tier? | Subquery, `CASE` bucketing, `SUM() OVER ()` | Classifies orders into Small, Medium, Large, and Enterprise tiers. |
| `Q22` | Product Performance | Which products exceed catalog-wide average product revenue? | Scalar subquery inside `HAVING` | Filters above-average flagship SKUs. |
| `Q23` | Order & Payment | Which payment methods are most popular and reliable? | `CASE WHEN` conditional aggregation | Compares attempt share, success rate %, and settled volume by method. |
| `Q24` | Profitability | How do discount bands affect profit margin? | `CASE` grouping, `INNER JOIN`, `ROUND` | Demonstrates margin compression as discount bands increase (`0%` vs `21%+`). |
| `Q25` | Regional Sales | How often do orders ship outside the customer's registered region? | Multi-table `JOIN`, `CASE` comparison | Quantifies In-Region vs Cross-Region fulfillment share. |
| `Q26` | Time-Series | How have revenue and profit evolved by quarter? | `JOIN dim_date`, `GROUP BY`, `ORDER BY` | Reveals Q4 holiday seasonality and multi-year quarterly expansion. |

### C. Advanced SQL Queries — [`sql/advanced_queries.sql`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/sql/advanced_queries.sql) (`Q27`–`Q40`)

| ID | Category | Business Question Answered | SQL Concepts | Result Interpretation |
|---|---|---|---|---|
| `Q27` | Time-Series | What are monthly revenue, cumulative running revenue, YTD revenue, and MoM growth %? | `CTE`, `SUM() OVER`, `LAG(1)` | Tracks month-by-month momentum across 47 months (`2023-01`–`2026-11`). |
| `Q28` | Time-Series | How does each month compare to the same month one year prior (YoY)? | `CTE`, `LAG(12)`, `dim_date` | Eliminates seasonal bias when measuring YoY growth %. |
| `Q29` | Sales & Revenue | What is annual revenue, profit, margin, and YoY growth? | `CTE`, `LAG()`, `ROUND` | Summarizes macro annual trajectory (`2023`–`2026`). |
| `Q30` | Product Performance | What are the top 3 revenue products in each category? | `CTE`, `DENSE_RANK() OVER (PARTITION BY category)` | Identifies category leaders across all 6 categories. |
| `Q31` | Product Performance | How do `ROW_NUMBER`, `RANK`, and `DENSE_RANK` rank top products? | `ROW_NUMBER()`, `RANK()`, `DENSE_RANK()` | Demonstrates tie-handling differences across window ranking functions. |
| `Q32` | Product Performance | Which products show declining sales in 2025–2026 vs 2023–2024? | `CTE`, period `CASE` aggregation, % change | Flags legacy SKUs with the steepest revenue contraction for lifecycle review. |
| `Q33` | Customer Behavior | What is the average and median gap in days between repeat purchases? | `CTE`, `LAG(order_date)`, `PERCENTILE_CONT(0.5)` | Measures typical customer repurchase cycle length. |
| `Q34` | Customer Behavior | How does a customer's second order spend compare to their first order? | `CTE`, `LEAD()`, `ROW_NUMBER()` | Evaluates post-acquisition spend expansion and time-to-second-order. |
| `Q35` | Time-Series | Can we guarantee zero missing calendar months in reporting? | **`WITH RECURSIVE`** CTE + `LEFT JOIN` | Generates a continuous month spine from min to max order month. |
| `Q36` | Retention & RFM | How do active customers segment into the 5 RFM tiers? | Multi-`CTE`, `NTILE(5)`, `CASE` | Segments `1,024` active buyers (`Champions`, `Loyal Customers`, `Potential Loyalists`, `At Risk`, `New Customers`). |
| `Q37` | Retention & RFM | What percentage of each first-purchase year cohort repeats in later years? | Multi-`CTE`, cohort aging | Tracks multi-year customer retention rates by acquisition cohort. |
| `Q38` | Profitability | Which products generate the first 80% of total revenue (Pareto)? | `CTE`, cumulative `SUM() OVER` | Separates core revenue drivers from long-tail SKUs. |
| `Q39` | Time-Series | What is the smoothed 3-month rolling average revenue trend? | `AVG() OVER (ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)` | Smooths short-term spikes to reveal underlying trend direction. |
| `Q40` | Regional Sales | How do regions rank each year and what is each region's YoY growth? | `CTE`, `RANK() OVER (PARTITION BY year)`, `LAG()` | Tracks regional leaderboard shifts over time. |

### D. Executive KPIs & Audit Queries — [`sql/business_analysis.sql`](file:///c:/Users/shusi/OneDrive/Desktop/Projects/BUSINESS%20SALES%20&%20PERFORMANCE%20ANALYTICS%20SYSTEM/sql/business_analysis.sql) (`Q41`–`Q45`)

| ID | Category | Business Question Answered | SQL Concepts | Result Interpretation |
|---|---|---|---|---|
| `Q41` | Sales & Revenue | What is the complete executive scorecard across orders, revenue, profit, and retention? | Multi-`CTE`, `CROSS JOIN`, view query | Returns single-row executive KPI baseline matching Python & Streamlit. |
| `Q42` | Product Performance | Which 10 products have the highest vs lowest profit margins? | `CTE`, `UNION ALL`, `ROW_NUMBER()`, view query | Contrasts high-margin winners with thin-margin SKUs. |
| `Q43` | Order & Payment | How much revenue would be overstated by summing `payments.amount`? | `vw_payment_order_audit`, variance math | Proves why payment summation inflates revenue by `\$3.06M` (all rows) or `\$119.4K` (completed rows). |
| `Q44` | Profitability | Which sub-categories fall into High (`40%+`), Healthy (`25-39%`), or Thin (`<25%`) margin tiers? | `vw_profit_analysis`, `CASE` tiering | Guides pricing, discounting, and category mix strategy. |
| `Q45` | Retention & RFM | Which top-quartile repeat customers have not ordered in > 180 days? | `vw_customer_performance`, `PERCENTILE_CONT` subquery | Actionable win-back target list of high-LTV dormant customers. |

---

## 4. Query Performance & `EXPLAIN ANALYZE` Benchmarks

Executed against PostgreSQL `18.6` (`10,500` orders / `26,846` order details) using existing schema indexes (`idx_orders_status`, `idx_orders_order_date`, `idx_orders_customer_id`, `idx_od_order_id`, `idx_od_product_id`):

| Benchmark Query | Planning Time | Execution Time | Plan Highlights |
|---|---:|---:|---|
| Monthly MoM Revenue Trend | `1.916 ms` | `98.996 ms` | Hash Join over `20,810` completed order lines + `dim_date` |
| Category Profitability | `0.540 ms` | `48.136 ms` | Hash Join across `order_details`, `orders`, `products` |
| Customer RFM Base Aggregation | `0.521 ms` | `70.919 ms` | Hash Join across `customers`, `orders`, `order_details` |

All analytical queries execute in under `100 ms` with existing B-tree indexes; no redundant indexes are needed.
