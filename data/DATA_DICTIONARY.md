# Data Dictionary — Business Sales & Performance Analytics System

**Database:** `business_sales_db` (PostgreSQL 18)  
**Generation Seed:** `RANDOM_SEED=42` (`database/generate_datasets.py`)

---

## 1. Raw, Dirty & Processed File Inventory

| Location | Contents | Purpose | Mutability |
|---|---|---|---|
| `data/raw/*.csv` | `customers.csv` (1,200), `products.csv` (120), `orders.csv` (10,500), `order_details.csv` (26,846), `payments.csv` (11,087) | Clean, referentially valid source datasets | **Immutable** (never overwritten by cleaning) |
| `data/raw/dirty_sales_data/*.csv` | `dirty_customers.csv`, `dirty_products.csv`, `dirty_orders.csv`, `dirty_order_details.csv`, `dirty_payments.csv` | Controlled data-quality test set with nulls, duplicates, casing/whitespace noise, invalid dates, negative/out-of-range numbers, and orphaned FKs | **Immutable** |
| `data/processed/clean_validated/` | Cleaned CSVs + `data_quality_report.json` + `data_quality_report.md` | Verified clean snapshots & audit report | Generated |
| `data/processed/dirty_cleaned/` | Cleaned CSVs + `data_quality_report.json` + `data_quality_report.md` | Output of automated cleaning pipeline on dirty test data | Generated |

---

## 2. Table & Column Specifications

### A. `dim_date` (Date Dimension — 4,018 rows, 2020-01-01 to 2030-12-31)

| Column | PostgreSQL Type | Nullable | Constraints | Description & Example |
|---|---|---|---|---|
| `date_key` | `INTEGER` | NO | `PRIMARY KEY` | Surrogate integer key in `YYYYMMDD` format (e.g., `20250315`) |
| `full_date` | `DATE` | NO | `UNIQUE` | Calendar date (`2025-03-15`) |
| `year` | `SMALLINT` | NO | — | 4-digit calendar year (`2025`) |
| `quarter` | `SMALLINT` | NO | `CHECK (quarter BETWEEN 1 AND 4)` | Calendar quarter number (`1`–`4`) |
| `quarter_label` | `VARCHAR(10)` | NO | — | Formatted year-quarter label (`2025-Q1`) |
| `month` | `SMALLINT` | NO | `CHECK (month BETWEEN 1 AND 12)` | Calendar month number (`1`–`12`) |
| `month_name` | `VARCHAR(15)` | NO | — | Full month name (`March`) |
| `month_short` | `VARCHAR(3)` | NO | — | 3-letter month abbreviation (`Mar`) |
| `year_month` | `VARCHAR(7)` | NO | — | Sortable year-month string (`2025-03`) |
| `week_of_year` | `SMALLINT` | NO | `CHECK (week_of_year BETWEEN 1 AND 53)` | ISO week number (`1`–`53`) |
| `day_of_month` | `SMALLINT` | NO | `CHECK (day_of_month BETWEEN 1 AND 31)` | Day of month (`1`–`31`) |
| `day_of_week` | `SMALLINT` | NO | `CHECK (day_of_week BETWEEN 1 AND 7)` | ISO weekday (`1` = Monday, `7` = Sunday) |
| `day_name` | `VARCHAR(15)` | NO | — | Full weekday name (`Saturday`) |
| `is_weekend` | `BOOLEAN` | NO | — | `TRUE` for Saturday/Sunday, else `FALSE` |
| `fiscal_year` | `SMALLINT` | NO | — | Calendar-aligned fiscal year |
| `fiscal_quarter` | `SMALLINT` | NO | `CHECK (fiscal_quarter BETWEEN 1 AND 4)` | Calendar-aligned fiscal quarter (`1`–`4`) |

---

### B. `customers` (`customers.csv` — 1,200 rows)

| Column | PostgreSQL Type | Nullable | Constraints | Description & Example |
|---|---|---|---|---|
| `customer_id` | `INTEGER` | NO | `PRIMARY KEY` (Identity) | Unique customer identifier (`1`–`1200`) |
| `customer_name` | `VARCHAR(150)` | NO | `CHECK (LENGTH(TRIM(customer_name)) > 0)` | Customer full name (`Ananya Sharma`) |
| `email` | `VARCHAR(255)` | NO | `UNIQUE` | Unique lowercase customer email (`ananya.sharma.1@gmail.com`) |
| `phone` | `VARCHAR(30)` | NO | — | Contact phone number (`+91-9876543210`) |
| `gender` | `VARCHAR(20)` | NO | `CHECK (gender IN ('Male','Female','Non-Binary','Other'))` | Customer gender |
| `city` | `VARCHAR(100)` | NO | — | Customer city (`Mumbai`, `Bengaluru`, `Delhi`, etc.) |
| `state` | `VARCHAR(100)` | NO | — | Customer state (`Maharashtra`, `Karnataka`, etc.) |
| `region` | `VARCHAR(50)` | NO | `CHECK (region IN ('North','South','East','West','Central'))` | Business sales region |
| `registration_date` | `DATE` | NO | — | Date customer registered (`2022-06-01` to `2026-10-31`) |

---

### C. `products` (`products.csv` — 120 rows)

| Column | PostgreSQL Type | Nullable | Constraints | Description & Example |
|---|---|---|---|---|
| `product_id` | `INTEGER` | NO | `PRIMARY KEY` (Identity) | Unique product identifier (`1`–`120`) |
| `product_name` | `VARCHAR(200)` | NO | `CHECK (LENGTH(TRIM(product_name)) > 0)` | Product SKU display name (`ProBook Standard #001`) |
| `category` | `VARCHAR(100)` | NO | — | Top-level category (`Electronics`, `Home & Kitchen`, `Fashion`, `Office & Stationery`, `Sports & Fitness`, `Beauty & Personal Care`) |
| `sub_category` | `VARCHAR(100)` | NO | — | Product sub-category (18 sub-categories across 6 categories) |
| `unit_price` | `NUMERIC(12, 2)` | NO | `CHECK (unit_price > 0)` | Catalog selling price per unit |
| `cost_price` | `NUMERIC(12, 2)` | NO | `CHECK (cost_price >= 0)` | Unit procurement/COGS cost |
| `stock_quantity` | `INTEGER` | NO | `CHECK (stock_quantity >= 0)` | Current warehouse inventory units |
| `created_at` | `TIMESTAMP` | NO | `DEFAULT CURRENT_TIMESTAMP` | Catalog creation timestamp |

---

### D. `orders` (`orders.csv` — 10,500 rows)

| Column | PostgreSQL Type | Nullable | Constraints | Description & Example |
|---|---|---|---|---|
| `order_id` | `INTEGER` | NO | `PRIMARY KEY` (Identity) | Unique order identifier (`1`–`10500`) |
| `customer_id` | `INTEGER` | NO | `FK -> customers(customer_id)` | Purchasing customer ID |
| `order_date` | `DATE` | NO | `FK -> dim_date(full_date)` | Order placement date (`2023-01-01` to `2026-11-30`, always `>= registration_date`) |
| `order_status` | `VARCHAR(30)` | NO | `CHECK (order_status IN ('Completed','Pending','Processing','Cancelled'))` | Fulfillment lifecycle status |
| `shipping_city` | `VARCHAR(100)` | NO | — | Destination city for shipment |
| `shipping_region` | `VARCHAR(50)` | NO | `CHECK (shipping_region IN ('North','South','East','West','Central'))` | Destination sales region |

---

### E. `order_details` (`order_details.csv` — 26,846 rows)

| Column | PostgreSQL Type | Nullable | Constraints | Description & Example |
|---|---|---|---|---|
| `order_detail_id` | `INTEGER` | NO | `PRIMARY KEY` (Identity) | Unique line-item identifier (`1`–`26846`) |
| `order_id` | `INTEGER` | NO | `FK -> orders(order_id)` | Parent order ID |
| `product_id` | `INTEGER` | NO | `FK -> products(product_id)` | Purchased product ID |
| `quantity` | `INTEGER` | NO | `CHECK (quantity > 0)` | Units purchased (`1`–`6`) |
| `unit_price` | `NUMERIC(12, 2)` | NO | `CHECK (unit_price > 0)` | Unit price charged on the order line |
| `discount` | `NUMERIC(5, 4)` | NO | `CHECK (discount >= 0 AND discount < 1)` | Fractional discount rate (`0.0000`–`0.2500`, where `0.1000` = 10% off) |

---

### F. `payments` (`payments.csv` — 11,087 rows)

| Column | PostgreSQL Type | Nullable | Constraints | Description & Example |
|---|---|---|---|---|
| `payment_id` | `INTEGER` | NO | `PRIMARY KEY` (Identity) | Unique payment attempt identifier (`1`–`11087`) |
| `order_id` | `INTEGER` | NO | `FK -> orders(order_id)` | Associated order ID |
| `payment_date` | `DATE` | NO | — | Date of payment transaction (`>= order_date`) |
| `payment_method` | `VARCHAR(50)` | NO | `CHECK (payment_method IN ('Credit Card','Debit Card','UPI','Net Banking','PayPal','Cash on Delivery'))` | Payment instrument used |
| `payment_status` | `VARCHAR(30)` | NO | `CHECK (payment_status IN ('Completed','Pending','Failed','Refunded'))` | Transaction outcome (orders may have a `Failed` retry or `Refunded` entry) |
| `amount` | `NUMERIC(12, 2)` | NO | `CHECK (amount >= 0)` | Transaction amount matching order net total |

---

## 3. Derived Business Calculations

- **Line Gross Amount**: `quantity * unit_price`
- **Line Net Revenue**: `quantity * unit_price * (1 - discount)`
- **Line Cost (COGS)**: `quantity * products.cost_price`
- **Line Profit**: `Line Net Revenue - Line Cost`
- **Realized Revenue**: `SUM(Line Net Revenue)` restricted strictly to `orders.order_status = 'Completed'`
- **Average Order Value (AOV)**: `Realized Revenue / COUNT(DISTINCT completed order_id)`
- **Profit Margin (%)**: `(Realized Profit / Realized Revenue) * 100`
