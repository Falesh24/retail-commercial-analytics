# python/04_fix_cohort_and_exports.py
import pandas as pd
import numpy as np

# Load cohort matrix
cohort_wide = pd.read_csv("data/processed/cohort_retention_matrix.csv", index_col=0)
cohort_wide.columns = cohort_wide.columns.astype(int)

max_period = pd.Period("2011-12", freq="M")

# Mask future unobserved months as NaN (instead of 0.0)
for cohort_str in cohort_wide.index:
    c_period = pd.Period(cohort_str, freq="M")
    for idx in cohort_wide.columns:
        if (c_period + idx) > max_period:
            cohort_wide.loc[cohort_str, idx] = np.nan

cohort_wide.to_csv("data/processed/cohort_retention_matrix.csv")

# Recompute true average retention across MATURE cohorts only
print("True Mature Cohort Average Retention (Month 1, 3, 6, 12):")
print(cohort_wide[[1, 3, 6, 12]].mean(skipna=True).round(2))

# Export clean long format with NaNs dropped so Tableau leaves future cells blank
cohort_long = (
    cohort_wide.reset_index()
    .melt(id_vars=["cohort_month"], var_name="cohort_month_index", value_name="retention_pct")
    .dropna(subset=["retention_pct"])
)
cohort_long["cohort_month_index"] = cohort_long["cohort_month_index"].astype(int)
cohort_long.to_csv("data/processed/tableau_cohort_long.csv", index=False)
print("SUCCESS! Updated tableau_cohort_long.csv with immature future months masked.")
