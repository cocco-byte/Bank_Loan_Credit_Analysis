# Power BI Build Guide — Banking Loan & Credit Risk Dashboard

Power BI Desktop is Windows-only, so this environment can't build the `.pbix`
file directly. This guide gives you the cleaned data, the exact DAX measures,
and a page-by-page layout so you can build it in Power BI Desktop in one
sitting.

## 1. Data to import

Import **`data/credit_risk_cleaned.csv`** (32,409 rows, 19 columns) — already
deduplicated, outlier-filtered, and null-free. See `data/README.md` and
`scripts/clean_credit_risk.py` for exactly what was cleaned and why.

Key columns: `loan_grade` (A–G), `loan_purpose`, `home_ownership`, `age`,
`annual_income`, `emp_length_years`, `loan_amount`, `interest_rate`,
`is_default` (Yes/No), `prior_default_on_file` (Yes/No),
`credit_history_years`, `loan_percent_income` (loan-to-income, 0–1),
`age_band`, `income_band`, `credit_history_band`.

**Known limitation:** every row is an already-funded loan — there's no
application-level approve/reject field in this dataset, so a true
**approval rate** can't be computed from it. Leave it out, or add it later
if you bring in an application-level dataset (see `data/README.md` for
candidates). Don't fabricate an approval rate from this data.

**Recovery rate / expected loss:** the dataset has no actual recovery
amounts either. Rather than inventing numbers, model this with a
**What-if parameter** (step 3 below) so the dashboard shows expected loss
as a transparent, user-adjustable scenario — not a fabricated fact.

## 2. Data model

Single fact table is enough here (one table, no real relationships needed):
- Table: `credit_risk_cleaned` — set `loan_grade` as a text column, sorted
  A→G (Power BI will sort alphabetically by default, which happens to be
  correct here).
- Add the What-if parameter table from step 3 (Power BI creates this
  automatically as a small disconnected table).

## 3. Add a What-if parameter for Loss Given Default (LGD)

Modeling tab → New parameter → "LGD %", range 0.30 to 0.90, increment 0.05,
default 0.60 (a common unsecured-consumer-loan assumption; label it clearly
as an assumption on the dashboard). This creates `LGD %` and `LGD % Value`.

## 4. DAX measures to create

```DAX
Total Loans = COUNTROWS(credit_risk_cleaned)

Defaulted Loans = CALCULATE([Total Loans], credit_risk_cleaned[is_default] = "Yes")

Default Rate = DIVIDE([Defaulted Loans], [Total Loans])

Avg Loan Amount = AVERAGE(credit_risk_cleaned[loan_amount])

Total Exposure = SUM(credit_risk_cleaned[loan_amount])

Avg Interest Rate = DIVIDE(AVERAGE(credit_risk_cleaned[interest_rate]), 100)   -- interest_rate is stored as 11.02, shown as 11.02%

Avg Loan-to-Income = AVERAGE(credit_risk_cleaned[loan_percent_income])

Delinquency Rate (Prior Default) =
DIVIDE(
    CALCULATE([Total Loans], credit_risk_cleaned[prior_default_on_file] = "Yes"),
    [Total Loans]
)

Exposure at Default =
CALCULATE([Total Exposure], credit_risk_cleaned[is_default] = "Yes")

Expected Loss = [Exposure at Default] * [LGD % Value]

Recovery Rate = 1 - [LGD % Value]

Estimated Recovered Amount = [Exposure at Default] * [Recovery Rate]

Portfolio Share by Grade =
DIVIDE([Total Exposure], CALCULATE([Total Exposure], ALL(credit_risk_cleaned[loan_grade])))
```

## 5. Suggested pages / visuals

**Page 1 — Portfolio Overview**
- KPI cards: Total Loans, Total Exposure, Default Rate, Avg Interest Rate
- Donut: exposure share by `loan_grade` (portfolio concentration)
- Bar: loan count by `loan_purpose`
- Line/area: avg `loan_amount` by `income_band`

**Page 2 — Default & Risk Drivers**
- Bar: Default Rate by `loan_grade` (A→G) — the headline "does grade predict
  default" chart; expect ~10% at A rising to ~98% at G
- Bar: Default Rate by `loan_purpose` — answers "are certain purposes riskier"
- Clustered bar: Default Rate by `prior_default_on_file` (Yes/No) — answers
  "does previous credit history predict default"
- Scatter: `annual_income` vs `loan_percent_income`, colored by `is_default`
  — answers "how does income affect repayment"

**Page 3 — Expected Loss & Monitoring**
- LGD % slicer (the what-if parameter)
- KPI cards: Exposure at Default, Expected Loss, Estimated Recovered Amount
- Table: loans filtered to `is_default = Yes` AND `loan_grade` in {D,E,F,G}
  sorted by `loan_amount` descending — this is your "which approved loans
  need closer monitoring" watchlist
- Matrix: Default Rate by `loan_grade` × `credit_history_band` — answers
  "how can risk be reduced without rejecting too many reliable applicants"
  (look for low-default cells even at weaker grades)

## 6. Validated numbers to sanity-check your visuals against

```
Default rate by grade:  A 9.96% | B 16.32% | C 20.76% | D 59.05% | E 64.49% | F 70.54% | G 98.44%
Default rate by purpose: DEBTCONSOLIDATION 28.68% | HOMEIMPROVEMENT 26.15% | MEDICAL 26.76%
                          PERSONAL 19.89% | EDUCATION 17.26% | VENTURE 14.86%
Default rate by prior default on file: No 18.44% | Yes 37.86%
Overall default rate: 21.87%
```
