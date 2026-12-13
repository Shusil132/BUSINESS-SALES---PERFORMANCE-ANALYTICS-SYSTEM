-- ==============================================================================
-- INTERMEDIATE SQL BUSINESS ANALYSIS QUERIES (Q13 - Q26)
-- Database: business_sales_db (PostgreSQL 18)
-- Concepts: INNER JOIN, LEFT JOIN, RIGHT JOIN, Multi-Table JOINs,
--           CASE Statements, Subqueries, Conditional Aggregation
-- ==============================================================================

-- -----------------------------------------------------------------------------
-- QUERY Q13 | Category: Profitability Analysis
-- Title: Category-Level Revenue, Cost, Profit, Margin % & Revenue Share
-- SQL Concepts: Multi-table INNER JOIN, GROUP BY, SUM OVER, ROUND
-- Business Question: Which product categories generate the highest revenue and profit margin?
-- -----------------------------------------------------------------------------
SELECT
    p.category,
    COUNT(DISTINCT o.order_id)                                              AS completed_orders,
    SUM(od.quantity)                                                        AS units_sold,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS realized_revenue,
    ROUND(SUM(od.quantity * p.cost_price), 2)                               AS total_cost,
    ROUND(SUM((od.quantity * od.unit_price * (1 - od.discount))
              - (od.quantity * p.cost_price)), 2)                           AS total_profit,
    ROUND(
        (SUM((od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price))
         / NULLIF(SUM(od.quantity * od.unit_price * (1 - od.discount)), 0)) * 100,
        2
    )                                                                       AS profit_margin_pct,
    ROUND(
        (SUM(od.quantity * od.unit_price * (1 - od.discount))
         / SUM(SUM(od.quantity * od.unit_price * (1 - od.discount))) OVER ()) * 100,
        2
    )                                                                       AS revenue_share_pct
FROM order_details od
INNER JOIN orders o   ON o.order_id = od.order_id
INNER JOIN products p ON p.product_id = od.product_id
WHERE o.order_status = 'Completed'
GROUP BY p.category
ORDER BY realized_revenue DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q14 | Category: Product Performance Analysis
-- Title: Complete Product Catalog Audit (Including Lowest-Performing SKUs)
-- SQL Concepts: LEFT JOIN, Conditional Aggregation (CASE WHEN), COALESCE
-- Business Question: Which products are underperforming in units sold and revenue?
-- -----------------------------------------------------------------------------
SELECT
    p.product_id,
    p.product_name,
    p.category,
    p.sub_category,
    COALESCE(SUM(CASE WHEN o.order_status = 'Completed' THEN od.quantity ELSE 0 END), 0) AS units_sold,
    ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
        THEN od.quantity * od.unit_price * (1 - od.discount) ELSE 0 END), 0), 2)          AS realized_revenue,
    ROUND(COALESCE(SUM(CASE WHEN o.order_status = 'Completed'
        THEN (od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price) ELSE 0 END), 0), 2) AS realized_profit
FROM products p
LEFT JOIN order_details od ON od.product_id = p.product_id
LEFT JOIN orders o         ON o.order_id = od.order_id
GROUP BY p.product_id, p.product_name, p.category, p.sub_category
ORDER BY realized_revenue ASC, units_sold ASC
LIMIT 15;

-- -----------------------------------------------------------------------------
-- QUERY Q15 | Category: Customer Behavior Analysis
-- Title: Customers With Zero Completed Orders (RIGHT JOIN Demonstration)
-- SQL Concepts: RIGHT JOIN, Subquery, IS NULL / Conditional Count
-- Business Question: Which registered customers have never completed a purchase?
-- -----------------------------------------------------------------------------
SELECT
    c.customer_id,
    c.customer_name,
    c.region,
    c.city,
    c.registration_date,
    COALESCE(co.all_orders, 0)                                              AS total_orders_placed,
    COALESCE(co.completed_orders, 0)                                        AS completed_orders
FROM (
    SELECT
        customer_id,
        COUNT(*) AS all_orders,
        COUNT(CASE WHEN order_status = 'Completed' THEN 1 END) AS completed_orders
    FROM orders
    GROUP BY customer_id
) co
RIGHT JOIN customers c ON c.customer_id = co.customer_id
WHERE COALESCE(co.completed_orders, 0) = 0
ORDER BY c.registration_date DESC, c.customer_id;

-- -----------------------------------------------------------------------------
-- QUERY Q16 | Category: Order and Payment Analysis
-- Title: Order Completion and Cancellation Rates by Region
-- SQL Concepts: GROUP BY, Conditional Aggregation (CASE WHEN), ROUND
-- Business Question: What are the completion and cancellation rates across regions?
-- -----------------------------------------------------------------------------
SELECT
    shipping_region                                                         AS region,
    COUNT(*)                                                                AS total_orders,
    COUNT(CASE WHEN order_status = 'Completed' THEN 1 END)                  AS completed_orders,
    COUNT(CASE WHEN order_status = 'Pending' THEN 1 END)                    AS pending_orders,
    COUNT(CASE WHEN order_status = 'Processing' THEN 1 END)                 AS processing_orders,
    COUNT(CASE WHEN order_status = 'Cancelled' THEN 1 END)                  AS cancelled_orders,
    ROUND((COUNT(CASE WHEN order_status = 'Completed' THEN 1 END)::NUMERIC / COUNT(*)) * 100, 2)  AS completion_rate_pct,
    ROUND((COUNT(CASE WHEN order_status = 'Cancelled' THEN 1 END)::NUMERIC / COUNT(*)) * 100, 2)  AS cancellation_rate_pct
FROM orders
GROUP BY shipping_region
ORDER BY cancellation_rate_pct DESC, total_orders DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q17 | Category: Customer Behavior Analysis
-- Title: Top 10 Customers by Lifetime Realized Revenue
-- SQL Concepts: Multi-table INNER JOIN, GROUP BY, ORDER BY, LIMIT
-- Business Question: Who are the top 10 highest-spending customers?
-- -----------------------------------------------------------------------------
SELECT
    c.customer_id,
    c.customer_name,
    c.email,
    c.city,
    c.region,
    COUNT(DISTINCT o.order_id)                                              AS completed_orders,
    SUM(od.quantity)                                                        AS total_units,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS lifetime_revenue,
    ROUND(SUM((od.quantity * od.unit_price * (1 - od.discount))
              - (od.quantity * p.cost_price)), 2)                           AS lifetime_profit,
    ROUND(
        SUM(od.quantity * od.unit_price * (1 - od.discount))
        / NULLIF(COUNT(DISTINCT o.order_id), 0),
        2
    )                                                                       AS avg_order_value
FROM customers c
INNER JOIN orders o         ON o.customer_id = c.customer_id
INNER JOIN order_details od ON od.order_id = o.order_id
INNER JOIN products p       ON p.product_id = od.product_id
WHERE o.order_status = 'Completed'
GROUP BY c.customer_id, c.customer_name, c.email, c.city, c.region
ORDER BY lifetime_revenue DESC
LIMIT 10;

-- -----------------------------------------------------------------------------
-- QUERY Q18 | Category: Regional Sales Analysis
-- Title: Regional Revenue, Profit, Active Customers & AOV Comparison
-- SQL Concepts: INNER JOIN, GROUP BY, Conditional Aggregation, Window Share %
-- Business Question: Which sales regions generate the most revenue and profit?
-- -----------------------------------------------------------------------------
SELECT
    o.shipping_region                                                       AS region,
    COUNT(DISTINCT o.order_id)                                              AS completed_orders,
    COUNT(DISTINCT o.customer_id)                                           AS active_customers,
    SUM(od.quantity)                                                        AS units_sold,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS realized_revenue,
    ROUND(SUM((od.quantity * od.unit_price * (1 - od.discount))
              - (od.quantity * p.cost_price)), 2)                           AS realized_profit,
    ROUND(
        SUM(od.quantity * od.unit_price * (1 - od.discount))
        / NULLIF(COUNT(DISTINCT o.order_id), 0),
        2
    )                                                                       AS average_order_value,
    ROUND(
        (SUM(od.quantity * od.unit_price * (1 - od.discount))
         / SUM(SUM(od.quantity * od.unit_price * (1 - od.discount))) OVER ()) * 100,
        2
    )                                                                       AS revenue_share_pct
FROM orders o
INNER JOIN order_details od ON od.order_id = o.order_id
INNER JOIN products p       ON p.product_id = od.product_id
WHERE o.order_status = 'Completed'
GROUP BY o.shipping_region
ORDER BY realized_revenue DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q19 | Category: Regional Sales Analysis
-- Title: Top 15 Performing Cities by Realized Revenue
-- SQL Concepts: Multi-table INNER JOIN, GROUP BY, ORDER BY, LIMIT
-- Business Question: Which cities lead in revenue, order volume, and profit?
-- -----------------------------------------------------------------------------
SELECT
    o.shipping_city                                                         AS city,
    o.shipping_region                                                       AS region,
    COUNT(DISTINCT o.order_id)                                              AS completed_orders,
    COUNT(DISTINCT o.customer_id)                                           AS unique_customers,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS realized_revenue,
    ROUND(SUM((od.quantity * od.unit_price * (1 - od.discount))
              - (od.quantity * p.cost_price)), 2)                           AS realized_profit
FROM orders o
INNER JOIN order_details od ON od.order_id = o.order_id
INNER JOIN products p       ON p.product_id = od.product_id
WHERE o.order_status = 'Completed'
GROUP BY o.shipping_city, o.shipping_region
ORDER BY realized_revenue DESC
LIMIT 15;

-- -----------------------------------------------------------------------------
-- QUERY Q20 | Category: Customer Retention and RFM Segmentation
-- Title: Repeat Customers vs One-Time Buyers & Repeat Purchase Rate
-- SQL Concepts: Subquery, CASE classification, Conditional Aggregation
-- Business Question: What proportion of active buyers make repeat purchases?
-- -----------------------------------------------------------------------------
SELECT
    buyer_type,
    COUNT(*)                                                                AS customer_count,
    ROUND((COUNT(*)::NUMERIC / SUM(COUNT(*)) OVER ()) * 100, 2)             AS pct_of_buying_customers,
    ROUND(SUM(customer_revenue), 2)                                         AS total_revenue,
    ROUND(AVG(customer_revenue), 2)                                         AS avg_lifetime_spend,
    ROUND(AVG(completed_order_count), 2)                                    AS avg_completed_orders
FROM (
    SELECT
        o.customer_id,
        COUNT(DISTINCT o.order_id) AS completed_order_count,
        SUM(od.quantity * od.unit_price * (1 - od.discount)) AS customer_revenue,
        CASE
            WHEN COUNT(DISTINCT o.order_id) >= 2 THEN 'Repeat Customer (2+ Orders)'
            ELSE 'One-Time Customer (1 Order)'
        END AS buyer_type
    FROM orders o
    INNER JOIN order_details od ON od.order_id = o.order_id
    WHERE o.order_status = 'Completed'
    GROUP BY o.customer_id
) customer_orders
GROUP BY buyer_type
ORDER BY customer_count DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q21 | Category: Sales and Revenue Analysis
-- Title: Order Value Tier Segmentation (Small, Medium, Large, Enterprise)
-- SQL Concepts: Subquery, CASE statement, GROUP BY, ROUND
-- Business Question: How are completed orders distributed by ticket size?
-- -----------------------------------------------------------------------------
SELECT
    order_tier,
    COUNT(*)                                                                AS order_count,
    ROUND((COUNT(*)::NUMERIC / SUM(COUNT(*)) OVER ()) * 100, 2)             AS order_share_pct,
    ROUND(SUM(order_net_revenue), 2)                                        AS total_revenue,
    ROUND(AVG(order_net_revenue), 2)                                        AS avg_order_value
FROM (
    SELECT
        o.order_id,
        SUM(od.quantity * od.unit_price * (1 - od.discount)) AS order_net_revenue,
        CASE
            WHEN SUM(od.quantity * od.unit_price * (1 - od.discount)) < 250   THEN '1. Small (< $250)'
            WHEN SUM(od.quantity * od.unit_price * (1 - od.discount)) < 1000  THEN '2. Medium ($250 - $999)'
            WHEN SUM(od.quantity * od.unit_price * (1 - od.discount)) < 2500  THEN '3. Large ($1,000 - $2,499)'
            ELSE '4. Enterprise ($2,500+)'
        END AS order_tier
    FROM orders o
    INNER JOIN order_details od ON od.order_id = o.order_id
    WHERE o.order_status = 'Completed'
    GROUP BY o.order_id
) tiered_orders
GROUP BY order_tier
ORDER BY order_tier;

-- -----------------------------------------------------------------------------
-- QUERY Q22 | Category: Product Performance Analysis
-- Title: Products Performing Above Overall Average Product Revenue
-- SQL Concepts: Scalar Subquery in HAVING, INNER JOIN, GROUP BY
-- Business Question: Which products outperform the catalog-wide average product revenue?
-- -----------------------------------------------------------------------------
SELECT
    p.product_id,
    p.product_name,
    p.category,
    SUM(od.quantity)                                                        AS units_sold,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS product_revenue
FROM products p
INNER JOIN order_details od ON od.product_id = p.product_id
INNER JOIN orders o         ON o.order_id = od.order_id
WHERE o.order_status = 'Completed'
GROUP BY p.product_id, p.product_name, p.category
HAVING SUM(od.quantity * od.unit_price * (1 - od.discount)) > (
    SELECT AVG(prod_rev)
    FROM (
        SELECT SUM(od2.quantity * od2.unit_price * (1 - od2.discount)) AS prod_rev
        FROM order_details od2
        INNER JOIN orders o2 ON o2.order_id = od2.order_id
        WHERE o2.order_status = 'Completed'
        GROUP BY od2.product_id
    ) avg_tbl
)
ORDER BY product_revenue DESC
LIMIT 20;

-- -----------------------------------------------------------------------------
-- QUERY Q23 | Category: Order and Payment Analysis
-- Title: Payment Method Popularity and Transaction Success Rate
-- SQL Concepts: GROUP BY, Conditional Aggregation, ROUND
-- Business Question: Which payment methods are most popular and have the highest success rates?
-- -----------------------------------------------------------------------------
SELECT
    payment_method,
    COUNT(*)                                                                AS total_attempts,
    COUNT(CASE WHEN payment_status = 'Completed' THEN 1 END)                AS successful_payments,
    COUNT(CASE WHEN payment_status = 'Pending' THEN 1 END)                  AS pending_payments,
    COUNT(CASE WHEN payment_status = 'Failed' THEN 1 END)                   AS failed_payments,
    COUNT(CASE WHEN payment_status = 'Refunded' THEN 1 END)                 AS refunded_payments,
    ROUND((COUNT(CASE WHEN payment_status = 'Completed' THEN 1 END)::NUMERIC / COUNT(*)) * 100, 2) AS success_rate_pct,
    ROUND(SUM(CASE WHEN payment_status = 'Completed' THEN amount ELSE 0 END), 2) AS settled_payment_volume
FROM payments
GROUP BY payment_method
ORDER BY total_attempts DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q24 | Category: Profitability Analysis
-- Title: Discount Band Impact on Revenue & Profit Margin
-- SQL Concepts: CASE expression, GROUP BY, INNER JOIN, ROUND
-- Business Question: How do higher discounts erode profit margins on completed orders?
-- -----------------------------------------------------------------------------
SELECT
    CASE
        WHEN od.discount = 0      THEN '0% (Full Price)'
        WHEN od.discount <= 0.10  THEN '1% - 10% Discount'
        WHEN od.discount <= 0.20  THEN '11% - 20% Discount'
        ELSE '21%+ Discount'
    END                                                                     AS discount_band,
    COUNT(*)                                                                AS line_items,
    SUM(od.quantity)                                                        AS units_sold,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS net_revenue,
    ROUND(SUM((od.quantity * od.unit_price * (1 - od.discount))
              - (od.quantity * p.cost_price)), 2)                           AS net_profit,
    ROUND(
        (SUM((od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price))
         / NULLIF(SUM(od.quantity * od.unit_price * (1 - od.discount)), 0)) * 100,
        2
    )                                                                       AS profit_margin_pct
FROM order_details od
INNER JOIN orders o   ON o.order_id = od.order_id
INNER JOIN products p ON p.product_id = od.product_id
WHERE o.order_status = 'Completed'
GROUP BY discount_band
ORDER BY profit_margin_pct DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q25 | Category: Regional Sales Analysis
-- Title: Customer Home Region vs Shipping Region Fulfillment Match
-- SQL Concepts: Multi-table JOIN, CASE comparison, GROUP BY
-- Business Question: How often do orders ship outside the customer's registered region?
-- -----------------------------------------------------------------------------
SELECT
    CASE
        WHEN c.region = o.shipping_region THEN 'In-Region Fulfillment'
        ELSE 'Cross-Region Fulfillment'
    END                                                                     AS fulfillment_scope,
    COUNT(DISTINCT o.order_id)                                              AS completed_orders,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS realized_revenue,
    ROUND(
        (COUNT(DISTINCT o.order_id)::NUMERIC
         / SUM(COUNT(DISTINCT o.order_id)) OVER ()) * 100,
        2
    )                                                                       AS share_of_orders_pct
FROM orders o
INNER JOIN customers c      ON c.customer_id = o.customer_id
INNER JOIN order_details od ON od.order_id = o.order_id
WHERE o.order_status = 'Completed'
GROUP BY fulfillment_scope
ORDER BY completed_orders DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q26 | Category: Time-Series Analysis
-- Title: Quarterly Sales, Profit & Margin Performance via Date Dimension
-- SQL Concepts: JOIN dim_date, GROUP BY, ORDER BY
-- Business Question: How have sales and profit evolved quarter by quarter?
-- -----------------------------------------------------------------------------
SELECT
    d.year,
    d.quarter,
    d.quarter_label,
    COUNT(DISTINCT o.order_id)                                              AS completed_orders,
    SUM(od.quantity)                                                        AS units_sold,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS realized_revenue,
    ROUND(SUM((od.quantity * od.unit_price * (1 - od.discount))
              - (od.quantity * p.cost_price)), 2)                           AS realized_profit,
    ROUND(
        (SUM((od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price))
         / NULLIF(SUM(od.quantity * od.unit_price * (1 - od.discount)), 0)) * 100,
        2
    )                                                                       AS profit_margin_pct
FROM orders o
INNER JOIN dim_date d       ON d.full_date = o.order_date
INNER JOIN order_details od ON od.order_id = o.order_id
INNER JOIN products p       ON p.product_id = od.product_id
WHERE o.order_status = 'Completed'
GROUP BY d.year, d.quarter, d.quarter_label
ORDER BY d.year, d.quarter;
