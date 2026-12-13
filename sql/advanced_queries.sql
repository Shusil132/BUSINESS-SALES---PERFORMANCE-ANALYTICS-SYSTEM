-- ==============================================================================
-- ADVANCED SQL BUSINESS ANALYSIS QUERIES (Q27 - Q40)
-- Database: business_sales_db (PostgreSQL 18)
-- Concepts: CTEs, Recursive CTEs, Window Functions (ROW_NUMBER, RANK,
--           DENSE_RANK, LAG, LEAD, NTILE), Running Totals, Moving Averages,
--           MoM Growth, YoY Growth, Cohort Retention, RFM, Pareto 80/20
-- ==============================================================================

-- -----------------------------------------------------------------------------
-- QUERY Q27 | Category: Time-Series Analysis
-- Title: Monthly Revenue Trend, Running Total & Month-over-Month (MoM) Growth
-- SQL Concepts: CTE, SUM() OVER (running total), LAG() window function
-- Business Question: What are the monthly sales trends and MoM revenue growth rates?
-- -----------------------------------------------------------------------------
WITH monthly_sales AS (
    SELECT
        d.year,
        d.month,
        d.year_month,
        COUNT(DISTINCT o.order_id)                                          AS completed_orders,
        ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)      AS monthly_revenue,
        ROUND(SUM((od.quantity * od.unit_price * (1 - od.discount))
                  - (od.quantity * p.cost_price)), 2)                       AS monthly_profit
    FROM orders o
    INNER JOIN dim_date d       ON d.full_date = o.order_date
    INNER JOIN order_details od ON od.order_id = o.order_id
    INNER JOIN products p       ON p.product_id = od.product_id
    WHERE o.order_status = 'Completed'
    GROUP BY d.year, d.month, d.year_month
)
SELECT
    year_month,
    completed_orders,
    monthly_revenue,
    monthly_profit,
    SUM(monthly_revenue) OVER (ORDER BY year_month)                         AS cumulative_running_revenue,
    SUM(monthly_revenue) OVER (PARTITION BY year ORDER BY year_month)       AS ytd_running_revenue,
    LAG(monthly_revenue, 1) OVER (ORDER BY year_month)                      AS prev_month_revenue,
    ROUND(
        ((monthly_revenue - LAG(monthly_revenue, 1) OVER (ORDER BY year_month))
         / NULLIF(LAG(monthly_revenue, 1) OVER (ORDER BY year_month), 0)) * 100,
        2
    )                                                                       AS mom_growth_pct
FROM monthly_sales
ORDER BY year_month;

-- -----------------------------------------------------------------------------
-- QUERY Q28 | Category: Time-Series Analysis
-- Title: Year-over-Year (YoY) Same-Month Revenue Comparison
-- SQL Concepts: CTE, LAG(..., 12) window function, Date dimension
-- Business Question: How does each month's revenue compare to the same month one year earlier?
-- -----------------------------------------------------------------------------
WITH monthly_rev AS (
    SELECT
        d.year,
        d.month,
        d.month_short,
        d.year_month,
        ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2) AS revenue
    FROM orders o
    INNER JOIN dim_date d       ON d.full_date = o.order_date
    INNER JOIN order_details od ON od.order_id = o.order_id
    WHERE o.order_status = 'Completed'
    GROUP BY d.year, d.month, d.month_short, d.year_month
)
SELECT
    year_month,
    year,
    month_short,
    revenue                                                                 AS current_year_revenue,
    LAG(revenue, 12) OVER (ORDER BY year, month)                            AS prior_year_same_month_revenue,
    ROUND(revenue - LAG(revenue, 12) OVER (ORDER BY year, month), 2)        AS yoy_revenue_diff,
    ROUND(
        ((revenue - LAG(revenue, 12) OVER (ORDER BY year, month))
         / NULLIF(LAG(revenue, 12) OVER (ORDER BY year, month), 0)) * 100,
        2
    )                                                                       AS yoy_growth_pct
FROM monthly_rev
ORDER BY year, month;

-- -----------------------------------------------------------------------------
-- QUERY Q29 | Category: Sales and Revenue Analysis
-- Title: Annual Revenue, Profit, Margin & YoY Growth Summary
-- SQL Concepts: CTE, LAG(), Conditional Aggregation
-- Business Question: How has annual business performance grown year over year?
-- -----------------------------------------------------------------------------
WITH annual_perf AS (
    SELECT
        d.year,
        COUNT(DISTINCT o.order_id)                                          AS completed_orders,
        COUNT(DISTINCT o.customer_id)                                       AS active_customers,
        ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)      AS annual_revenue,
        ROUND(SUM((od.quantity * od.unit_price * (1 - od.discount))
                  - (od.quantity * p.cost_price)), 2)                       AS annual_profit
    FROM orders o
    INNER JOIN dim_date d       ON d.full_date = o.order_date
    INNER JOIN order_details od ON od.order_id = o.order_id
    INNER JOIN products p       ON p.product_id = od.product_id
    WHERE o.order_status = 'Completed'
    GROUP BY d.year
)
SELECT
    year,
    completed_orders,
    active_customers,
    annual_revenue,
    annual_profit,
    ROUND((annual_profit / NULLIF(annual_revenue, 0)) * 100, 2)             AS profit_margin_pct,
    LAG(annual_revenue) OVER (ORDER BY year)                                AS prev_year_revenue,
    ROUND(
        ((annual_revenue - LAG(annual_revenue) OVER (ORDER BY year))
         / NULLIF(LAG(annual_revenue) OVER (ORDER BY year), 0)) * 100,
        2
    )                                                                       AS yoy_revenue_growth_pct
FROM annual_perf
ORDER BY year;

-- -----------------------------------------------------------------------------
-- QUERY Q30 | Category: Product Performance Analysis
-- Title: Top 3 Revenue-Generating Products Within Each Category
-- SQL Concepts: CTE, DENSE_RANK() OVER (PARTITION BY category)
-- Business Question: Which 3 products lead each product category in revenue?
-- -----------------------------------------------------------------------------
WITH prod_cat_rev AS (
    SELECT
        p.category,
        p.product_id,
        p.product_name,
        SUM(od.quantity)                                                    AS units_sold,
        ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)      AS realized_revenue,
        ROUND(SUM((od.quantity * od.unit_price * (1 - od.discount))
                  - (od.quantity * p.cost_price)), 2)                       AS realized_profit
    FROM products p
    INNER JOIN order_details od ON od.product_id = p.product_id
    INNER JOIN orders o         ON o.order_id = od.order_id
    WHERE o.order_status = 'Completed'
    GROUP BY p.category, p.product_id, p.product_name
),
ranked_products AS (
    SELECT
        *,
        DENSE_RANK() OVER (PARTITION BY category ORDER BY realized_revenue DESC) AS category_rank
    FROM prod_cat_rev
)
SELECT
    category,
    category_rank,
    product_id,
    product_name,
    units_sold,
    realized_revenue,
    realized_profit
FROM ranked_products
WHERE category_rank <= 3
ORDER BY category, category_rank;

-- -----------------------------------------------------------------------------
-- QUERY Q31 | Category: Product Performance Analysis
-- Title: Product Revenue Ranking Using ROW_NUMBER, RANK, and DENSE_RANK
-- SQL Concepts: CTE, ROW_NUMBER(), RANK(), DENSE_RANK()
-- Business Question: Which products rank highest overall in realized revenue?
-- -----------------------------------------------------------------------------
WITH prod_rev AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        SUM(od.quantity)                                                    AS units_sold,
        ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)      AS realized_revenue
    FROM products p
    INNER JOIN order_details od ON od.product_id = p.product_id
    INNER JOIN orders o         ON o.order_id = od.order_id
    WHERE o.order_status = 'Completed'
    GROUP BY p.product_id, p.product_name, p.category
)
SELECT
    ROW_NUMBER() OVER (ORDER BY realized_revenue DESC, product_id)          AS row_num,
    RANK() OVER (ORDER BY realized_revenue DESC)                            AS revenue_rank,
    DENSE_RANK() OVER (ORDER BY realized_revenue DESC)                      AS revenue_dense_rank,
    product_id,
    product_name,
    category,
    units_sold,
    realized_revenue
FROM prod_rev
ORDER BY row_num
LIMIT 20;

-- -----------------------------------------------------------------------------
-- QUERY Q32 | Category: Product Performance Analysis
-- Title: Declining Products Detection (2025-2026 vs 2023-2024 Revenue Drop)
-- SQL Concepts: CTE, Conditional Aggregation across periods, Percentage Change
-- Business Question: Which products have experienced the sharpest revenue decline?
-- -----------------------------------------------------------------------------
WITH period_sales AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        ROUND(COALESCE(SUM(CASE WHEN d.year IN (2023, 2024)
            THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0), 2) AS early_period_revenue,
        ROUND(COALESCE(SUM(CASE WHEN d.year IN (2025, 2026)
            THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0), 2) AS recent_period_revenue
    FROM products p
    INNER JOIN order_details od ON od.product_id = p.product_id
    INNER JOIN orders o         ON o.order_id = od.order_id
    INNER JOIN dim_date d       ON d.full_date = o.order_date
    WHERE o.order_status = 'Completed'
    GROUP BY p.product_id, p.product_name, p.category
)
SELECT
    product_id,
    product_name,
    category,
    early_period_revenue,
    recent_period_revenue,
    ROUND(recent_period_revenue - early_period_revenue, 2)                  AS revenue_change,
    ROUND(
        ((recent_period_revenue - early_period_revenue)
         / NULLIF(early_period_revenue, 0)) * 100,
        2
    )                                                                       AS pct_change
FROM period_sales
WHERE early_period_revenue > 0
  AND recent_period_revenue < early_period_revenue
ORDER BY pct_change ASC, revenue_change ASC
LIMIT 15;

-- -----------------------------------------------------------------------------
-- QUERY Q33 | Category: Customer Behavior Analysis
-- Title: Customer Order Cadence & Days Between Consecutive Purchases
-- SQL Concepts: CTE, ROW_NUMBER(), LAG() OVER (PARTITION BY customer_id)
-- Business Question: How many days typically elapse between repeat customer purchases?
-- -----------------------------------------------------------------------------
WITH customer_order_seq AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.order_date,
        ROW_NUMBER() OVER (PARTITION BY o.customer_id ORDER BY o.order_date, o.order_id) AS order_seq,
        LAG(o.order_date) OVER (PARTITION BY o.customer_id ORDER BY o.order_date, o.order_id) AS prev_order_date
    FROM orders o
    WHERE o.order_status = 'Completed'
)
SELECT
    COUNT(*)                                                                AS repeat_purchase_events,
    ROUND(AVG(order_date - prev_order_date), 1)                             AS avg_days_between_orders,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY (order_date - prev_order_date)) AS median_days_between_orders,
    MIN(order_date - prev_order_date)                                       AS min_gap_days,
    MAX(order_date - prev_order_date)                                       AS max_gap_days
FROM customer_order_seq
WHERE prev_order_date IS NOT NULL;

-- -----------------------------------------------------------------------------
-- QUERY Q34 | Category: Customer Behavior Analysis
-- Title: First vs Next Order Spend Trajectory Using LEAD()
-- SQL Concepts: CTE, LEAD() OVER (PARTITION BY customer_id), ROW_NUMBER()
-- Business Question: How does a customer's second order spend compare to their first order?
-- -----------------------------------------------------------------------------
WITH order_totals AS (
    SELECT
        o.customer_id,
        o.order_id,
        o.order_date,
        ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2) AS order_revenue
    FROM orders o
    INNER JOIN order_details od ON od.order_id = o.order_id
    WHERE o.order_status = 'Completed'
    GROUP BY o.customer_id, o.order_id, o.order_date
),
order_transitions AS (
    SELECT
        customer_id,
        order_id,
        order_date,
        order_revenue                                                       AS first_order_revenue,
        LEAD(order_revenue) OVER (PARTITION BY customer_id ORDER BY order_date, order_id) AS second_order_revenue,
        LEAD(order_date) OVER (PARTITION BY customer_id ORDER BY order_date, order_id)    AS second_order_date,
        ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date, order_id)        AS purchase_num
    FROM order_totals
)
SELECT
    COUNT(*)                                                                AS customers_with_second_order,
    ROUND(AVG(first_order_revenue), 2)                                      AS avg_first_order_value,
    ROUND(AVG(second_order_revenue), 2)                                     AS avg_second_order_value,
    ROUND(AVG(second_order_revenue - first_order_revenue), 2)               AS avg_spend_delta,
    ROUND(AVG(second_order_date - order_date), 1)                           AS avg_days_to_second_order
FROM order_transitions
WHERE purchase_num = 1
  AND second_order_revenue IS NOT NULL;

-- -----------------------------------------------------------------------------
-- QUERY Q35 | Category: Time-Series Analysis
-- Title: Gap-Free Monthly Revenue Series via Recursive CTE
-- SQL Concepts: WITH RECURSIVE CTE, LEFT JOIN, COALESCE
-- Business Question: Ensure continuous monthly reporting across the entire operational timeline without gaps.
-- -----------------------------------------------------------------------------
WITH RECURSIVE bounds AS (
    SELECT
        DATE_TRUNC('month', MIN(order_date))::DATE AS start_month,
        DATE_TRUNC('month', MAX(order_date))::DATE AS end_month
    FROM orders
),
month_series AS (
    SELECT start_month AS month_start
    FROM bounds
    UNION ALL
    SELECT (month_start + INTERVAL '1 month')::DATE
    FROM month_series, bounds
    WHERE month_start < bounds.end_month
),
monthly_agg AS (
    SELECT
        DATE_TRUNC('month', o.order_date)::DATE                             AS month_start,
        COUNT(DISTINCT o.order_id)                                          AS completed_orders,
        ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)      AS realized_revenue
    FROM orders o
    INNER JOIN order_details od ON od.order_id = o.order_id
    WHERE o.order_status = 'Completed'
    GROUP BY DATE_TRUNC('month', o.order_date)::DATE
)
SELECT
    TO_CHAR(ms.month_start, 'YYYY-MM')                                      AS year_month,
    COALESCE(ma.completed_orders, 0)                                        AS completed_orders,
    COALESCE(ma.realized_revenue, 0.00)                                     AS realized_revenue
FROM month_series ms
LEFT JOIN monthly_agg ma ON ma.month_start = ms.month_start
ORDER BY ms.month_start;

-- -----------------------------------------------------------------------------
-- QUERY Q36 | Category: Customer Retention and RFM Segmentation
-- Title: 5-Tier RFM Customer Segmentation (Champions, Loyal, Potential, At Risk, New)
-- SQL Concepts: Multiple CTEs, NTILE(5) Window Function, CASE segmentation
-- Business Question: How are active customers segmented by Recency, Frequency, and Monetary value?
-- -----------------------------------------------------------------------------
WITH anchor AS (
    SELECT MAX(order_date) AS max_date FROM orders WHERE order_status = 'Completed'
),
rfm_base AS (
    SELECT
        c.customer_id,
        c.customer_name,
        c.region,
        (a.max_date - MAX(o.order_date))                                    AS recency_days,
        COUNT(DISTINCT o.order_id)                                          AS frequency,
        SUM(od.quantity * od.unit_price * (1 - od.discount))                AS monetary
    FROM customers c
    INNER JOIN orders o         ON o.customer_id = c.customer_id
    INNER JOIN order_details od ON od.order_id = o.order_id
    CROSS JOIN anchor a
    WHERE o.order_status = 'Completed'
    GROUP BY c.customer_id, c.customer_name, c.region, a.max_date
),
rfm_scores AS (
    SELECT
        *,
        NTILE(5) OVER (ORDER BY recency_days DESC, customer_id ASC)          AS r_score, -- 5 = most recent
        NTILE(5) OVER (ORDER BY frequency ASC, customer_id ASC)              AS f_score, -- 5 = most frequent
        NTILE(5) OVER (ORDER BY monetary ASC, customer_id ASC)               AS m_score  -- 5 = highest spend
    FROM rfm_base
),
rfm_labeled AS (
    SELECT
        *,
        CASE
            WHEN r_score >= 4 AND f_score >= 4 AND m_score >= 4 THEN 'Champions'
            WHEN f_score >= 3 AND m_score >= 3 AND r_score >= 3 THEN 'Loyal Customers'
            WHEN r_score >= 4 AND f_score <= 2                  THEN 'New Customers'
            WHEN r_score <= 2 AND (f_score >= 3 OR m_score >= 3) THEN 'At Risk'
            ELSE 'Potential Loyalists'
        END AS rfm_segment
    FROM rfm_scores
)
SELECT
    rfm_segment,
    COUNT(*)                                                                AS customer_count,
    ROUND((COUNT(*)::NUMERIC / SUM(COUNT(*)) OVER ()) * 100, 2)             AS customer_share_pct,
    ROUND(AVG(recency_days), 1)                                             AS avg_recency_days,
    ROUND(AVG(frequency), 2)                                                AS avg_frequency,
    ROUND(AVG(monetary), 2)                                                 AS avg_monetary_value,
    ROUND(SUM(monetary), 2)                                                 AS total_segment_revenue
FROM rfm_labeled
GROUP BY rfm_segment
ORDER BY total_segment_revenue DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q37 | Category: Customer Retention and RFM Segmentation
-- Title: Annual Acquisition Cohort Retention Matrix (Active Repeat Years)
-- SQL Concepts: CTE, Date extraction, Cohort retention rate calculation
-- Business Question: What percentage of each first-purchase year cohort returns in subsequent years?
-- -----------------------------------------------------------------------------
WITH customer_cohorts AS (
    SELECT
        o.customer_id,
        MIN(EXTRACT(YEAR FROM o.order_date)::INTEGER)                       AS cohort_year
    FROM orders o
    WHERE o.order_status = 'Completed'
    GROUP BY o.customer_id
),
cohort_activity AS (
    SELECT DISTINCT
        cc.cohort_year,
        EXTRACT(YEAR FROM o.order_date)::INTEGER                            AS activity_year,
        o.customer_id
    FROM customer_cohorts cc
    INNER JOIN orders o ON o.customer_id = cc.customer_id
    WHERE o.order_status = 'Completed'
),
cohort_sizes AS (
    SELECT cohort_year, COUNT(*) AS cohort_customers
    FROM customer_cohorts
    GROUP BY cohort_year
)
SELECT
    ca.cohort_year,
    cs.cohort_customers,
    ca.activity_year,
    (ca.activity_year - ca.cohort_year)                                     AS year_offset,
    COUNT(DISTINCT ca.customer_id)                                          AS retained_customers,
    ROUND((COUNT(DISTINCT ca.customer_id)::NUMERIC / cs.cohort_customers) * 100, 2) AS retention_rate_pct
FROM cohort_activity ca
INNER JOIN cohort_sizes cs ON cs.cohort_year = ca.cohort_year
GROUP BY ca.cohort_year, cs.cohort_customers, ca.activity_year
ORDER BY ca.cohort_year, ca.activity_year;

-- -----------------------------------------------------------------------------
-- QUERY Q38 | Category: Profitability Analysis
-- Title: Pareto (80/20) Cumulative Revenue Contribution by Product
-- SQL Concepts: CTE, SUM() OVER cumulative window, Pareto classification
-- Business Question: Which top products account for the first 80% of total realized revenue?
-- -----------------------------------------------------------------------------
WITH prod_rev AS (
    SELECT
        p.product_id,
        p.product_name,
        p.category,
        ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2) AS product_revenue
    FROM products p
    INNER JOIN order_details od ON od.product_id = p.product_id
    INNER JOIN orders o         ON o.order_id = od.order_id
    WHERE o.order_status = 'Completed'
    GROUP BY p.product_id, p.product_name, p.category
),
pareto AS (
    SELECT
        *,
        SUM(product_revenue) OVER () AS total_revenue,
        SUM(product_revenue) OVER (ORDER BY product_revenue DESC, product_id) AS cumulative_revenue
    FROM prod_rev
)
SELECT
    product_id,
    product_name,
    category,
    product_revenue,
    ROUND((cumulative_revenue / NULLIF(total_revenue, 0)) * 100, 2)          AS cumulative_revenue_pct,
    CASE
        WHEN (cumulative_revenue / NULLIF(total_revenue, 0)) <= 0.80 THEN 'Core 80% Driver'
        ELSE 'Long Tail (Remaining 20%)'
    END                                                                     AS pareto_tier
FROM pareto
ORDER BY product_revenue DESC, product_id
LIMIT 30;

-- -----------------------------------------------------------------------------
-- QUERY Q39 | Category: Time-Series Analysis
-- Title: 3-Month Rolling Average Monthly Revenue
-- SQL Concepts: CTE, AVG() OVER (ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)
-- Business Question: What is the smoothed 3-month rolling revenue trend?
-- -----------------------------------------------------------------------------
WITH monthly AS (
    SELECT
        d.year_month,
        ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2) AS monthly_revenue
    FROM orders o
    INNER JOIN dim_date d       ON d.full_date = o.order_date
    INNER JOIN order_details od ON od.order_id = o.order_id
    WHERE o.order_status = 'Completed'
    GROUP BY d.year_month
)
SELECT
    year_month,
    monthly_revenue,
    ROUND(
        AVG(monthly_revenue) OVER (
            ORDER BY year_month
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    )                                                                       AS rolling_3m_avg_revenue
FROM monthly
ORDER BY year_month;

-- -----------------------------------------------------------------------------
-- QUERY Q40 | Category: Regional Sales Analysis
-- Title: Annual Regional Revenue Ranking & Revenue Momentum
-- SQL Concepts: CTE, RANK() OVER (PARTITION BY year), LAG()
-- Business Question: How do regions rank each year and how has their annual revenue changed?
-- -----------------------------------------------------------------------------
WITH regional_yearly AS (
    SELECT
        d.year,
        o.shipping_region                                                   AS region,
        COUNT(DISTINCT o.order_id)                                          AS completed_orders,
        ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)      AS regional_revenue
    FROM orders o
    INNER JOIN dim_date d       ON d.full_date = o.order_date
    INNER JOIN order_details od ON od.order_id = o.order_id
    WHERE o.order_status = 'Completed'
    GROUP BY d.year, o.shipping_region
)
SELECT
    year,
    region,
    completed_orders,
    regional_revenue,
    RANK() OVER (PARTITION BY year ORDER BY regional_revenue DESC)          AS annual_region_rank,
    LAG(regional_revenue) OVER (PARTITION BY region ORDER BY year)          AS prev_year_revenue,
    ROUND(
        ((regional_revenue - LAG(regional_revenue) OVER (PARTITION BY region ORDER BY year))
         / NULLIF(LAG(regional_revenue) OVER (PARTITION BY region ORDER BY year), 0)) * 100,
        2
    )                                                                       AS yoy_growth_pct
FROM regional_yearly
ORDER BY year, annual_region_rank;
