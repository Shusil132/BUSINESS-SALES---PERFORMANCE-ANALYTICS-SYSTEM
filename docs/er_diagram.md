# Entity-Relationship Diagram — `business_sales_db`

## Mermaid ER Diagram

```mermaid
erDiagram
    DIM_DATE ||--o{ ORDERS : "tracks order_date"
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--|{ ORDER_DETAILS : "contains"
    PRODUCTS ||--o{ ORDER_DETAILS : "included in"
    ORDERS ||--o{ PAYMENTS : "settled via"

    DIM_DATE {
        INTEGER date_key PK "YYYYMMDD"
        DATE full_date UK
        SMALLINT year
        SMALLINT quarter
        VARCHAR quarter_label
        SMALLINT month
        VARCHAR month_name
        VARCHAR month_short
        VARCHAR year_month
        SMALLINT week_of_year
        SMALLINT day_of_month
        SMALLINT day_of_week
        VARCHAR day_name
        BOOLEAN is_weekend
        SMALLINT fiscal_year
        SMALLINT fiscal_quarter
    }

    CUSTOMERS {
        INTEGER customer_id PK
        VARCHAR customer_name
        VARCHAR email UK
        VARCHAR phone
        VARCHAR gender
        VARCHAR city
        VARCHAR state
        VARCHAR region
        DATE registration_date
    }

    PRODUCTS {
        INTEGER product_id PK
        VARCHAR product_name
        VARCHAR category
        VARCHAR sub_category
        NUMERIC unit_price
        NUMERIC cost_price
        INTEGER stock_quantity
        TIMESTAMP created_at
    }

    ORDERS {
        INTEGER order_id PK
        INTEGER customer_id FK
        DATE order_date FK
        VARCHAR order_status
        VARCHAR shipping_city
        VARCHAR shipping_region
    }

    ORDER_DETAILS {
        INTEGER order_detail_id PK
        INTEGER order_id FK
        INTEGER product_id FK
        INTEGER quantity
        NUMERIC unit_price
        NUMERIC discount
    }

    PAYMENTS {
        INTEGER payment_id PK
        INTEGER order_id FK
        DATE payment_date
        VARCHAR payment_method
        VARCHAR payment_status
        NUMERIC amount
    }
```

## Relationships & Referential Integrity Rules

| Relationship | Cardinality | Foreign Key | On Update | On Delete | Rationale |
|---|---|---|---|---|---|
| `customers` -> `orders` | 1 : N | `orders.customer_id` | `CASCADE` | `RESTRICT` | Prevents deleting customers with historical orders |
| `dim_date` -> `orders` | 1 : N | `orders.order_date -> dim_date.full_date` | `CASCADE` | `RESTRICT` | Enforces valid calendar dates for BI time intelligence |
| `orders` -> `order_details` | 1 : N | `order_details.order_id` | `CASCADE` | `CASCADE` | Line items cannot exist independently of their order |
| `products` -> `order_details` | 1 : N | `order_details.product_id` | `CASCADE` | `RESTRICT` | Protects product sales history from accidental deletion |
| `orders` -> `payments` | 1 : N | `payments.order_id` | `CASCADE` | `CASCADE` | Payment attempts belong to a specific order |

## Canonical Revenue & Profit Definitions

- **Line Net Revenue**: `quantity * unit_price * (1 - discount)`
- **Line Cost (COGS)**: `quantity * products.cost_price`
- **Line Profit**: `Line Net Revenue - Line Cost`
- **Realized Revenue**: `SUM(Line Net Revenue)` restricted to `orders.order_status = 'Completed'`
- **Anti-Double-Counting Rule**: Never sum `payments.amount` to calculate sales revenue, as an order may have multiple payment attempts (`Failed` followed by `Completed`, `Pending`, or `Refunded`).

## Verified PostgreSQL 18 Schema Summary

- **Database**: `business_sales_db` (`PostgreSQL 18.6`)
- **Base Tables (6)**: `dim_date` (`4,018` rows from `2020-01-01` to `2030-12-31`), `customers`, `products`, `orders`, `order_details`, `payments`
- **Constraints**: 6 Primary Keys, 5 Foreign Keys, 2 Unique (`customers.email`, `dim_date.full_date`), 21 Check Constraints, 51 Not-Null Constraints
- **Indexes (21)**: Primary/Unique indexes plus targeted B-tree indexes on `dim_date(year, month)`, `customers(region)`, `customers(registration_date)`, `products(category, sub_category)`, `orders(customer_id)`, `orders(order_date)`, `orders(order_status)`, `orders(shipping_region)`, `order_details(order_id)`, `order_details(product_id)`, `payments(order_id)`, `payments(payment_status)`, and `payments(payment_method)`.
