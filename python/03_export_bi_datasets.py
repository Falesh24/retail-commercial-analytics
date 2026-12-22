# python/03_export_bi_datasets.py
import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from scipy import stats
from statsmodels.stats.proportion import proportions_ztest

engine = create_engine("postgresql+psycopg2://falesh@localhost:5432/retail_analytics")

# 1. Re-verify Test 1 at True Invoice Level (Excluding pure zero-price stock write-offs)
df = pd.read_sql("SELECT invoice_no, quantity, line_amount, tx_type FROM fact_sales WHERE tx_type IN ('SALE', 'CANCELLATION')", engine)
inv = df.groupby("invoice_no", as_index=False).agg(
    total_abs_units=("quantity", lambda s: s.abs().sum()),
    total_abs_gbp=("line_amount", lambda s: s.abs().sum())
)
inv["is_cancelled"] = inv["invoice_no"].str.startswith("C")
inv["is_wholesale_inv"] = inv["total_abs_units"] >= 12
inv_priced = inv[inv["total_abs_gbp"] > 0]  # Exclude £0.00 damaged/missing inventory write-offs

wh = inv_priced[inv_priced["is_wholesale_inv"]]
rt = inv_priced[~inv_priced["is_wholesale_inv"]]

z_stat, p_z = proportions_ztest([wh["is_cancelled"].sum(), rt["is_cancelled"].sum()], [len(wh), len(rt)])
wh_canc_vals = wh[wh["is_cancelled"]]["total_abs_gbp"]
rt_canc_vals = rt[rt["is_cancelled"]]["total_abs_gbp"]
u_stat, p_u = stats.mannwhitneyu(wh_canc_vals, rt_canc_vals, alternative="two-sided")

print(f"[Fixed Test 1A - Invoice Two-Proportion Z-Test] Wholesale Cancellation Rate: {wh['is_cancelled'].mean()*100:.2f}% ({wh['is_cancelled'].sum():,}/{len(wh):,}) vs Retail: {rt['is_cancelled'].mean()*100:.2f}% ({rt['is_cancelled'].sum():,}/{len(rt):,}) | Z={z_stat:.3f}, p={p_z:.4e}")
print(f"[Fixed Test 1B - Invoice Mann-Whitney U Test] Median Cancelled Invoice Value: Wholesale £{wh_canc_vals.median():.2f} vs Retail £{rt_canc_vals.median():.2f} | U={u_stat:,.0f}, p={p_u:.4e}")

# 2. Export PostgreSQL Views to CSV for Excel MIS & Tableau Public
for view_name in ["vw_monthly_commercial_mis", "vw_product_pareto", "vw_country_performance", "vw_data_quality_audit"]:
    pd.read_sql(f"SELECT * FROM {view_name}", engine).to_csv(f"data/processed/{view_name}.csv", index=False)

# Melt Cohort Matrix into Long Format for Tableau Heatmap
cohort_wide = pd.read_csv("data/processed/cohort_retention_matrix.csv")
cohort_long = cohort_wide.melt(id_vars=["cohort_month"], var_name="cohort_month_index", value_name="retention_pct").dropna()
cohort_long["cohort_month_index"] = cohort_long["cohort_month_index"].astype(int)
cohort_long.to_csv("data/processed/tableau_cohort_long.csv", index=False)

print("SUCCESS! Clean BI CSVs exported to data/processed/ for Day 4 Excel & Tableau.")

