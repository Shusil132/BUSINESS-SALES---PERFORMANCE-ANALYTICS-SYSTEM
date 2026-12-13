-- ==============================================================================
-- Analytical PostgreSQL Views for Streamlit Dashboard & Power BI Integration
-- Database: business_sales_db (PostgreSQL 18)
-- ==============================================================================
-- Canonical Revenue & Profit Rules:
--   - Line Net Revenue = od.quantity * od.unit_price * (1 - od.discount)
--   - Line Cost (COGS) = od.quantity * p.cost_price
--   - Line Profit      = Line Net Revenue - Line Cost
--   - Realized Revenue = Line Net Revenue ONLY when o.order_status = 'Completed'
--   - Cancelled, Pending, and Processing orders contribute 0 to Realized Revenue.
--   - Payment records are audited separately and NEVER summed to compute revenue.
-- ==============================================================================

-- 1. Canonical Enriched Order Line View (Grain: 1 row per order_detail_id)
CREATE OR REPLACE VIEW vw_order_line_enriched AS
SELECT
    od.order_detail_id,
    od.order_id,
    o.customer_id,
    c.customer_name,
    c.gender                                              AS customer_gender,
    c.city                                                AS customer_city,
    c.state                                               AS customer_state,
    c.region                                              AS customer_region,
    c.registration_date,
    o.order_date,
    d.date_key,
    d.year,
    d.quarter,
    d.quarter_label,
    d.month,
    d.month_name,
    d.month_short,
    d.year_month,
    d.is_weekend,
    o.order_status,
    o.shipping_city,
    o.shipping_region,
    od.product_id,
    p.product_name,
    p.category,
    p.sub_category,
    od.quantity,
    od.unit_price,
    p.cost_price,
    od.discount,
    (od.quantity * od.unit_price)::NUMERIC                                   AS line_gross_amount,
    (od.quantity * od.unit_price * od.discount)::NUMERIC                     AS line_discount_amount,
    (od.quantity * od.unit_price * (1 - od.discount))::NUMERIC               AS line_net_revenue,
    (od.quantity * p.cost_price)::NUMERIC                                    AS line_cost,
    ((od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price))::NUMERIC AS line_profit,
    (o.order_status = 'Completed')                                           AS is_completed,
    CASE WHEN o.order_status = 'Completed'
         THEN (od.quantity * od.unit_price * (1 - od.discount))::NUMERIC
         ELSE 0::NUMERIC END                                                 AS realized_revenue,
    CASE WHEN o.order_status = 'Completed'
         THEN (od.quantity * p.cost_price)::NUMERIC
         ELSE 0::NUMERIC END                                                 AS realized_cost,
    CASE WHEN o.order_status = 'Completed'
         THEN ((od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price))::NUMERIC
         ELSE 0::NUMERIC END                                                 AS realized_profit,
    CASE WHEN o.order_status = 'Completed' THEN od.quantity ELSE 0 END       AS realized_units
FROM order_details od
INNER JOIN orders o    ON o.order_id = od.order_id
INNER JOIN customers c ON c.customer_id = o.customer_id
INNER JOIN products p  ON p.product_id = od.product_id
INNER JOIN dim_date d  ON d.full_date = o.order_date;


-- 2. Sales Performance View (Grain: 1 row per order_id)
CREATE OR REPLACE VIEW vw_sales_performance AS
SELECT
    o.order_id,
    o.customer_id,
    c.customer_name,
    c.region                                               AS customer_region,
    o.order_date,
    d.date_key,
    d.year,
    d.quarter,
    d.quarter_label,
    d.month,
    d.month_name,
    d.year_month,
    d.is_weekend,
    o.order_status,
    o.shipping_city,
    o.shipping_region,
    COUNT(od.order_detail_id)                              AS line_item_count,
    COALESCE(SUM(od.quantity), 0)                          AS total_units,
    COALESCE(SUM(od.quantity * od.unit_price * (1 - od.discount)), 0)::NUMERIC AS order_net_value,
    COALESCE(SUM(od.quantity * p.cost_price), 0)::NUMERIC  AS order_cost,
    CASE WHEN o.order_status = 'Completed'
         THEN COALESCE(SUM(od.quantity * od.unit_price * (1 - od.discount)), 0)::NUMERIC
         ELSE 0::NUMERIC END                               AS realized_revenue,
    CASE WHEN o.order_status = 'Completed'
         THEN COALESCE(SUM((od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price)), 0)::NUMERIC
         ELSE 0::NUMERIC END                               AS realized_profit
FROM orders o
INNER JOIN customers c     ON c.customer_id = o.customer_id
INNER JOIN dim_date d      ON d.full_date = o.order_date
LEFT JOIN order_details od ON od.order_id = o.order_id
LEFT JOIN products p       ON p.product_id = od.product_id
GROUP BY
    o.order_id, o.customer_id, c.customer_name, c.region,
    o.order_date, d.date_key, d.year, d.quarter, d.quarter_label,
    d.month, d.month_name, d.year_month, d.is_weekend,
    o.order_status, o.shipping_city, o.shipping_region;


-- 3. Monthly Revenue & Growth View (MoM and YoY via LAG)
CREATE OR REPLACE VIEW vw_monthly_revenue AS
WITH monthly_base AS (
    SELECT
        d.year,
        d.month,
        d.month_name,
        d.year_month,
        d.quarter_label,
        COUNT(DISTINCT o.order_id) AS total_orders,
        COUNT(DISTINCT CASE WHEN o.order_status = 'Completed' THEN o.order_id END) AS completed_orders,
        COUNT(DISTINCT CASE WHEN o.order_status = 'Cancelled' THEN o.order_id END) AS cancelled_orders,
        COUNT(DISTINCT CASE WHEN o.order_status = 'Completed' THEN o.customer_id END) AS active_customers,
        COALESCE(SUM(CASE WHEN o.order_status = 'Completed' THEN od.quantity ELSE 0 END), 0) AS units_sold,
        ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
            THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0), 2) AS realized_revenue,
        ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
            THEN (od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price) ELSE 0 END), 0), 2) AS realized_profit
    FROM orders o
    INNER JOIN dim_date d      ON d.full_date = o.order_date
    INNER JOIN order_details od ON od.order_id = o.order_id
    INNER JOIN products p       ON p.product_id = od.product_id
    GROUP BY d.year, d.month, d.month_name, d.year_month, d.quarter_label
)
SELECT
    year,
    month,
    month_name,
    year_month,
    quarter_label,
    total_orders,
    completed_orders,
    cancelled_orders,
    active_customers,
    units_sold,
    realized_revenue,
    realized_profit,
    ROUND(realized_revenue / NULLIF(completed_orders, 0), 2) AS average_order_value,
    ROUND((realized_profit / NULLIF(realized_revenue, 0)) * 100, 2) AS profit_margin_pct,
    LAG(realized_revenue, 1) OVER (ORDER BY year_month) AS prev_month_revenue,
    ROUND(
        ((realized_revenue - LAG(realized_revenue, 1) OVER (ORDER BY year_month))
         / NULLIF(LAG(realized_revenue, 1) OVER (ORDER BY year_month), 0)) * 100,
        2
    ) AS mom_growth_pct,
    LAG(realized_revenue, 12) OVER (ORDER BY year_month) AS prev_year_month_revenue,
    ROUND(
        ((realized_revenue - LAG(realized_revenue, 12) OVER (ORDER BY year_month))
         / NULLIF(LAG(realized_revenue, 12) OVER (ORDER BY year_month), 0)) * 100,
        2
    ) AS yoy_growth_pct,
    SUM(realized_revenue) OVER (PARTITION BY year ORDER BY year_month) AS ytd_running_revenue
FROM monthly_base
ORDER BY year_month;


-- 4. Product Performance View
CREATE OR REPLACE VIEW vw_product_performance AS
SELECT
    p.product_id,
    p.product_name,
    p.category,
    p.sub_category,
    p.unit_price                                           AS catalog_price,
    p.cost_price,
    p.stock_quantity,
    COUNT(DISTINCT CASE WHEN o.order_status = 'Completed' THEN o.order_id END) AS completed_orders,
    COALESCE(SUM(CASE WHEN o.order_status = 'Completed' THEN od.quantity ELSE 0 END), 0) AS units_sold,
    ROUND(COALESCE(AVG(CASE WHEN o.order_status = 'Completed' THEN od.discount END), 0) * 100, 2) AS avg_discount_pct,
    ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
        THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0), 2) AS realized_revenue,
    ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
        THEN od.quantity * p.cost_price ELSE 0 END), 0), 2) AS realized_cost,
    ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
        THEN (od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price) ELSE 0 END), 0), 2) AS realized_profit,
    ROUND(
        (COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
            THEN (od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price) ELSE 0 END), 0)
         / NULLIF(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
            THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0), 0)) * 100,
        2
    ) AS profit_margin_pct
FROM products p
LEFT JOIN order_details od ON od.product_id = p.product_id
LEFT JOIN orders o         ON o.order_id = od.order_id
GROUP BY
    p.product_id, p.product_name, p.category, p.sub_category,
    p.unit_price, p.cost_price, p.stock_quantity;


-- 5. Customer Performance & Lifetime Value View
CREATE OR REPLACE VIEW vw_customer_performance AS
WITH dataset_anchor AS (
    SELECT MAX(order_date) AS max_order_date FROM orders
),
customer_stats AS (
    SELECT
        c.customer_id,
        c.customer_name,
        c.email,
        c.gender,
        c.city,
        c.state,
        c.region,
        c.registration_date,
        COUNT(DISTINCT o.order_id) AS total_orders_all_statuses,
        COUNT(DISTINCT CASE WHEN o.order_status = 'Completed' THEN o.order_id END) AS completed_orders,
        COUNT(DISTINCT CASE WHEN o.order_status = 'Cancelled' THEN o.order_id END) AS cancelled_orders,
        MIN(CASE WHEN o.order_status = 'Completed' THEN o.order_date END) AS first_completed_order_date,
        MAX(CASE WHEN o.order_status = 'Completed' THEN o.order_date END) AS last_completed_order_date,
        COALESCE(SUM(CASE WHEN o.order_status = 'Completed' THEN od.quantity ELSE 0 END), 0) AS total_units,
        ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
            THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0), 2) AS lifetime_revenue,
        ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
            THEN (od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price) ELSE 0 END), 0), 2) AS lifetime_profit
    FROM customers c
    LEFT JOIN orders o         ON o.customer_id = c.customer_id
    LEFT JOIN order_details od ON od.order_id = o.order_id
    LEFT JOIN products p       ON p.product_id = od.product_id
    GROUP BY
        c.customer_id, c.customer_name, c.email, c.gender,
        c.city, c.state, c.region, c.registration_date
)
SELECT
    cs.*,
    ROUND(cs.lifetime_revenue / NULLIF(cs.completed_orders, 0), 2) AS avg_order_value,
    (da.max_order_date - cs.last_completed_order_date) AS recency_days,
    (cs.completed_orders >= 2) AS is_repeat_customer
FROM customer_stats cs
CROSS JOIN dataset_anchor da;


-- 6. Regional Performance View
CREATE OR REPLACE VIEW vw_regional_performance AS
SELECT
    o.shipping_region                                      AS region,
    o.shipping_city                                        AS city,
    COUNT(DISTINCT o.order_id)                             AS total_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'Completed' THEN o.order_id END) AS completed_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'Cancelled' THEN o.order_id END) AS cancelled_orders,
    COUNT(DISTINCT CASE WHEN o.order_status = 'Completed' THEN o.customer_id END) AS active_customers,
    COALESCE(SUM(CASE WHEN o.order_status = 'Completed' THEN od.quantity ELSE 0 END), 0) AS units_sold,
    ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
        THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0), 2) AS realized_revenue,
    ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
        THEN (od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price) ELSE 0 END), 0), 2) AS realized_profit,
    ROUND(
        (COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
            THEN (od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price) ELSE 0 END), 0)
         / NULLIF(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
            THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0), 0)) * 100,
        2
    ) AS profit_margin_pct
FROM orders o
INNER JOIN order_details od ON od.order_id = o.order_id
INNER JOIN products p       ON p.product_id = od.product_id
GROUP BY o.shipping_region, o.shipping_city;


-- 7. Profit Analysis View (Category, Sub-Category & Year-Month)
CREATE OR REPLACE VIEW vw_profit_analysis AS
SELECT
    d.year,
    d.quarter_label,
    d.year_month,
    p.category,
    p.sub_category,
    COUNT(DISTINCT o.order_id) AS completed_orders,
    SUM(od.quantity)           AS units_sold,
    SUM(od.quantity * od.unit_price)::NUMERIC AS gross_sales,
    SUM(od.quantity * od.unit_price * od.discount)::NUMERIC AS discount_given,
    SUM(od.quantity * od.unit_price * (1 - od.discount))::NUMERIC AS realized_revenue,
    SUM(od.quantity * p.cost_price)::NUMERIC AS total_cost,
    SUM((od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price))::NUMERIC AS realized_profit,
    ROUND(
        (SUM((od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price))
         / NULLIF(SUM(od.quantity * od.unit_price * (1 - od.discount)), 0)) * 100,
        2
    ) AS profit_margin_pct
FROM order_details od
INNER JOIN orders o   ON o.order_id = od.order_id
INNER JOIN products p ON p.product_id = od.product_id
INNER JOIN dim_date d ON d.full_date = o.order_date
WHERE o.order_status = 'Completed'
GROUP BY d.year, d.quarter_label, d.year_month, p.category, p.sub_category;


-- 8. Payment vs Order Revenue Audit View (Anti-Double-Counting Verification)
CREATE OR REPLACE VIEW vw_payment_order_audit AS
SELECT
    o.order_id,
    o.order_date,
    o.order_status,
    o.shipping_region,
    COALESCE(od_agg.order_net_value, 0)::NUMERIC           AS order_net_value,
    CASE WHEN o.order_status = 'Completed'
         THEN COALESCE(od_agg.order_net_value, 0)::NUMERIC
         ELSE 0::NUMERIC END                               AS realized_revenue,
    COALESCE(pay_agg.payment_attempts, 0)                  AS payment_attempts,
    COALESCE(pay_agg.total_payment_records_amount, 0)::NUMERIC AS raw_payment_sum,
    COALESCE(pay_agg.completed_payment_amount, 0)::NUMERIC     AS completed_payment_sum,
    pay_agg.latest_payment_method,
    pay_agg.latest_payment_status
FROM orders o
LEFT JOIN (
    SELECT
        order_id,
        SUM(quantity * unit_price * (1 - discount)) AS order_net_value
    FROM order_details
    GROUP BY order_id
) od_agg ON od_agg.order_id = o.order_id
LEFT JOIN (
    SELECT
        order_id,
        COUNT(*) AS payment_attempts,
        SUM(amount) AS total_payment_records_amount,
        SUM(CASE WHEN payment_status = 'Completed' THEN amount ELSE 0 END) AS completed_payment_amount,
        (ARRAY_AGG(payment_method ORDER BY payment_date DESC, payment_id DESC))[1] AS latest_payment_method,
        (ARRAY_AGG(payment_status ORDER BY payment_date DESC, payment_id DESC))[1] AS latest_payment_status
    FROM payments
    GROUP BY order_id
) pay_agg ON pay_agg.order_id = o.order_id;
