# Analytical Methodology, Governance & Modeling Assumptions

## 1. Observed Historical Records vs. Simulated Planning Baselines
To build a realistic commercial variance and gross margin MIS without fabricating historical facts, this project strictly separates observed UCI Online Retail II records from simulated planning baselines:

| Component | Source / Status | Methodology & Scope |
|---|---|---|
| **Transactions (`fact_sales`)** | **100% Observed UCI Data** | `1,067,371` raw rows deduplicated to `1,033,036` unique records (`34,335` exact duplicates removed) across Dec 2009 – Dec 2011. |
| **Dimensions (`dim_date`, `dim_product`, `dim_customer`, `dim_country`)** | **100% Observed UCI Data** | `4,711` physical merchandise SKUs (`is_non_product_code = FALSE`), `5,852` registered buyers, `235,151` guest checkout lines (`CustomerID IS NULL`), and `43` countries. |
| **Statistical Inference (`SciPy` & `Statsmodels`)** | **100% Observed UCI Data** | All Cohort Retention, RFM segmentation, IQR/Modified Z-Score anomaly checks, Two-Proportion Z-Tests, Mann-Whitney U, Chi-Square, and Spearman correlations run exclusively on observed transactions. |
| **Monthly Targets (`fact_monthly_targets`)** | **Simulated Management Assumption** | Smoothed rolling baseline with a `+4%` commercial stretch target used strictly for monthly variance (`target_variance_gbp`) and attainment (`target_attainment_pct`) modeling. |
| **Unit Product Cost (`fact_product_costs`)** | **Simulated Management Assumption** | Because UCI Online Retail II does not publish wholesale COGS, SKU `assumed_cogs_ratio` is modeled uniformly between `45%` and `68%` (`seed=42`) to illustrate gross margin reporting. |

---

## 2. Revenue Reconciliation Bridge (`£19.66M` -> `£18.93M` -> `£18.86M`)
Every financial figure across PostgreSQL views, Excel MIS tabs, and Tableau dashboards reconciles to the penny:

| Ledger Tier | Exact GBP (£) | Rounded Display | Reporting View |
|---|---|---|---|
| **Gross Product & Order Sales (`tx_type = 'SALE'`)** | `£19,656,816.70` | **£19.66M** | `vw_monthly_commercial_mis` (Tab 1) |
| *Less:* C-Prefixed Credit Notes / Cancellations (`tx_type = 'CANCELLATION'`) | `-£722,623.49` | **-£722.6K** | `vw_monthly_commercial_mis` (Tab 1) |
| **Physical Merchandise Net Revenue (`is_non_product_code = FALSE`)** | **`£18,929,650.44`** | **£18.93M** | `vw_product_pareto` (Tab 2 ABC Pareto) |
| *Less:* Non-Product Fees & Accounting Write-Offs (`tx_type = 'ADJUSTMENT'`) | `-£78,659.53` | **-£78.7K** | `vw_monthly_commercial_mis` (Tab 1) |
| **Total Net Realized Revenue (All `fact_sales` lines)** | **`£18,855,533.68`** | **£18.86M** | `vw_monthly_commercial_mis` (Tab 1) |

---

## 3. Statistical & Cohort Modeling Rules
1. **Immature Cohort Masking:** Because observation ends in `2011-12`, future unobserved cohort months (`cohort_month + index > 2011-12`) are masked as `NULL` rather than `0.0%` so cohort averages reflect mature cohorts only.
2. **Credit-Note Document Classification:** Because UCI `C`-prefixed credit notes do not contain foreign-key links to original sales invoices, return frequency (`4.66%` bulk vs. `69.42%` small-basket) and financial severity (`£55.37` vs. `£12.45` median loss) are evaluated at the document level across bulk (`Qty >= 12`) and small-basket (`Qty < 12`) tiers.
3. **Price–Order Volume Association:** Cross-SKU Spearman rank correlation (`ρ = -0.372`) measures monotonic association across product price tiers rather than longitudinal single-SKU price elasticity.
