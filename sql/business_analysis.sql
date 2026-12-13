-- ==============================================================================
-- EXECUTIVE BUSINESS ANALYSIS & AUDIT QUERIES (Q41 - Q45)
-- Database: business_sales_db (PostgreSQL 18)
-- Purpose: End-to-end executive KPI scorecards, profit rankings, and
--          anti-double-counting revenue audits built on analytical views.
-- ==============================================================================

-- -----------------------------------------------------------------------------
-- QUERY Q41 | Category: Sales and Revenue Analysis
-- Title: Executive Business KPI Scorecard
-- SQL Concepts: Multiple CTEs, Cross-CTE KPI aggregation, Repeat Purchase Rate
-- Business Question: What are the headline executive KPIs across the business?
-- -----------------------------------------------------------------------------
WITH order_kpis AS (
    SELECT
        COUNT(DISTINCT o.order_id)                                          AS total_orders,
        COUNT(DISTINCT CASE WHEN o.order_status = 'Completed' THEN o.order_id END) AS completed_orders,
        COUNT(DISTINCT CASE WHEN o.order_status = 'Cancelled' THEN o.order_id END) AS cancelled_orders,
        ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
            THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0), 2) AS total_revenue,
        ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
            THEN (od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price) ELSE 0 END), 0), 2) AS total_profit
    FROM orders o
    INNER JOIN order_details od ON od.order_id = o.order_id
    INNER JOIN products p       ON p.product_id = od.product_id
),
customer_kpis AS (
    SELECT
        COUNT(*)                                                            AS total_customers,
        COUNT(CASE WHEN completed_orders >= 1 THEN 1 END)                   AS active_buying_customers,
        COUNT(CASE WHEN completed_orders >= 2 THEN 1 END)                   AS repeat_customers
    FROM vw_customer_performance
),
catalog_kpis AS (
    SELECT COUNT(*) AS total_products FROM products
)
SELECT
    ok.total_revenue,
    ok.total_profit,
    ROUND((ok.total_profit / NULLIF(ok.total_revenue, 0)) * 100, 2)         AS profit_margin_pct,
    ok.total_orders,
    ok.completed_orders,
    ok.cancelled_orders,
    ROUND((ok.cancelled_orders::NUMERIC / NULLIF(ok.total_orders, 0)) * 100, 2) AS cancellation_rate_pct,
    ROUND(ok.total_revenue / NULLIF(ok.completed_orders, 0), 2)             AS average_order_value,
    ck.total_customers,
    ck.active_buying_customers,
    ck.repeat_customers,
    ROUND((ck.repeat_customers::NUMERIC / NULLIF(ck.active_buying_customers, 0)) * 100, 2) AS repeat_purchase_rate_pct,
    cat.total_products
FROM order_kpis ok
CROSS JOIN customer_kpis ck
CROSS JOIN catalog_kpis cat;

-- -----------------------------------------------------------------------------
-- QUERY Q42 | Category: Product Performance Analysis
-- Title: Top 10 Highest-Margin vs Bottom 10 Lowest-Margin Active Products
-- SQL Concepts: CTE, UNION ALL, Window ranking, Analytical View query
-- Business Question: Which products yield the highest and lowest profit margins?
-- -----------------------------------------------------------------------------
WITH ranked AS (
    SELECT
        product_id,
        product_name,
        category,
        units_sold,
        realized_revenue,
        realized_profit,
        profit_margin_pct,
        ROW_NUMBER() OVER (ORDER BY profit_margin_pct DESC, realized_profit DESC) AS top_rank,
        ROW_NUMBER() OVER (ORDER BY profit_margin_pct ASC, realized_profit ASC)   AS bottom_rank
    FROM vw_product_performance
    WHERE units_sold > 0
)
SELECT
    'Top 10 Highest Margin'                                                 AS margin_group,
    product_id,
    product_name,
    category,
    units_sold,
    realized_revenue,
    realized_profit,
    profit_margin_pct
FROM ranked
WHERE top_rank <= 10
UNION ALL
SELECT
    'Bottom 10 Lowest Margin'                                               AS margin_group,
    product_id,
    product_name,
    category,
    units_sold,
    realized_revenue,
    realized_profit,
    profit_margin_pct
FROM ranked
WHERE bottom_rank <= 10
ORDER BY margin_group DESC, profit_margin_pct DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q43 | Category: Order and Payment Analysis
-- Title: Revenue Anti-Double-Counting Audit (Payments Sum vs Realized Revenue)
-- SQL Concepts: Analytical View aggregation, Variance calculation
-- Business Question: Why must revenue NOT be calculated by summing payments.amount?
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*)                                                                AS total_orders,
    SUM(CASE WHEN payment_attempts > 1 THEN 1 ELSE 0 END)                   AS orders_with_multiple_payments,
    ROUND(SUM(realized_revenue), 2)                                         AS canonical_realized_revenue,
    ROUND(SUM(raw_payment_sum), 2)                                          AS naive_all_payments_sum,
    ROUND(SUM(completed_payment_sum), 2)                                    AS naive_completed_payments_sum,
    ROUND(SUM(raw_payment_sum) - SUM(realized_revenue), 2)                  AS overstatement_if_summing_all_payments,
    ROUND(SUM(completed_payment_sum) - SUM(realized_revenue), 2)            AS overstatement_from_refunded_cancellations
FROM vw_payment_order_audit;

-- -----------------------------------------------------------------------------
-- QUERY Q44 | Category: Profitability Analysis
-- Title: Category & Sub-Category Profitability Matrix
-- SQL Concepts: Analytical View aggregation, CASE margin tiering
-- Business Question: How do sub-categories perform across revenue, cost, profit, and margin tier?
-- -----------------------------------------------------------------------------
SELECT
    category,
    sub_category,
    SUM(completed_orders)                                                   AS line_order_occurrences,
    SUM(units_sold)                                                         AS units_sold,
    ROUND(SUM(realized_revenue), 2)                                         AS realized_revenue,
    ROUND(SUM(total_cost), 2)                                               AS total_cost,
    ROUND(SUM(realized_profit), 2)                                          AS realized_profit,
    ROUND((SUM(realized_profit) / NULLIF(SUM(realized_revenue), 0)) * 100, 2) AS profit_margin_pct,
    CASE
        WHEN (SUM(realized_profit) / NULLIF(SUM(realized_revenue), 0)) * 100 >= 40 THEN 'High Margin (40%+)'
        WHEN (SUM(realized_profit) / NULLIF(SUM(realized_revenue), 0)) * 100 >= 25 THEN 'Healthy Margin (25-39%)'
        ELSE 'Thin Margin (<25%)'
    END                                                                     AS margin_classification
FROM vw_profit_analysis
GROUP BY category, sub_category
ORDER BY realized_profit DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q45 | Category: Customer Retention and RFM Segmentation
-- Title: High-Value At-Risk Customer Retention Watchlist
-- SQL Concepts: Analytical View filtering, Subquery threshold, ORDER BY, LIMIT
-- Business Question: Which high-value repeat customers have been inactive for > 180 days?
-- -----------------------------------------------------------------------------
SELECT
    customer_id,
    customer_name,
    email,
    region,
    city,
    completed_orders,
    lifetime_revenue,
    lifetime_profit,
    last_completed_order_date,
    recency_days
FROM vw_customer_performance
WHERE completed_orders >= 3
  AND recency_days > 180
  AND lifetime_revenue >= (
      SELECT PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY lifetime_revenue)
      FROM vw_customer_performance
      WHERE completed_orders >= 1
  )
ORDER BY lifetime_revenue DESC, recency_days DESC
LIMIT 25;
