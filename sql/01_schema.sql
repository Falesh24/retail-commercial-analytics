-- 1. Dimension: Country
CREATE TABLE dim_country (
    country_id SERIAL PRIMARY KEY,
    country_name VARCHAR(100) UNIQUE NOT NULL,
    region_group VARCHAR(20) NOT NULL -- 'UK' vs 'International'
);

-- 2. Dimension: Date
CREATE TABLE dim_date (
    date_key INTEGER PRIMARY KEY, -- YYYYMMDD format
    full_date DATE UNIQUE NOT NULL,
    year INTEGER NOT NULL,
    quarter INTEGER NOT NULL,
    month INTEGER NOT NULL,
    month_name VARCHAR(15) NOT NULL,
    year_month VARCHAR(7) NOT NULL, -- YYYY-MM
    day_of_week VARCHAR(15) NOT NULL,
    is_weekend BOOLEAN NOT NULL
);

-- 3. Dimension: Product
CREATE TABLE dim_product (
    stock_code VARCHAR(30) PRIMARY KEY,
    description TEXT,
    is_non_product_code BOOLEAN NOT NULL DEFAULT FALSE
);

-- 4. Dimension: Customer
CREATE TABLE dim_customer (
    customer_id INTEGER PRIMARY KEY,
    primary_country_id INTEGER REFERENCES dim_country(country_id),
    first_purchase_date DATE,
    cohort_month VARCHAR(7) -- YYYY-MM
);

-- 5. Synthetic Management Targets (Documented Baseline)
CREATE TABLE fact_monthly_targets (
    year_month VARCHAR(7) PRIMARY KEY,
    target_net_revenue NUMERIC(14, 2) NOT NULL,
    operating_budget NUMERIC(14, 2) NOT NULL,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE
);

-- 6. Synthetic Product Cost Assumptions (Documented Baseline)
CREATE TABLE fact_product_costs (
    stock_code VARCHAR(30) PRIMARY KEY REFERENCES dim_product(stock_code),
    assumed_cogs_ratio NUMERIC(5, 4) NOT NULL,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE
);

-- 7. Fact Table: Sales & Adjustments
CREATE TABLE fact_sales (
    line_id BIGSERIAL PRIMARY KEY,
    invoice_no VARCHAR(25) NOT NULL,
    invoice_ts TIMESTAMP NOT NULL,
    stock_code VARCHAR(30) NOT NULL REFERENCES dim_product(stock_code),
    customer_id INTEGER REFERENCES dim_customer(customer_id), -- Nullable for guest checkouts
    date_key INTEGER NOT NULL REFERENCES dim_date(date_key),
    country_id INTEGER NOT NULL REFERENCES dim_country(country_id),
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(12, 4) NOT NULL,
    line_amount NUMERIC(14, 2) NOT NULL,
    tx_type VARCHAR(20) NOT NULL, -- 'SALE', 'CANCELLATION', 'ADJUSTMENT'
    is_wholesale BOOLEAN NOT NULL
);

CREATE INDEX idx_fact_sales_date ON fact_sales(date_key);
CREATE INDEX idx_fact_sales_customer ON fact_sales(customer_id);
CREATE INDEX idx_fact_sales_stock ON fact_sales(stock_code);
CREATE INDEX idx_fact_sales_type ON fact_sales(tx_type);

SELECT tx_type, COUNT(*) AS row_count, ROUND(SUM(line_amount), 2) AS total_gbp
FROM fact_sales
GROUP BY tx_type
ORDER BY total_gbp DESC;
