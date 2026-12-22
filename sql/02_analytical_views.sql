-- sql/02_analytical_views.sql

-- 1. Executive Monthly Commercial & Target Variance MIS (Uses CTE + LAG + LEFT JOIN)
CREATE OR REPLACE VIEW vw_monthly_commercial_mis AS
WITH monthly_agg AS (
    SELECT
        d.year,
        d.month,
        d.month_name,
        d.year_month,
        ROUND(SUM(CASE WHEN f.tx_type = 'SALE' THEN f.line_amount ELSE 0 END), 2) AS gross_sales_gbp,
        ROUND(SUM(CASE WHEN f.tx_type = 'CANCELLATION' THEN f.line_amount ELSE 0 END), 2) AS cancellations_gbp,
        ROUND(SUM(CASE WHEN f.tx_type = 'ADJUSTMENT' THEN f.line_amount ELSE 0 END), 2) AS adjustments_gbp,
        ROUND(SUM(f.line_amount), 2) AS net_realized_revenue_gbp,
        COUNT(DISTINCT CASE WHEN f.tx_type = 'SALE' THEN f.invoice_no END) AS completed_orders,
        COUNT(DISTINCT CASE WHEN f.tx_type = 'CANCELLATION' THEN f.invoice_no END) AS cancelled_orders,
        COUNT(DISTINCT CASE WHEN f.tx_type = 'SALE' THEN f.customer_id END) AS active_registered_buyers,
        ROUND(SUM(CASE WHEN f.tx_type = 'SALE' AND f.customer_id IS NULL THEN f.line_amount ELSE 0 END), 2) AS guest_checkout_sales_gbp
    FROM fact_sales f
    JOIN dim_date d ON f.date_key = d.date_key
    GROUP BY d.year, d.month, d.month_name, d.year_month
)
SELECT
    m.*,
    ROUND(ABS(m.cancellations_gbp) / NULLIF(m.gross_sales_gbp, 0) * 100, 2) AS cancellation_rate_pct,
    ROUND(m.net_realized_revenue_gbp / NULLIF(m.completed_orders, 0), 2) AS avg_order_value_gbp,
    LAG(m.net_realized_revenue_gbp) OVER (ORDER BY m.year_month) AS prev_month_net_gbp,
    ROUND(
        (m.net_realized_revenue_gbp - LAG(m.net_realized_revenue_gbp) OVER (ORDER BY m.year_month))
        / NULLIF(LAG(m.net_realized_revenue_gbp) OVER (ORDER BY m.year_month), 0) * 100,
        2
    ) AS mom_growth_pct,
    t.target_net_revenue AS target_net_gbp,
    ROUND(m.net_realized_revenue_gbp - t.target_net_revenue, 2) AS target_variance_gbp,
    ROUND(m.net_realized_revenue_gbp / NULLIF(t.target_net_revenue, 0) * 100, 2) AS target_attainment_pct
FROM monthly_agg m
LEFT JOIN fact_monthly_targets t ON m.year_month = t.year_month
ORDER BY m.year_month;

-- 2. Product Pareto & Margin Concentration View (Uses RANK() + Cumulative Pareto Share)
CREATE OR REPLACE VIEW vw_product_pareto AS
WITH sku_perf AS (
    SELECT
        p.stock_code,
        p.description,
        ROUND(SUM(CASE WHEN f.tx_type = 'SALE' THEN f.line_amount ELSE 0 END), 2) AS gross_sales_gbp,
        ROUND(SUM(CASE WHEN f.tx_type = 'CANCELLATION' THEN f.line_amount ELSE 0 END), 2) AS cancellations_gbp,
        ROUND(SUM(f.line_amount), 2) AS net_revenue_gbp,
        SUM(CASE WHEN f.tx_type = 'SALE' THEN f.quantity ELSE 0 END) AS units_sold,
        ROUND(SUM(f.line_amount * (1 - c.assumed_cogs_ratio)), 2) AS est_gross_margin_gbp
    FROM fact_sales f
    JOIN dim_product p ON f.stock_code = p.stock_code
    LEFT JOIN fact_product_costs c ON p.stock_code = c.stock_code
    WHERE p.is_non_product_code = FALSE
    GROUP BY p.stock_code, p.description
    HAVING SUM(f.line_amount) > 0
)
SELECT
    RANK() OVER (ORDER BY net_revenue_gbp DESC) AS revenue_rank,
    stock_code,
    description,
    gross_sales_gbp,
    cancellations_gbp,
    net_revenue_gbp,
    units_sold,
    est_gross_margin_gbp,
    ROUND(net_revenue_gbp / SUM(net_revenue_gbp) OVER () * 100, 4) AS revenue_share_pct,
    ROUND(SUM(net_revenue_gbp) OVER (ORDER BY net_revenue_gbp DESC) / SUM(net_revenue_gbp) OVER () * 100, 2) AS cumulative_revenue_pct
FROM sku_perf;

-- 3. Country & Region Performance View (UK vs International)
CREATE OR REPLACE VIEW vw_country_performance AS
SELECT
    c.country_name,
    c.region_group,
    COUNT(DISTINCT CASE WHEN f.tx_type = 'SALE' THEN f.invoice_no END) AS completed_orders,
    COUNT(DISTINCT CASE WHEN f.tx_type = 'SALE' THEN f.customer_id END) AS unique_buyers,
    ROUND(SUM(CASE WHEN f.tx_type = 'SALE' THEN f.line_amount ELSE 0 END), 2) AS gross_sales_gbp,
    ROUND(SUM(CASE WHEN f.tx_type = 'CANCELLATION' THEN f.line_amount ELSE 0 END), 2) AS cancellations_gbp,
    ROUND(SUM(f.line_amount), 2) AS net_revenue_gbp,
    ROUND(ABS(SUM(CASE WHEN f.tx_type = 'CANCELLATION' THEN f.line_amount ELSE 0 END))
          / NULLIF(SUM(CASE WHEN f.tx_type = 'SALE' THEN f.line_amount ELSE 0 END), 0) * 100, 2) AS cancellation_rate_pct
FROM fact_sales f
JOIN dim_country c ON f.country_id = c.country_id
GROUP BY c.country_name, c.region_group
ORDER BY net_revenue_gbp DESC;

-- 4. Data Quality & Leakage Audit View
CREATE OR REPLACE VIEW vw_data_quality_audit AS
SELECT
    tx_type,
    CASE WHEN customer_id IS NULL THEN 'Guest / Missing CustomerID' ELSE 'Registered Customer' END AS customer_status,
    CASE WHEN is_wholesale THEN 'Wholesale (Qty >= 12)' ELSE 'Retail (Qty < 12)' END AS order_tier,
    COUNT(*) AS line_items,
    COUNT(DISTINCT invoice_no) AS distinct_invoices,
    ROUND(SUM(line_amount), 2) AS total_amount_gbp
FROM fact_sales
GROUP BY 1, 2, 3
ORDER BY tx_type, total_amount_gbp DESC;




-- Check 1: Top 5 Months by Net Revenue & Target Attainment
SELECT year_month, gross_sales_gbp, cancellations_gbp, net_realized_revenue_gbp, cancellation_rate_pct, mom_growth_pct, target_attainment_pct
FROM vw_monthly_commercial_mis
ORDER BY net_realized_revenue_gbp DESC
LIMIT 5;

-- Check 2: Top 5 Countries & Data Quality Summary
SELECT * FROM vw_country_performance LIMIT 5;
SELECT * FROM vw_data_quality_audit;

