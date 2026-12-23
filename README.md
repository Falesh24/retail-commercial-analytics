# End-to-End Retail Commercial Performance & Customer Retention Analytics

An end-to-end commercial analytics, data engineering, and statistical inference pipeline built on **1,067,371 raw transaction records** (`£19.66M` gross sales; `£18.86M` net realized revenue) from the **UCI Online Retail II** dataset (Dec 2009 – Dec 2011).

- **Live Interactive Tableau Public Dashboard:** [View Commercial & Retention Dashboard](https://public.tableau.com/app/profile/falesh.sahu/viz/CommercialPerformanceCustomerRetentionAnalytics/ExecutiveCommercialTargetPerformance)
- **Tech Stack:** PostgreSQL (7-Table Star Schema, CTEs, Window Functions) · Python (`pandas`, `SciPy`, `Statsmodels`, `SQLAlchemy`) · Excel Commercial MIS (`XLOOKUP`, `SUMIFS`, `COUNTIFS`, Conditional Formatting) · Tableau Public

---

## Architecture & Pipeline Overview

```text
UCI Online Retail II (1,067,371 Raw Rows)
       │
       ▼  [Python ETL & Governance Profiling: 01_ingest_and_profile.py]
       │  • Deduplicated 34,335 exact duplicate lines -> 1,033,036 clean records
       │  • Segregated SALE (£19.66M), CANCELLATION (-£722.6K), ADJUSTMENT (-£78.7K)
       ▼
PostgreSQL Star Schema (7 Tables + 4 Analytical Views)
       │  • fact_sales, dim_date, dim_product, dim_customer, dim_country
       │  • fact_monthly_targets & fact_product_costs (documented planning baselines)
       │
       ├──► [Python Statistical & Retention Engine: 02_cohort_rfm_stats.py & 04_fix_cohort_and_export.py]
       │      • Mature Cohort Retention Matrix (Month 0 -> Month 12, immature months masked NULL)
       │      • RFM Customer Segmentation across 5,852 registered buyers
       │      • IQR & Modified Z-Score (|Z| > 3.5) anomaly audit across 68,822 invoices
       │      • Hypothesis testing: Two-Proportion Z-Test, Mann-Whitney U, Chi-Square, Spearman Rank
       │
       ├──► [2-Tab Executive Excel MIS: excel/Retail_Commercial_MIS.xlsx]
       │      • Tab 1: Monthly Commercial & Target Attainment MIS (91.8% weighted attainment)
       │      • Tab 2: ABC Product Pareto (80/15/5 split) & Data Quality Exception Log
       │
       └──► [2-Page Tableau Public Dashboard]
              • Page 1: Executive Commercial & Target Performance
              • Page 2: Customer Retention, RFM & Statistical Drivers
```

---

## Key Commercial & Statistical Findings

1. **80/15/5 Product Pareto Concentration (`4,711` Physical SKUs = `£18.93M`):**
   - **Class A (`1,038` SKUs — `22.0%` of catalog)** generates **£15.14M (`80.0%`)** of physical merchandise net revenue, led by *Regency Cakestand 3 Tier* (`£314.0K`).
   - **Class B (`1,258` SKUs — `26.7%`)** drives **£2.84M (`15.0%`)**, while **Class C (`2,415` SKUs — `51.3%`)** contributes just **£0.95M (`5.0%`)**.
2. **RFM Revenue Concentration & Churn Exposure (`5,852` Registered Customers):**
   - **Champions (`1,289` buyers — `22.0%`)** drive **£11.36M (`69.41%` of registered net revenue)** with an average of **17.0 orders** and **20.0-day recency**.
   - **At-Risk High Value (`828` buyers)** represent **£1.43M (`8.76%`)** in recoverable churn exposure (`avg recency: 368 days`).
3. **Credit-Note Incidence vs. Financial Severity (`p < 0.0001`):**
   - Small-basket documents (`Qty < 12`) account for **75.6% of all credit notes (`5,628 / 7,440`)** (`69.42%` share vs. `4.66%` for bulk `Qty >= 12` documents; `Two-Proportion Z = -145.25, p < 0.0001`).
   - However, median bulk credit-note loss is **4.4x higher (`£55.37` vs. `£12.45`, Mann-Whitney `U = 8,924,450, p < 0.0001`)**, driving **76.9% (`-£555.4K`)** of total cancellation losses.
4. **Geographic Repeat Loyalty & Anomaly Audit:**
   - **UK (`72.52%`, 95% CI: `71.30%–73.70%`)** vs. **International (`70.66%`, 95% CI: `66.59%–74.41%`)** repeat-purchase rates show **no statistically significant difference (`Chi-Square = 0.726, p = 0.394`)**, proving international buyers retain equally well once acquired.
   - **IQR (`> £601.80`, `7.92%`)** and **Modified Z-Score (`|Z| > 3.5`, `7.05%`)** outlier auditing across **68,822 completed invoices** confirmed that **67.77%** of extreme positive outliers are legitimate B2B bulk wholesale orders (`Qty >= 12`).
   - Cross-SKU unit price negatively associates with demand volume (**Spearman `ρ = -0.372, p < 0.0001`**) and positively associates with return frequency (**`ρ = +0.150, p < 0.0001`**).

---

## Visual Previews

### Tableau Public — Executive Commercial & Target Performance
![Executive Commercial Dashboard](screenshots/tableau_exec_dashboard.png)

### Tableau Public — Customer Retention, RFM & Statistical Drivers
![Retention & RFM Dashboard](screenshots/tableau_cohort_rfm.png)

### Excel Commercial MIS & ABC Pareto Audit
![Excel Target MIS](screenshots/excel_tab1_mis.png)
![Excel Target MIS Chart](screenshots/excel_tab1_mis_chart.png)
![Excel ABC Pareto & DQ Audit](screenshots/excel_tab2_pareto.png)

---

## Repository Structure

- `sql/` — PostgreSQL Star Schema DDL (`01_schema.sql`) and 4 analytical views (`02_analytical_views.sql`).
- `python/` — Deduplication & ingestion (`01_ingest_and_profile.py`), Cohort/RFM/Anomaly/Hypothesis tests (`02_cohort_rfm_stats.py`), BI exports (`03_export_bi_datasets.py`), and immature cohort masking (`04_fix_cohort_and_export.py`).
- `excel/` — Dynamic 2-tab commercial MIS workbook (`Retail_Commercial_MIS.xlsx`).
- `data/` — Raw dataset download instructions (`data/raw/README.md`) and clean processed outputs (`data/processed/`).
- `docs/` — Methodology, simulated planning assumptions, and revenue reconciliation (`docs/assumptions.md`).
