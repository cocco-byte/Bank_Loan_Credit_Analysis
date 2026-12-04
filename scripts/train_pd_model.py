"""
Probability-of-default (PD) model for the loan book.

Trains a logistic regression (interpretable baseline, scorecard-style) and a
gradient-boosted tree model on data/credit_risk_cleaned.csv, evaluates both on
a held-out 20% test set, and writes:

  data/pd_scores.csv        out-of-fold PD for every loan (for Power BI)
  reports/model_card.md     metrics, drivers, risk bands, expected loss
  reports/pd_*.png          ROC, calibration and driver charts

Run after scripts/clean_credit_risk.py:  python scripts/train_pd_model.py
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold, cross_val_predict, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

SEED = 42
LGD = 0.60
DATA = Path("data/credit_risk_cleaned.csv")
OUT = Path("reports")
OUT.mkdir(exist_ok=True)

# Information available when the loan is approved. Excluded: the outcome itself
# (loan_status / is_default), duplicate encodings (cb_person_default_on_file,
# loan_to_income_pct) and the derived bands (their raw columns are used instead).
NUMERIC = ["age", "annual_income", "emp_length_years", "loan_amount", "interest_rate",
           "loan_percent_income", "credit_history_years"]
CATEGORICAL = ["home_ownership", "loan_purpose", "loan_grade", "prior_default_on_file"]
FEATURES = NUMERIC + CATEGORICAL

df = pd.read_csv(DATA)
X, y = df[FEATURES], (df["is_default"] == "Yes").astype(int)

logit = Pipeline([
    ("prep", ColumnTransformer([
        ("num", StandardScaler(), NUMERIC),
        ("cat", OneHotEncoder(drop="first", handle_unknown="ignore"), CATEGORICAL)])),
    ("model", LogisticRegression(max_iter=2000, C=1.0)),
])
gbm = Pipeline([
    ("prep", ColumnTransformer([
        ("num", "passthrough", NUMERIC),
        ("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1), CATEGORICAL)])),
    ("model", HistGradientBoostingClassifier(
        learning_rate=0.06, max_iter=400, max_leaf_nodes=31, min_samples_leaf=40,
        l2_regularization=1.0, categorical_features=list(range(len(NUMERIC), len(FEATURES))),
        random_state=SEED)),
])
models = {"Logistic regression": logit, "Gradient boosting": gbm}

X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEED)
cv = StratifiedKFold(5, shuffle=True, random_state=SEED)


def ks(y_true, p):
    fpr, tpr, _ = roc_curve(y_true, p)
    return float(np.max(tpr - fpr))


results, test_pd = {}, {}
for name, m in models.items():
    cv_auc = [roc_auc_score(y_tr.iloc[va], m.fit(X_tr.iloc[tr], y_tr.iloc[tr]).predict_proba(X_tr.iloc[va])[:, 1])
              for tr, va in cv.split(X_tr, y_tr)]
    m.fit(X_tr, y_tr)
    p = m.predict_proba(X_te)[:, 1]
    test_pd[name] = p
    auc = roc_auc_score(y_te, p)
    results[name] = {"CV AUC (train, 5-fold)": f"{np.mean(cv_auc):.3f} ± {np.std(cv_auc):.3f}",
                     "Test AUC": f"{auc:.3f}", "Test Gini": f"{2 * auc - 1:.3f}",
                     "Test KS": f"{ks(y_te, p):.3f}", "Test Brier score": f"{brier_score_loss(y_te, p):.4f}"}
    print(name, results[name])

best = max(results, key=lambda k: float(results[k]["Test AUC"]))
best_model = models[best]
p_best = test_pd[best]

# Grade-only benchmark: what the lender's own grade already tells you.
grade_rate = y_tr.groupby(X_tr["loan_grade"]).mean()
grade_auc = roc_auc_score(y_te, X_te["loan_grade"].map(grade_rate))

# Capture rate: share of test defaults in the riskiest 10% / 20% of loans.
order = np.argsort(-p_best)
cum = np.cumsum(y_te.values[order]) / y_te.sum()
capture10, capture20 = cum[int(0.1 * len(cum)) - 1], cum[int(0.2 * len(cum)) - 1]

# Drivers: permutation importance (AUC drop) on the test set for the best model.
imp = permutation_importance(best_model, X_te, y_te, scoring="roc_auc", n_repeats=5, random_state=SEED)
drivers = pd.Series(imp.importances_mean, index=FEATURES).sort_values(ascending=False)

# Logistic-regression odds ratios for the categorical levels (direction of effect).
names = logit.named_steps["prep"].get_feature_names_out()
coefs = pd.Series(logit.named_steps["model"].coef_[0], index=names)
odds = np.exp(coefs[[n for n in names if n.startswith("cat__")]]).sort_values(ascending=False)
odds.index = [n.replace("cat__", "") for n in odds.index]

# Out-of-fold PD for every loan, so no loan is scored by a model that saw it.
oof = cross_val_predict(models[best], X, y, cv=cv, method="predict_proba")[:, 1]
bands = pd.cut(oof, [0, .05, .10, .20, .40, 1.0], labels=["1 Very low (<5%)", "2 Low (5-10%)",
                                                        "3 Medium (10-20%)", "4 High (20-40%)",
                                                        "5 Very high (>40%)"], include_lowest=True)
scores = pd.DataFrame({"loan_id": df["loan_id"], "pd": oof.round(5), "pd_band": bands,
                       "expected_loss_lgd60": (oof * df["loan_amount"] * LGD).round(2),
                       "in_test_set": df.index.isin(X_te.index)})
scores.to_csv("data/pd_scores.csv", index=False)

band_tbl = (pd.DataFrame({"band": bands, "pd": oof, "default": y, "amount": df["loan_amount"]})
            .groupby("band", observed=True)
            .agg(loans=("pd", "size"), avg_pd=("pd", "mean"), actual_default_rate=("default", "mean"),
                 exposure=("amount", "sum")))
model_el = float((oof * df["loan_amount"]).sum() * LGD)

# ---- charts -------------------------------------------------------------
fig, ax = plt.subplots(figsize=(5.5, 5))
for name, p in test_pd.items():
    fpr, tpr, _ = roc_curve(y_te, p)
    ax.plot(fpr, tpr, label=f"{name} (AUC {roc_auc_score(y_te, p):.3f})")
fpr, tpr, _ = roc_curve(y_te, X_te["loan_grade"].map(grade_rate))
ax.plot(fpr, tpr, ls="--", color="grey", label=f"Loan grade only (AUC {grade_auc:.3f})")
ax.plot([0, 1], [0, 1], color="#ccc", lw=1)
ax.set(xlabel="False positive rate", ylabel="True positive rate", title="ROC curve, held-out test set")
ax.legend(loc="lower right", fontsize=8)
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(OUT / "pd_roc.png", dpi=130); plt.close(fig)

fig, ax = plt.subplots(figsize=(5.5, 5))
frac, mean_pred = calibration_curve(y_te, p_best, n_bins=10, strategy="quantile")
ax.plot(mean_pred, frac, "o-", color="#2E5EAA", label=best)
ax.plot([0, 1], [0, 1], color="#ccc", lw=1, label="Perfect calibration")
ax.set(xlabel="Predicted PD", ylabel="Observed default rate", title="Calibration, held-out test set")
ax.legend(fontsize=8); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(OUT / "pd_calibration.png", dpi=130); plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 4))
(drivers.sort_values() * 100).plot.barh(ax=ax, color="#C8553D")
ax.set(xlabel="Drop in test AUC when shuffled (x100)", title=f"What drives default risk ({best})")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(OUT / "pd_drivers.png", dpi=130); plt.close(fig)

# ---- model card ---------------------------------------------------------
md = ["# Probability-of-default model card (generated by scripts/train_pd_model.py)", "",
      f"Target: `is_default` (1 = defaulted). {len(df):,} loans, default rate {y.mean():.2%}. "
      f"Stratified 80/20 split (train {len(X_tr):,}, test {len(X_te):,}), seed {SEED}.", "",
      "Features: " + ", ".join(f"`{f}`" for f in FEATURES) + ".", "",
      "## Performance", "", "| Metric | " + " | ".join(results) + " |",
      "|---|" + "---|" * len(results)]
for metric in next(iter(results.values())):
    md.append(f"| {metric} | " + " | ".join(results[m][metric] for m in results) + " |")
md += ["", f"Benchmark, loan grade alone: test AUC {grade_auc:.3f}.",
       f"Selected model: **{best}**. On the test set, the riskiest 10% of loans by predicted PD contain "
       f"{capture10:.1%} of all defaults, the riskiest 20% contain {capture20:.1%}.", "",
       "## Drivers (permutation importance, drop in test AUC)", "",
       (drivers * 100).round(2).rename("AUC drop x100").to_markdown(), "",
       "## Logistic regression odds ratios (categorical levels vs reference level)", "",
       odds.round(2).rename("odds ratio").to_markdown(), "",
       "## Risk bands (out-of-fold PD for all loans)", "",
       band_tbl.assign(avg_pd=lambda t: (t.avg_pd * 100).round(1).astype(str) + "%",
                       actual_default_rate=lambda t: (t.actual_default_rate * 100).round(1).astype(str) + "%",
                       exposure=lambda t: t.exposure.map("${:,.0f}".format)).to_markdown(), "",
       "## Expected loss", "",
       f"Model-based expected loss = sum over loans of PD x loan amount x LGD ({LGD:.0%}) = **${model_el:,.0f}**.",
       "", "## Limits", "",
       "- One static portfolio; no time dimension, so no out-of-time validation.",
       "- `loan_grade` and `interest_rate` are set by the lender's own risk assessment, so the model refines "
       "that assessment rather than replacing it.",
       "- PDs are out-of-fold estimates for portfolio analysis, not a production credit decision."]
(OUT / "pd_metrics.json").write_text(json.dumps({
    "model": best, "test_auc": float(results[best]["Test AUC"]), "test_gini": float(results[best]["Test Gini"]),
    "test_ks": float(results[best]["Test KS"]), "grade_only_auc": round(grade_auc, 3),
    "logit_test_auc": float(results["Logistic regression"]["Test AUC"]),
    "top10_capture": round(float(capture10), 3), "top20_capture": round(float(capture20), 3),
    "model_expected_loss": round(model_el)}, indent=2))
(OUT / "model_card.md").write_text("\n".join(md) + "\n", encoding="utf-8")

print(f"\nBest: {best}; grade-only AUC {grade_auc:.3f}; top-10% capture {capture10:.1%}, top-20% {capture20:.1%}")
print(drivers.round(4).to_string())
print(band_tbl.to_string())
print(f"Model expected loss (LGD {LGD:.0%}): ${model_el:,.0f}")
