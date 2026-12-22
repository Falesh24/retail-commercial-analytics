# python/01_ingest_and_profile.py
import pandas as pd
import numpy as np
from sqlalchemy import create_engine

# 1. Database Connection (Update password)
DB_URL = "postgresql+psycopg2://falesh@localhost:5432/retail_analytics"
engine = create_engine(DB_URL)

RAW_PATH = "data/raw/online_retail_II.xlsx"

print("Loading both sheets from UCI Online Retail II (takes ~30-45 sec)...")
df_09_10 = pd.read_excel(RAW_PATH, sheet_name="Year 2009-2010")
df_10_11 = pd.read_excel(RAW_PATH, sheet_name="Year 2010-2011")
raw = pd.concat([df_09_10, df_10_11], ignore_index=True)

print(f"Total raw rows loaded: {len(raw):,}")

# 2. Data Profiling & Deduplication
raw.columns = [c.strip() for c in raw.columns]
exact_dupes = raw.duplicated().sum()
df = raw.drop_duplicates().copy()

df["Invoice"] = df["Invoice"].astype(str).str.strip()
df["StockCode"] = df["StockCode"].astype(str).str.strip().str.upper()
df["Description"] = df["Description"].fillna("UNKNOWN").astype(str).str.strip()
df["Country"] = df["Country"].fillna("Unspecified").astype(str).str.strip()
df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])
df["Quantity"] = pd.to_numeric(df["Quantity"], errors="coerce").fillna(0).astype(int)
df["Price"] = pd.to_numeric(df["Price"], errors="coerce").fillna(0.0)
df["line_amount"] = (df["Quantity"] * df["Price"]).round(2)

# Flag non-product operational codes
NON_PRODUCT_CODES = {"POST", "DOT", "M", "MANUAL", "D", "ADJUST", "ADJUST2", "BANK CHARGES", "C2", "CRUK", "PADS", "AMAZONFEE"}
df["is_non_product_code"] = df["StockCode"].isin(NON_PRODUCT_CODES) | df["StockCode"].str.startswith("TEST")

# Classify transaction types
def classify_tx(row):
    if row["is_non_product_code"] or row["Price"] < 0:
        return "ADJUSTMENT"
    if row["Invoice"].startswith("C") or row["Quantity"] < 0:
        return "CANCELLATION"
    return "SALE"

df["tx_type"] = df.apply(classify_tx, axis=1)
df["is_wholesale"] = df["Quantity"].abs() >= 12

print("\n--- DATA PROFILING SUMMARY ---")
print(f"Exact duplicate rows removed: {exact_dupes:,}")
print(f"Clean rows remaining: {len(df):,}")
print(f"Missing Customer IDs (Guest Checkouts): {df['Customer ID'].isna().sum():,}")
print("\nTransaction Breakdown:")
print(df.groupby("tx_type")["line_amount"].agg(["count", "sum"]))

# 3. Build & Load Dimensions
# dim_country
countries = sorted(df["Country"].unique())
dim_country = pd.DataFrame({
    "country_name": countries,
    "region_group": ["UK" if c == "United Kingdom" else "International" for c in countries]
})
dim_country.to_sql("dim_country", engine, if_exists="append", index=False)
country_map = pd.read_sql("SELECT country_id, country_name FROM dim_country", engine).set_index("country_name")["country_id"].to_dict()

# dim_date
dates = pd.date_range(df["InvoiceDate"].min().date(), df["InvoiceDate"].max().date(), freq="D")
dim_date = pd.DataFrame({
    "date_key": dates.strftime("%Y%m%d").astype(int),
    "full_date": dates.date,
    "year": dates.year,
    "quarter": dates.quarter,
    "month": dates.month,
    "month_name": dates.strftime("%B"),
    "year_month": dates.strftime("%Y-%m"),
    "day_of_week": dates.strftime("%A"),
    "is_weekend": dates.dayofweek >= 5
})
dim_date.to_sql("dim_date", engine, if_exists="append", index=False)

# dim_product (Most frequent description per StockCode)
dim_product = (
    df.groupby("StockCode", as_index=False)
    .agg(
        description=("Description", lambda s: s.mode().iloc[0] if not s.mode().empty else "UNKNOWN"),
        is_non_product_code=("is_non_product_code", "max")
    )
    .rename(columns={"StockCode": "stock_code"})
)
dim_product.to_sql("dim_product", engine, if_exists="append", index=False)

# dim_customer
cust_df = df[df["Customer ID"].notna() & (df["tx_type"] == "SALE")].copy()
cust_df["customer_id"] = cust_df["Customer ID"].astype(int)
dim_customer = (
    cust_df.groupby("customer_id", as_index=False)
    .agg(
        primary_country=("Country", lambda s: s.mode().iloc[0]),
        first_purchase_date=("InvoiceDate", lambda s: s.min().date())
    )
)
dim_customer["primary_country_id"] = dim_customer["primary_country"].map(country_map)
dim_customer["cohort_month"] = pd.to_datetime(dim_customer["first_purchase_date"]).dt.strftime("%Y-%m")
dim_customer[["customer_id", "primary_country_id", "first_purchase_date", "cohort_month"]].to_sql(
    "dim_customer", engine, if_exists="append", index=False
)
valid_customers = set(dim_customer["customer_id"])

# 4. Build & Load Synthetic Targets & Costs (Clearly Documented Assumptions)
np.random.seed(42)
monthly_actuals = (
    df[df["tx_type"] == "SALE"]
    .assign(year_month=df["InvoiceDate"].dt.strftime("%Y-%m"))
    .groupby("year_month")["line_amount"].sum()
)
# Target set at +4% YoY/seasonal stretch over smoothed baseline
fact_targets = pd.DataFrame({
    "year_month": monthly_actuals.index,
    "target_net_revenue": (monthly_actuals.rolling(2, min_periods=1).mean() * 1.04).round(2),
    "operating_budget": (monthly_actuals * 0.22).round(2),
    "is_synthetic": True
})
fact_targets.to_sql("fact_monthly_targets", engine, if_exists="append", index=False)

fact_costs = pd.DataFrame({
    "stock_code": dim_product["stock_code"],
    "assumed_cogs_ratio": np.where(dim_product["is_non_product_code"], 0.0, np.random.uniform(0.45, 0.68, len(dim_product))).round(4),
    "is_synthetic": True
})
fact_costs.to_sql("fact_product_costs", engine, if_exists="append", index=False)

# 5. Prepare & Load fact_sales
fact_sales = pd.DataFrame({
    "invoice_no": df["Invoice"],
    "invoice_ts": df["InvoiceDate"],
    "stock_code": df["StockCode"],
    "customer_id": df["Customer ID"].apply(lambda x: int(x) if pd.notna(x) and int(x) in valid_customers else None),
    "date_key": df["InvoiceDate"].dt.strftime("%Y%m%d").astype(int),
    "country_id": df["Country"].map(country_map),
    "quantity": df["Quantity"],
    "unit_price": df["Price"],
    "line_amount": df["line_amount"],
    "tx_type": df["tx_type"],
    "is_wholesale": df["is_wholesale"]
})

print("\nLoading fact_sales into PostgreSQL in chunks...")
fact_sales.to_sql("fact_sales", engine, if_exists="append", index=False, chunksize=25000, method="multi")
print("SUCCESS! All 7 Star Schema tables populated.")
