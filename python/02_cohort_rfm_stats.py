# python/02_cohort_rfm_stats.py
import pandas as pd
import numpy as np
from sqlalchemy import create_engine
from scipy import stats
import statsmodels.api as sm
from statsmodels.stats.proportion import proportions_ztest, proportion_confint
import os

os.makedirs("data/processed", exist_ok=True)
engine = create_engine("postgresql+psycopg2://falesh@localhost:5432/retail_analytics")

print("1. Pulling clean Star Schema tables from PostgreSQL...")
query = """
SELECT
    f.line_id, f.invoice_no, f.invoice_ts, f.stock_code, f.customer_id,
    f.quantity, f.unit_price, f.line_amount, f.tx_type, f.is_wholesale,
    d.year_month, d.full_date,
    c.country_name, c.region_group,
    cust.cohort_month
FROM fact_sales f
JOIN dim_date d ON f.date_key = d.date_key
JOIN dim_country c ON f.country_id = c.country_id
LEFT JOIN dim_customer cust ON f.customer_id = cust.customer_id
"""
df = pd.read_sql(query, engine)
sales = df[(df["tx_type"] == "SALE") & (df["customer_id"].notna()) & (df["line_amount"] > 0)].copy()

# ==============================================================================
# MODULE 1: COHORT RETENTION MATRIX (Month 0 -> Month 12)
# ==============================================================================
print("\n2. Computing Cohort Retention Matrix...")
sales["order_period"] = pd.to_datetime(sales["year_month"])
sales["cohort_period"] = pd.to_datetime(sales["cohort_month"])
sales["cohort_index"] = (
    (sales["order_period"].dt.year - sales["cohort_period"].dt.year) * 12
    + (sales["order_period"].dt.month - sales["cohort_period"].dt.month)
)

cohort_counts = (
    sales[sales["cohort_index"] <= 12]
    .groupby(["cohort_month", "cohort_index"])["customer_id"]
    .nunique()
    .unstack(fill_value=0)
)
cohort_sizes = cohort_counts[0]
retention_matrix = cohort_counts.divide(cohort_sizes, axis=0).round(4) * 100
retention_matrix.to_csv("data/processed/cohort_retention_matrix.csv")
print("Average Retention Across Cohorts (Month 1, 3, 6, 12):")
print(retention_matrix[[1, 3, 6, 12]].mean().round(2))

# ==============================================================================
# MODULE 2: RFM CUSTOMER SEGMENTATION
# ==============================================================================
print("\n3. Running RFM Customer Segmentation...")
snapshot_date = sales["invoice_ts"].max() + pd.Timedelta(days=1)

# Net monetary value including cancellations per registered customer
cust_cancellations = (
    df[(df["tx_type"] == "CANCELLATION") & (df["customer_id"].notna())]
    .groupby("customer_id")["line_amount"].sum()
)

rfm = sales.groupby("customer_id", as_index=False).agg(
    last_purchase=("invoice_ts", "max"),
    frequency=("invoice_no", "nunique"),
    gross_monetary=("line_amount", "sum")
)
rfm["recency_days"] = (snapshot_date - rfm["last_purchase"]).dt.days
rfm["cancellation_amt"] = rfm["customer_id"].map(cust_cancellations).fillna(0.0)
rfm["net_monetary"] = (rfm["gross_monetary"] + rfm["cancellation_amt"]).clip(lower=0)

rfm["R_score"] = pd.qcut(rfm["recency_days"], 5, labels=[5, 4, 3, 2, 1]).astype(int)
rfm["F_score"] = pd.qcut(rfm["frequency"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
rfm["M_score"] = pd.qcut(rfm["net_monetary"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)

def segment_rfm(row):
    if row["R_score"] >= 4 and row["F_score"] >= 4 and row["M_score"] >= 4:
        return "Champions"
    elif row["F_score"] >= 3 and row["R_score"] >= 3:
        return "Loyal Customers"
    elif row["R_score"] >= 4 and row["F_score"] <= 2:
        return "Recent / Potential Loyalists"
    elif row["R_score"] <= 2 and row["F_score"] >= 3:
        return "At-Risk High Value"
    else:
        return "Hibernating / One-Time"

rfm["segment"] = rfm.apply(segment_rfm, axis=1)
rfm_summary = rfm.groupby("segment", as_index=False).agg(
    customer_count=("customer_id", "count"),
    avg_recency_days=("recency_days", "mean"),
    avg_frequency=("frequency", "mean"),
    total_net_revenue=("net_monetary", "sum")
).sort_values("total_net_revenue", ascending=False)
rfm_summary["revenue_share_pct"] = (rfm_summary["total_net_revenue"] / rfm_summary["total_net_revenue"].sum() * 100).round(2)
rfm.to_csv("data/processed/rfm_customers.csv", index=False)
rfm_summary.to_csv("data/processed/rfm_summary.csv", index=False)
print(rfm_summary.to_string(index=False))

# ==============================================================================
# MODULE 3: ANOMALY DETECTION (IQR & Modified Z-Score on Invoice Totals)
# ==============================================================================
print("\n4. Running IQR & Modified Z-Score Anomaly Detection...")
inv_totals = (
    df[df["tx_type"] == "SALE"]
    .groupby(["invoice_no", "customer_id", "is_wholesale"], dropna=False, as_index=False)
    .agg(invoice_value=("line_amount", "sum"), total_units=("quantity", "sum"))
)

# IQR Method
Q1 = inv_totals["invoice_value"].quantile(0.25)
Q3 = inv_totals["invoice_value"].quantile(0.75)
IQR = Q3 - Q1
iqr_upper = Q3 + 1.5 * IQR

# Modified Z-Score (MAD-based)
median_val = inv_totals["invoice_value"].median()
mad = np.median(np.abs(inv_totals["invoice_value"] - median_val))
inv_totals["mod_z_score"] = 0.6745 * (inv_totals["invoice_value"] - median_val) / mad
inv_totals["is_iqr_outlier"] = inv_totals["invoice_value"] > iqr_upper
inv_totals["is_mod_z_outlier"] = inv_totals["mod_z_score"].abs() > 3.5

print(f"Total Completed Invoices Audited: {len(inv_totals):,}")
print(f"IQR Upper Threshold: £{iqr_upper:,.2f} | Flagged Invoices: {inv_totals['is_iqr_outlier'].sum():,} ({inv_totals['is_iqr_outlier'].mean()*100:.2f}%)")
print(f"Modified Z-Score (>3.5) Flagged Invoices: {inv_totals['is_mod_z_outlier'].sum():,} ({inv_totals['is_mod_z_outlier'].mean()*100:.2f}%)")
print(f"Share of Mod-Z Outliers that are Wholesale B2B (Qty>=12): {inv_totals[inv_totals['is_mod_z_outlier']]['is_wholesale'].mean()*100:.2f}%")
inv_totals[inv_totals["is_mod_z_outlier"]].sort_values("invoice_value", ascending=False).head(25).to_csv("data/processed/top_invoice_anomalies.csv", index=False)

# ==============================================================================
# MODULE 4: FORMAL STATISTICAL HYPOTHESIS TESTS (SciPy & Statsmodels)
# ==============================================================================
print("\n5. Running Formal Statistical Inference Tests...")

# TEST 1: Wholesale vs. Retail Cancellation Rate (Two-Proportion Z-Test) & Return Value (Mann-Whitney U)
inv_status = df[df["tx_type"].isin(["SALE", "CANCELLATION"])].groupby(["invoice_no", "tx_type"], as_index=False).agg(
    abs_value=("line_amount", lambda s: s.abs().sum()),
    is_wholesale=("is_wholesale", "max")
)
wh_total = (inv_status["is_wholesale"] == True).sum()
rt_total = (inv_status["is_wholesale"] == False).sum()
wh_canc = ((inv_status["is_wholesale"] == True) & (inv_status["tx_type"] == "CANCELLATION")).sum()
rt_canc = ((inv_status["is_wholesale"] == False) & (inv_status["tx_type"] == "CANCELLATION")).sum()

z_stat, p_z = proportions_ztest([wh_canc, rt_canc], [wh_total, rt_total])
wh_canc_vals = inv_status[(inv_status["is_wholesale"] == True) & (inv_status["tx_type"] == "CANCELLATION")]["abs_value"]
rt_canc_vals = inv_status[(inv_status["is_wholesale"] == False) & (inv_status["tx_type"] == "CANCELLATION")]["abs_value"]
u_stat, p_u = stats.mannwhitneyu(wh_canc_vals, rt_canc_vals, alternative="two-sided")

print(f"\n[Test 1A - Two-Proportion Z-Test] Wholesale Cancellation Rate: {wh_canc/wh_total*100:.2f}% vs Retail: {rt_canc/rt_total*100:.2f}% | Z={z_stat:.3f}, p={p_z:.4e}")
print(f"[Test 1B - Mann-Whitney U Test] Median Cancellation Value: Wholesale £{wh_canc_vals.median():.2f} vs Retail £{rt_canc_vals.median():.2f} | U={u_stat:,.0f}, p={p_u:.4e}")

# TEST 2: UK vs. International Repeat Purchase Rate (Chi-Square + 95% Confidence Intervals)
cust_region = sales.groupby(["customer_id", "region_group"], as_index=False).agg(orders=("invoice_no", "nunique"))
cust_region["is_repeat"] = cust_region["orders"] > 1
ct = pd.crosstab(cust_region["region_group"], cust_region["is_repeat"])
chi2, p_chi2, _, _ = stats.chi2_contingency(ct)

uk_sub = cust_region[cust_region["region_group"] == "UK"]["is_repeat"]
intl_sub = cust_region[cust_region["region_group"] == "International"]["is_repeat"]
uk_ci = proportion_confint(uk_sub.sum(), len(uk_sub), alpha=0.05, method="wilson")
intl_ci = proportion_confint(intl_sub.sum(), len(intl_sub), alpha=0.05, method="wilson")

print(f"\n[Test 2 - Chi-Square & 95% CI] UK Repeat Rate: {uk_sub.mean()*100:.2f}% (95% CI: {uk_ci[0]*100:.2f}%-{uk_ci[1]*100:.2f}%) vs International: {intl_sub.mean()*100:.2f}% (95% CI: {intl_ci[0]*100:.2f}%-{intl_ci[1]*100:.2f}%) | Chi2={chi2:.3f}, p={p_chi2:.4e}")

# TEST 3: Price vs. Order Quantity & Return Rate Correlation (Spearman Rank Correlation)
sku_stats = df[df["tx_type"].isin(["SALE", "CANCELLATION"])].groupby("stock_code", as_index=False).agg(
    median_price=("unit_price", "median"),
    total_qty=("quantity", lambda s: s[s > 0].sum()),
    canc_rate=("tx_type", lambda s: (s == "CANCELLATION").mean())
)
sku_stats = sku_stats[(sku_stats["median_price"] > 0) & (sku_stats["total_qty"] > 0)]
rho_qty, p_rho_qty = stats.spearmanr(sku_stats["median_price"], sku_stats["total_qty"])
rho_canc, p_rho_canc = stats.spearmanr(sku_stats["median_price"], sku_stats["canc_rate"])

print(f"\n[Test 3 - Spearman Rank Correlation] Unit Price vs Demand Volume: rho={rho_qty:.3f} (p={p_rho_qty:.4e}) | Unit Price vs Cancellation Rate: rho={rho_canc:.3f} (p={p_rho_canc:.4e})")
print("\nSUCCESS! All Cohort, RFM, Outlier, and Statistical outputs saved to data/processed/.")
