-- ==============================================================================
-- BASIC SQL BUSINESS ANALYSIS QUERIES (Q01 - Q12)
-- Database: business_sales_db (PostgreSQL 18)
-- Concepts: SELECT, WHERE, DISTINCT, ORDER BY, GROUP BY, HAVING, LIMIT,
--           Aggregate Functions (COUNT, SUM, AVG, MIN, MAX, ROUND)
-- ==============================================================================

-- -----------------------------------------------------------------------------
-- QUERY Q01 | Category: Sales and Revenue Analysis
-- Title: Overall Realized Revenue, Profit, Completed Orders & Average Order Value
-- SQL Concepts: Aggregate functions (COUNT, SUM, ROUND, NULLIF), WHERE
-- Business Question: What is the total realized revenue, total orders, completed
--                    orders, realized profit, profit margin, and AOV?
-- -----------------------------------------------------------------------------
SELECT
    COUNT(DISTINCT o.order_id)                                              AS completed_orders,
    SUM(od.quantity)                                                        AS total_units_sold,
    ROUND(SUM(od.quantity * od.unit_price), 2)                              AS gross_sales,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS total_revenue,
    ROUND(SUM(od.quantity * p.cost_price), 2)                               AS total_cost,
    ROUND(SUM((od.quantity * od.unit_price * (1 - od.discount))
              - (od.quantity * p.cost_price)), 2)                           AS total_profit,
    ROUND(
        SUM(od.quantity * od.unit_price * (1 - od.discount))
        / NULLIF(COUNT(DISTINCT o.order_id), 0),
        2
    )                                                                       AS average_order_value,
    ROUND(
        (SUM((od.quantity * od.unit_price * (1 - od.discount)) - (od.quantity * p.cost_price))
         / NULLIF(SUM(od.quantity * od.unit_price * (1 - od.discount)), 0)) * 100,
        2
    )                                                                       AS profit_margin_pct
FROM orders o
INNER JOIN order_details od ON od.order_id = o.order_id
INNER JOIN products p       ON p.product_id = od.product_id
WHERE o.order_status = 'Completed';

-- -----------------------------------------------------------------------------
-- QUERY Q02 | Category: Order and Payment Analysis
-- Title: Order Volume and Share Distribution by Order Status
-- SQL Concepts: GROUP BY, COUNT, SUM OVER, ORDER BY
-- Business Question: How are all 10,500 orders distributed across statuses?
-- -----------------------------------------------------------------------------
SELECT
    order_status,
    COUNT(*)                                                                AS order_count,
    ROUND((COUNT(*)::NUMERIC / SUM(COUNT(*)) OVER ()) * 100, 2)             AS pct_of_orders
FROM orders
GROUP BY order_status
ORDER BY order_count DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q03 | Category: Product Performance Analysis
-- Title: Distinct Product Categories, Sub-Categories & Average Pricing
-- SQL Concepts: DISTINCT, GROUP BY, MIN, MAX, AVG, ORDER BY
-- Business Question: What product categories exist and what are their price ranges?
-- -----------------------------------------------------------------------------
SELECT
    category,
    COUNT(DISTINCT sub_category)                                            AS sub_category_count,
    COUNT(*)                                                                AS sku_count,
    ROUND(MIN(unit_price), 2)                                               AS min_unit_price,
    ROUND(AVG(unit_price), 2)                                               AS avg_unit_price,
    ROUND(MAX(unit_price), 2)                                               AS max_unit_price,
    SUM(stock_quantity)                                                     AS total_stock_units
FROM products
GROUP BY category
ORDER BY sku_count DESC, category;

-- -----------------------------------------------------------------------------
-- QUERY Q04 | Category: Regional Sales Analysis
-- Title: Registered Customer Footprint by Region and City
-- SQL Concepts: SELECT, DISTINCT, GROUP BY, COUNT, ORDER BY
-- Business Question: How are registered customers distributed across regions and cities?
-- -----------------------------------------------------------------------------
SELECT
    region,
    COUNT(DISTINCT city)                                                    AS active_cities,
    COUNT(*)                                                                AS total_customers,
    ROUND((COUNT(*)::NUMERIC / SUM(COUNT(*)) OVER ()) * 100, 2)             AS customer_share_pct
FROM customers
GROUP BY region
ORDER BY total_customers DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q05 | Category: Order and Payment Analysis
-- Title: Payment Transactions by Method and Payment Status
-- SQL Concepts: GROUP BY, COUNT, SUM, AVG, ORDER BY
-- Business Question: Which payment methods and transaction statuses appear in payments?
-- -----------------------------------------------------------------------------
SELECT
    payment_method,
    payment_status,
    COUNT(*)                                                                AS transaction_count,
    ROUND(SUM(amount), 2)                                                   AS total_transaction_amount,
    ROUND(AVG(amount), 2)                                                   AS avg_transaction_amount
FROM payments
GROUP BY payment_method, payment_status
ORDER BY payment_method, transaction_count DESC;

-- -----------------------------------------------------------------------------
-- QUERY Q06 | Category: Sales and Revenue Analysis
-- Title: High-Value Completed Orders Above $2,500 Net Revenue
-- SQL Concepts: GROUP BY, HAVING, SUM, ORDER BY, LIMIT
-- Business Question: Which completed orders exceed $2,500 in net value?
-- -----------------------------------------------------------------------------
SELECT
    o.order_id,
    o.order_date,
    o.shipping_region,
    COUNT(od.order_detail_id)                                               AS line_items,
    SUM(od.quantity)                                                        AS total_units,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS order_net_revenue
FROM orders o
INNER JOIN order_details od ON od.order_id = o.order_id
WHERE o.order_status = 'Completed'
GROUP BY o.order_id, o.order_date, o.shipping_region
HAVING SUM(od.quantity * od.unit_price * (1 - od.discount)) > 2500
ORDER BY order_net_revenue DESC
LIMIT 25;

-- -----------------------------------------------------------------------------
-- QUERY Q07 | Category: Product Performance Analysis
-- Title: Low-Stock Product Inventory Watchlist (Stock < 50 Units)
-- SQL Concepts: SELECT, WHERE, ORDER BY, LIMIT
-- Business Question: Which products currently have low warehouse inventory?
-- -----------------------------------------------------------------------------
SELECT
    product_id,
    product_name,
    category,
    sub_category,
    stock_quantity,
    unit_price,
    cost_price
FROM products
WHERE stock_quantity < 50
ORDER BY stock_quantity ASC, unit_price DESC
LIMIT 25;

-- -----------------------------------------------------------------------------
-- QUERY Q08 | Category: Profitability Analysis
-- Title: Discount Leakage and Gross-to-Net Realized Revenue Bridge
-- SQL Concepts: WHERE, SUM, AVG, ROUND
-- Business Question: How much gross sales value is discounted on completed orders?
-- -----------------------------------------------------------------------------
SELECT
    COUNT(*)                                                                AS completed_line_items,
    ROUND(AVG(od.discount) * 100, 2)                                        AS avg_discount_pct,
    ROUND(SUM(od.quantity * od.unit_price), 2)                              AS gross_sales_value,
    ROUND(SUM(od.quantity * od.unit_price * od.discount), 2)                AS total_discount_amount,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS net_realized_revenue,
    ROUND(
        (SUM(od.quantity * od.unit_price * od.discount)
         / NULLIF(SUM(od.quantity * od.unit_price), 0)) * 100,
        2
    )                                                                       AS effective_discount_rate_pct
FROM order_details od
INNER JOIN orders o ON o.order_id = od.order_id
WHERE o.order_status = 'Completed';

-- -----------------------------------------------------------------------------
-- QUERY Q09 | Category: Customer Behavior Analysis
-- Title: Annual Customer Acquisition (Registrations by Year)
-- SQL Concepts: EXTRACT, GROUP BY, COUNT, ORDER BY
-- Business Question: How many customers registered in each calendar year?
-- -----------------------------------------------------------------------------
SELECT
    EXTRACT(YEAR FROM registration_date)::INTEGER                           AS registration_year,
    COUNT(*)                                                                AS new_customers_registered
FROM customers
GROUP BY EXTRACT(YEAR FROM registration_date)::INTEGER
ORDER BY registration_year;

-- -----------------------------------------------------------------------------
-- QUERY Q10 | Category: Time-Series Analysis
-- Title: Weekend vs Weekday Sales Performance via Date Dimension
-- SQL Concepts: JOIN dim_date, GROUP BY, COUNT, SUM, ROUND
-- Business Question: How do weekend sales compare to weekday sales?
-- -----------------------------------------------------------------------------
SELECT
    d.is_weekend,
    COUNT(DISTINCT o.order_id)                                              AS completed_orders,
    SUM(od.quantity)                                                        AS units_sold,
    ROUND(SUM(od.quantity * od.unit_price * (1 - od.discount)), 2)          AS realized_revenue,
    ROUND(
        SUM(od.quantity * od.unit_price * (1 - od.discount))
        / NULLIF(COUNT(DISTINCT o.order_id), 0),
        2
    )                                                                       AS average_order_value
FROM orders o
INNER JOIN dim_date d       ON d.full_date = o.order_date
INNER JOIN order_details od ON od.order_id = o.order_id
WHERE o.order_status = 'Completed'
GROUP BY d.is_weekend
ORDER BY d.is_weekend;

-- -----------------------------------------------------------------------------
-- QUERY Q11 | Category: Profitability Analysis
-- Title: Top 15 Largest Single-Line Discounted Sales
-- SQL Concepts: SELECT, WHERE, Arithmetic expressions, ORDER BY, LIMIT
-- Business Question: Which individual order line items received the largest dollar discounts?
-- -----------------------------------------------------------------------------
SELECT
    od.order_detail_id,
    od.order_id,
    p.product_name,
    p.category,
    od.quantity,
    od.unit_price,
    ROUND(od.discount * 100, 2)                                             AS discount_pct,
    ROUND(od.quantity * od.unit_price * od.discount, 2)                     AS discount_amount,
    ROUND(od.quantity * od.unit_price * (1 - od.discount), 2)               AS net_line_revenue
FROM order_details od
INNER JOIN orders o   ON o.order_id = od.order_id
INNER JOIN products p ON p.product_id = od.product_id
WHERE o.order_status = 'Completed'
  AND od.discount > 0
ORDER BY discount_amount DESC
LIMIT 15;

-- -----------------------------------------------------------------------------
-- QUERY Q12 | Category: Order and Payment Analysis
-- Title: Orders with Multiple Payment Attempts (Anti-Double-Counting Check)
-- SQL Concepts: GROUP BY, HAVING, COUNT, SUM, ORDER BY
-- Business Question: Which orders have multiple payment records (e.g. Failed + Completed or Refunded)?
-- -----------------------------------------------------------------------------
SELECT
    order_id,
    COUNT(*)                                                                AS payment_attempt_count,
    STRING_AGG(payment_status, ' -> ' ORDER BY payment_date, payment_id)    AS payment_status_sequence,
    ROUND(SUM(amount), 2)                                                   AS naive_payment_sum
FROM payments
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY payment_attempt_count DESC, order_id
LIMIT 25;
