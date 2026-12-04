# Bank Loan Credit Risk Analytics & Power BI Dashboard

Credit-risk analysis of **32,581 consumer loans**: a Python cleaning pipeline, a reproducible analysis
script, and a 3-page Power BI dashboard (13 DAX measures) that answers the questions a lender's risk or
audit team asks. Which grades and purposes default most? Does credit history predict default? How much
could the book lose, and which loans need closer monitoring?

## Key findings

| | |
|---|---|
| Loans analysed (after cleaning) | 32,409 of 32,581 · $310.9 m exposure · average loan $9,592 |
| Overall default rate | **21.87%** |
| Default rate by grade | **9.96%** (A) → 16.3% (B) → 20.8% (C) → 59.1% (D) → 64.5% (E) → 70.5% (F) → **98.44%** (G) |
| Prior default on credit file | 37.86% vs 18.44% default: **2.05x** the risk |
| Loan-to-income above 30% | 69–74% default, against 12% at or below 10% |
| Income under $25k | 52.4% default, against 9–11% above $75k |
| Expected loss (PD × EAD × LGD, LGD 60%) | $76.9 m exposure at default → **$46.2 m** expected loss |
| Monitoring watchlist | 2,991 defaulted loans in grades D–G, $34.2 m |

Riskiest purposes are debt consolidation (28.7%), medical (26.8%) and home improvement (26.2%); venture
loans default least (14.9%). Credit-history length matters far less than grade, income or loan-to-income
(20.7–23.7% across bands), so a long history alone should not offset a weak grade.

![Default by grade](reports/default_by_grade.png)
![Default by loan-to-income](reports/default_by_lti.png)
![Default by purpose](reports/default_by_purpose.png)

Full tables: [reports/summary.md](reports/summary.md).

## Pipeline

```
data/credit_risk_dataset.csv (32,581 loans, 12 columns)
        │  scripts/clean_credit_risk.py
        │   ─ drop 165 duplicates, 5 impossible ages, 2 impossible employment lengths
        │   ─ impute 3,094 interest rates (median per grade), 887 employment lengths (median)
        │   ─ add is_default, prior_default_on_file, loan_to_income_pct, age/income/credit-history bands
        ▼
data/credit_risk_cleaned.csv (32,409 loans, 19 columns)
        │                                   │
        │  scripts/analyze_portfolio.py     │  Power BI Desktop
        ▼                                   ▼
reports/summary.md + charts          3-page dashboard, 13 DAX measures, LGD What-if parameter
```

## Power BI dashboard

Built from [POWER_BI_GUIDE.md](POWER_BI_GUIDE.md); the measures are also in [powerbi/measures.dax](powerbi/measures.dax).

1. **Portfolio Overview**: KPI cards (loans, exposure, default rate, average rate), exposure concentration by
   grade, loan count by purpose, average loan by income band.
2. **Default & Risk Drivers**: default rate by grade, purpose and prior default; income vs loan-to-income
   scatter coloured by outcome.
3. **Expected Loss & Monitoring**: LGD What-if slicer (30–90%) driving exposure at default, expected loss and
   recovery; watchlist of defaulted D–G loans; grade × credit-history matrix to find reliable borrowers in
   weaker grades.

Expected loss is a scenario, not an observed figure: the data has no recovery amounts, so LGD is a
user-adjustable assumption (default 60%, typical for unsecured consumer loans).

## Run it

```
pip install -r requirements.txt
python scripts/clean_credit_risk.py      # rebuilds data/credit_risk_cleaned.csv
python scripts/analyze_portfolio.py      # writes reports/summary.md and charts
```

Then open Power BI Desktop, import `data/credit_risk_cleaned.csv` and follow [POWER_BI_GUIDE.md](POWER_BI_GUIDE.md).

## Repository layout

```
data/credit_risk_dataset.csv     raw data (public Credit Risk Dataset, Kaggle: laotse/credit-risk-dataset)
data/credit_risk_cleaned.csv     cleaned, Power BI-ready table
data/loans_full_schema.csv       supplementary: LendingClub 2018 extract (OpenIntro), richer features
data/german_credit/              supplementary: UCI Statlog German Credit data
data/README.md                   sources, cleaning log, metric-to-column mapping
scripts/clean_credit_risk.py     cleaning and feature engineering
scripts/analyze_portfolio.py     headline metrics, summary tables, charts
powerbi/measures.dax             DAX measures
POWER_BI_GUIDE.md                data model, What-if parameter, page-by-page build
reports/                         generated summary and charts
```

## Limitations

- Every row is a funded loan, so an **approval rate** cannot be computed; that needs application-level data
  (candidates in [data/README.md](data/README.md)).
- "Delinquency" is proxied by the credit bureau's prior-default flag; there is no repayment history.
- No recovery amounts, so LGD and recovery rate are scenario inputs.

## Author

**Anandita Gupta**, Integrated M.Sc. Mathematics and Computing, BIT Mesra
· [LinkedIn](https://www.linkedin.com/in/anandita-gupta-46222b257/) · [GitHub](https://github.com/cocco-byte)
