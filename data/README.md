# Data Sources — Banking Loan & Credit Risk Analysis

## Primary dataset for the Power BI dashboard

### `credit_risk_cleaned.csv` (32,409 rows, 19 columns)
- **Raw source:** `credit_risk_dataset.csv` — a public credit-risk dataset
  (32,581 loans, 12 columns) widely distributed on Kaggle
  (`laotse/credit-risk-dataset`) and mirrored on GitHub; pulled here from
  a GitHub mirror (raw CSV, no login needed).
- **Cleaned by** `scripts/clean_credit_risk.py`: removed 165 duplicate rows,
  5 rows with impossible ages (123–144 years), 2 rows with impossible
  employment length (>60 years); imputed 3,094 missing `interest_rate`
  values with the median rate for that loan grade; imputed 887 missing
  `emp_length` values with the overall median; added `is_default`,
  `prior_default_on_file`, `loan_to_income_pct`, `age_band`, `income_band`,
  and `credit_history_band` for easier slicing in Power BI.
- **Resolved (mature) outcomes**, not a snapshot of in-progress loans:
  `loan_status`/`is_default` is a final 0/1 default label for every loan,
  so default rate, risk-driver analysis, etc. are meaningful — unlike the
  supplementary LendingClub extract below, which is mostly still-open loans.
- Covers: `age`, `annual_income`, `home_ownership`, `emp_length_years`,
  `loan_purpose`, `loan_grade` (A–G), `loan_amount`, `interest_rate`,
  `is_default`, `loan_percent_income` (loan-to-income ratio),
  `prior_default_on_file`, `credit_history_years`.
- **Limitation:** every row is an already-funded loan — there is no
  application-level accept/reject field, so a true **approval rate**
  cannot be computed from this dataset (see mapping table below).
- See `POWER_BI_GUIDE.md` (project root) for the full DAX measures and
  dashboard layout built on this file.

## Supplementary datasets (downloaded, not the main dashboard source)

### `loans_full_schema.csv` — LendingClub extract, Q1 2018
- **Source:** OpenIntro (mirrors a real LendingClub extract) — https://www.openintro.org/data/index.php?data=loans_full_schema
- 10,000 real funded loans, 55 columns. Rich feature set (DTI, delinquency
  counts, payment history, state, homeownership) but loans are mostly still
  "Current" (only 7 of 10,000 charged off), so it's not useful for default
  rate — kept here as a reference for a richer feature set if you extend
  the dashboard later.

### `german_credit/` — UCI Statlog German Credit Data
- **Source:** UCI Machine Learning Repository — https://archive.ics.uci.edu/dataset/144/statlog+german+credit+data
- 1,000 applicants, 20 attributes, each with a mature good/bad credit label.
  Kept as a second, independent mature-outcome dataset in case you want to
  cross-check findings or build a second, smaller dashboard page.
- `german.data` = categorical/raw version; `german.data-numeric` = pre-encoded
  numeric version; `german.doc` = full data dictionary.

## Recommended but requires a free Kaggle account (not auto-downloadable here)

No Kaggle API credentials are configured in this environment. Pull these
manually (`kaggle datasets download -d <slug>` after `pip install kaggle` +
an API token from kaggle.com/settings, or click "Download" on the page) if
you want to extend the dashboard to cover approval rate.

| Dataset | Why it matters | Link |
|---|---|---|
| All Lending Club loan data (full history, incl. rejected applications) | The only source here for a true **approval rate** (accepted vs. rejected applications) and multi-year default vintages | kaggle.com/datasets/wordsforthewise/lending-club |
| Home Credit Default Risk (competition data) | ~307k applications with bureau/previous-credit history tables — richer PD drivers | kaggle.com/c/home-credit-default-risk/data |
| Loan Approval Classification Data (taweilo) | CIBIL-style credit score + explicit approval status | kaggle.com/datasets/taweilo/loan-approval-classification-data |

## Metric → data mapping (primary dataset: `credit_risk_cleaned.csv`)

| Required metric | Where it comes from |
|---|---|
| Default rate | `is_default` (mature label) — see `Default Rate` DAX measure |
| Approval rate | **Not available** — needs an application-level dataset (see Kaggle table above) |
| Debt-to-income / Loan-to-income ratio | `loan_percent_income` (this dataset only has loan-vs-income, not total household debt, so it serves as both DTI and LTI proxy) |
| Average loan amount | `loan_amount` |
| Delinquency rate | Proxied by `prior_default_on_file` (credit bureau default-on-file flag) — no in-loan payment history exists in this dataset |
| Credit grade | `loan_grade` (A–G) |
| Expected loss | Derived in Power BI: PD (`is_default` rate) × EAD (`loan_amount` for defaulted loans) × LGD (**assumption**, via a What-if parameter — see guide) |
| Recovery rate | Derived: `1 − LGD assumption` (no actual recovery amounts exist in the data) |
| Portfolio risk concentration | Exposure (`loan_amount`) distribution across `loan_grade`, `loan_purpose`, `home_ownership` |

## Quick verification (already run — see `scripts/clean_credit_risk.py` output)

```
Rows: 32,581 -> 32,409 after cleaning (165 dupes, 5 bad ages, 2 bad emp_lengths removed)
Overall default rate: 21.87%

Default rate by grade:    A 9.96% | B 16.32% | C 20.76% | D 59.05% | E 64.49% | F 70.54% | G 98.44%
Default rate by purpose:  DEBTCONSOLIDATION 28.68% | HOMEIMPROVEMENT 26.15% | MEDICAL 26.76%
                           PERSONAL 19.89% | EDUCATION 17.26% | VENTURE 14.86%
Default rate by prior default on file: No 18.44% | Yes 37.86%
```
