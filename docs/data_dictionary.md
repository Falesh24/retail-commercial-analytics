# Star Schema Data Dictionary (`retail_analytics`)

## Fact & Planning Tables
- **`fact_sales` (`1,033,036` rows):** Grain = 1 deduplicated invoice line item (`line_id`, `invoice_no`, `invoice_ts`, `stock_code`, `customer_id`, `date_key`, `country_id`, `quantity`, `unit_price`, `line_amount`, `tx_type`, `is_wholesale`).
- **`fact_monthly_targets` (`25` rows):** Monthly simulated management revenue targets (`year_month`, `target_net_revenue`, `operating_budget`, `is_synthetic`).
- **`fact_product_costs` (`5,305` rows):** SKU-level simulated COGS ratios (`stock_code`, `assumed_cogs_ratio`, `is_synthetic`).

## Dimension Tables
- **`dim_date` (`739` rows):** Calendar attributes (`date_key`, `full_date`, `year`, `quarter`, `month`, `month_name`, `year_month`, `day_of_week`, `is_weekend`).
- **`dim_product` (`5,305` rows):** Catalog attributes (`stock_code`, `description`, `is_non_product_code` flagging fees like `POST`, `DOT`, `M`, `BANK CHARGES`).
- **`dim_customer` (`5,852` rows):** Registered buyer attributes (`customer_id`, `primary_country_id`, `first_purchase_date`, `cohort_month`).
- **`dim_country` (`43` rows):** Geographic lookup (`country_id`, `country_name`, `region_group` splitting `UK` vs. `International`).
