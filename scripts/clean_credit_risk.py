"""
Cleans data/credit_risk_dataset.csv and produces data/credit_risk_cleaned.csv,
a Power-BI-ready flat table for the loan/credit risk dashboard.

Source: public "Credit Risk Dataset" (32,581 loans), commonly distributed on
Kaggle (laotse/credit-risk-dataset) and mirrored on GitHub. One row per loan,
already funded (no application-level approve/reject data).
"""
import pandas as pd

SRC = "data/credit_risk_dataset.csv"
OUT = "data/credit_risk_cleaned.csv"

df = pd.read_csv(SRC)
n_start = len(df)

# --- Data quality fixes -------------------------------------------------
before = len(df)
df = df.drop_duplicates()
n_dupes = before - len(df)

before = len(df)
df = df[df.person_age <= 100]          # a few 123/144-year-old rows: data entry errors
n_bad_age = before - len(df)

# loan_int_rate has ~3,100 nulls -> impute with the median rate for that loan_grade
# (interest rate is driven primarily by grade in this dataset)
df["loan_int_rate"] = df.groupby("loan_grade")["loan_int_rate"].transform(
    lambda s: s.fillna(s.median())
)

# person_emp_length has ~890 nulls -> impute with overall median (before outlier filtering,
# since NaN <= 60 is False and would otherwise get dropped as if it were an outlier)
df["person_emp_length"] = df["person_emp_length"].fillna(df["person_emp_length"].median())

before = len(df)
df = df[df.person_emp_length <= 60]    # a couple of 123-year employment-length rows
n_bad_emp = before - len(df)

# --- Derived columns for the dashboard -----------------------------------
df["is_default"] = df["loan_status"].map({0: "No", 1: "Yes"})
df["prior_default_on_file"] = df["cb_person_default_on_file"].map({"Y": "Yes", "N": "No"})

df["loan_to_income_pct"] = (df["loan_amnt"] / df["person_income"] * 100).round(2)
# loan_percent_income (source column) is the same ratio pre-computed as a fraction;
# keep both: loan_percent_income (0-1) for DAX, loan_to_income_pct (0-100) for readability

age_bins = [17, 24, 29, 34, 44, 54, 150]
age_labels = ["18-24", "25-29", "30-34", "35-44", "45-54", "55+"]
df["age_band"] = pd.cut(df["person_age"], bins=age_bins, labels=age_labels)

income_bins = [0, 25000, 50000, 75000, 100000, 150000, float("inf")]
income_labels = ["<25k", "25-50k", "50-75k", "75-100k", "100-150k", "150k+"]
df["income_band"] = pd.cut(df["person_income"], bins=income_bins, labels=income_labels)

hist_bins = [-1, 2, 5, 10, 100]
hist_labels = ["0-2 yrs", "3-5 yrs", "6-10 yrs", "10+ yrs"]
df["credit_history_band"] = pd.cut(
    df["cb_person_cred_hist_length"], bins=hist_bins, labels=hist_labels
)

df = df.rename(columns={
    "person_age": "age",
    "person_income": "annual_income",
    "person_home_ownership": "home_ownership",
    "person_emp_length": "emp_length_years",
    "loan_intent": "loan_purpose",
    "loan_amnt": "loan_amount",
    "loan_int_rate": "interest_rate",
    "cb_person_cred_hist_length": "credit_history_years",
})

df.insert(0, "loan_id", range(1, len(df) + 1))

df.to_csv(OUT, index=False)

print(f"Rows in:  {n_start}")
print(f"Dropped duplicates:        {n_dupes}")
print(f"Dropped impossible age:    {n_bad_age}")
print(f"Dropped impossible emp_length: {n_bad_emp}")
print(f"Rows out: {len(df)}")
print(f"Written to {OUT}")
