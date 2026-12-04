"""
Writes the Power BI semantic model (TMDL) for the Bank Loan dashboard into
powerbi/Bank_Loan_Dashboard.SemanticModel/.

    python powerbi/build_model.py

The CSV path is the Power Query parameter `DataFile`; it defaults to this
repo's data/credit_risk_cleaned.csv on the machine that ran the script.
"""
import json
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SM = ROOT / "powerbi" / "Bank_Loan_Dashboard.SemanticModel"
CSV = (ROOT / "data" / "credit_risk_cleaned.csv").resolve()
T = "\t"

# column name -> (TMDL dataType, M type, formatString, summarizeBy)
COLUMNS = {
    "loan_id": ("int64", "Int64.Type", "0", "none"),
    "age": ("int64", "Int64.Type", "0", "none"),
    "annual_income": ("int64", "Int64.Type", "\\$#,0", "sum"),
    "home_ownership": ("string", "type text", None, "none"),
    "emp_length_years": ("double", "type number", "0.0", "none"),
    "loan_purpose": ("string", "type text", None, "none"),
    "loan_grade": ("string", "type text", None, "none"),
    "loan_amount": ("int64", "Int64.Type", "\\$#,0", "sum"),
    "interest_rate": ("double", "type number", "0.00", "none"),
    "loan_status": ("int64", "Int64.Type", "0", "none"),
    "loan_percent_income": ("double", "type number", "0.00", "none"),
    "cb_person_default_on_file": ("string", "type text", None, "none"),
    "credit_history_years": ("int64", "Int64.Type", "0", "none"),
    "is_default": ("string", "type text", None, "none"),
    "prior_default_on_file": ("string", "type text", None, "none"),
    "loan_to_income_pct": ("double", "type number", "0.00", "none"),
    "age_band": ("string", "type text", None, "none"),
    "income_band": ("string", "type text", None, "none"),
    "credit_history_band": ("string", "type text", None, "none"),
}
INCOME_ORDER = ["<25k", "25-50k", "50-75k", "75-100k", "100-150k", "150k+"]
HIST_ORDER = ["0-2 yrs", "3-5 yrs", "6-10 yrs", "10+ yrs"]
SORT_BY = {"income_band": "income_band_order", "credit_history_band": "credit_history_band_order"}

# (name, DAX, formatString, displayFolder)
MEASURES = [
    ("Total Loans", "COUNTROWS(credit_risk_cleaned)", "#,0", "Portfolio"),
    ("Defaulted Loans", 'CALCULATE([Total Loans], credit_risk_cleaned[is_default] = "Yes")', "#,0", "Risk"),
    ("Default Rate", "DIVIDE([Defaulted Loans], [Total Loans])", "0.00%", "Risk"),
    ("Avg Loan Amount", "AVERAGE(credit_risk_cleaned[loan_amount])", "\\$#,0", "Portfolio"),
    ("Total Exposure", "SUM(credit_risk_cleaned[loan_amount])", "\\$#,0", "Portfolio"),
    ("Avg Interest Rate", "DIVIDE(AVERAGE(credit_risk_cleaned[interest_rate]), 100)", "0.00%", "Portfolio"),
    ("Avg Loan-to-Income", "AVERAGE(credit_risk_cleaned[loan_percent_income])", "0.0%", "Portfolio"),
    ("Delinquency Rate (Prior Default)",
     'DIVIDE(CALCULATE([Total Loans], credit_risk_cleaned[prior_default_on_file] = "Yes"), [Total Loans])',
     "0.00%", "Risk"),
    ("Exposure at Default", 'CALCULATE([Total Exposure], credit_risk_cleaned[is_default] = "Yes")', "\\$#,0", "Expected Loss"),
    ("Expected Loss", "[Exposure at Default] * [LGD % Value]", "\\$#,0", "Expected Loss"),
    ("Recovery Rate", "1 - [LGD % Value]", "0%", "Expected Loss"),
    ("Estimated Recovered Amount", "[Exposure at Default] * [Recovery Rate]", "\\$#,0", "Expected Loss"),
    ("Avg Predicted PD", "AVERAGE(credit_risk_cleaned[pd])", "0.00%", "PD Model"),
    ("Model Expected Loss",
     "SUMX(credit_risk_cleaned, credit_risk_cleaned[pd] * credit_risk_cleaned[loan_amount]) * [LGD % Value]",
     "\$#,0", "PD Model"),
    ("High-Risk Loans (PD > 40%)", "CALCULATE([Total Loans], credit_risk_cleaned[pd] > 0.4)", "#,0", "PD Model"),
    ("Portfolio Share by Grade",
     "DIVIDE([Total Exposure], CALCULATE([Total Exposure], ALL(credit_risk_cleaned[loan_grade])))",
     "0.0%", "Portfolio"),
]


def q(name):
    return f"'{name}'" if any(c in name for c in " -%()") else name


def table_tmdl():
    out = ["table credit_risk_cleaned", f"{T}lineageTag: {uuid.uuid4()}", ""]
    for name, dax, fmt, folder in MEASURES:
        out += [f"{T}measure {q(name)} = {dax}", f"{T}{T}formatString: {fmt}",
                f"{T}{T}displayFolder: {folder}", f"{T}{T}lineageTag: {uuid.uuid4()}", ""]
    cols = dict(COLUMNS)
    cols["income_band_order"] = ("int64", "Int64.Type", "0", "none")
    cols["credit_history_band_order"] = ("int64", "Int64.Type", "0", "none")
    cols["pd"] = ("double", "type number", "0.0%", "none")
    cols["pd_band"] = ("string", "type text", None, "none")
    cols["in_test_set"] = ("boolean", "type logical", None, "none")
    for name, (dt, _, fmt, summ) in cols.items():
        out += [f"{T}column {name}", f"{T}{T}dataType: {dt}"]
        if fmt:
            out.append(f"{T}{T}formatString: {fmt}")
        out += [f"{T}{T}lineageTag: {uuid.uuid4()}", f"{T}{T}summarizeBy: {summ}", f"{T}{T}sourceColumn: {name}"]
        if name in SORT_BY:
            out.append(f"{T}{T}sortByColumn: {SORT_BY[name]}")
        if name.endswith("_order"):
            out.append(f"{T}{T}isHidden")
        out += ["", f"{T}{T}annotation SummarizationSetBy = Automatic", ""]
    types = ", ".join(f'{{"{n}", {m}}}' for n, (_, m, _, _) in COLUMNS.items())
    inc = ", ".join(f'"{x}"' for x in INCOME_ORDER)
    hist = ", ".join(f'"{x}"' for x in HIST_ORDER)
    m = [
        "let",
        '    Source = Csv.Document(File.Contents(DataFile), [Delimiter=",", Columns=19, Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
        f"    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}),",
        f"    IncomeOrder = Table.AddColumn(Typed, \"income_band_order\", each List.PositionOf({{{inc}}}, [income_band]) + 1, Int64.Type),",
        f"    HistOrder = Table.AddColumn(IncomeOrder, \"credit_history_band_order\", each List.PositionOf({{{hist}}}, [credit_history_band]) + 1, Int64.Type),",
        "    // out-of-fold PD from scripts/train_pd_model.py, stored next to the loan file",
        '    PdSource = Csv.Document(File.Contents(Text.Replace(DataFile, "credit_risk_cleaned.csv", "pd_scores.csv")), [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]),',
        '    Pd = Table.TransformColumnTypes(Table.PromoteHeaders(PdSource, [PromoteAllScalars=true]), {{"loan_id", Int64.Type}, {"pd", type number}, {"pd_band", type text}, {"in_test_set", type logical}}, "en-US"),',
        '    Joined = Table.NestedJoin(HistOrder, {"loan_id"}, Pd, {"loan_id"}, "pdt", JoinKind.LeftOuter),',
        '    Expanded = Table.ExpandTableColumn(Joined, "pdt", {"pd", "pd_band", "in_test_set"})',
        "in",
        "    Expanded",
    ]
    out += [f"{T}partition credit_risk_cleaned = m", f"{T}{T}mode: import", f"{T}{T}source ="]
    out += [f"{T}{T}{T}{T}{line}" for line in m]
    out += ["", f"{T}annotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def lgd_tmdl():
    tag = uuid.uuid4()
    return "\n".join([
        "table 'LGD %'",
        f"{T}lineageTag: {uuid.uuid4()}",
        "",
        f"{T}measure 'LGD % Value' = SELECTEDVALUE('LGD %'[LGD %], 0.6)",
        f"{T}{T}formatString: 0%",
        f"{T}{T}lineageTag: {uuid.uuid4()}",
        "",
        f"{T}column 'LGD %'",
        f"{T}{T}formatString: 0%",
        f"{T}{T}lineageTag: {tag}",
        f"{T}{T}summarizeBy: none",
        f"{T}{T}sourceColumn: [Value]",
        "",
        f"{T}{T}extendedProperty ParameterMetadata =",
        f"{T}{T}{T}{T}{{",
        f'{T}{T}{T}{T}  "version": 0',
        f"{T}{T}{T}{T}}}",
        "",
        f"{T}{T}annotation SummarizationSetBy = User",
        "",
        f"{T}partition 'LGD %' = calculated",
        f"{T}{T}mode: import",
        f'{T}{T}source = SELECTCOLUMNS(GENERATESERIES(30, 90, 5), "Value", [Value] / 100)',
        "",
        f"{T}annotation PBI_Id = {uuid.uuid4().hex}",
        "",
    ])


def main():
    d = SM / "definition"
    (d / "tables").mkdir(parents=True, exist_ok=True)
    (SM / "definition.pbism").write_text(json.dumps({"version": "4.2", "settings": {}}, indent=2))
    (SM / ".platform").write_text(json.dumps({
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": "Bank_Loan_Dashboard"},
        "config": {"version": "2.0", "logicalId": str(uuid.uuid4())}}, indent=2))
    (d / "database.tmdl").write_text("database\n\tcompatibilityLevel: 1600\n\n")
    (d / "model.tmdl").write_text("\n".join([
        "model Model", f"{T}culture: en-US", f"{T}defaultPowerBIDataSourceVersion: powerBI_V3",
        f"{T}sourceQueryCulture: en-US", f"{T}dataAccessOptions", f"{T}{T}legacyRedirects",
        f"{T}{T}returnErrorValuesAsNull", "",
        "annotation PBI_QueryOrder = [\"DataFile\",\"credit_risk_cleaned\"]", "",
        "ref table credit_risk_cleaned", "ref table 'LGD %'", ""]))
    path = str(CSV).replace("\\", "\\\\") if False else str(CSV)
    (d / "expressions.tmdl").write_text("\n".join([
        f'expression DataFile = "{path}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"{T}lineageTag: {uuid.uuid4()}", "", f"{T}annotation PBI_ResultType = Text", ""]))
    (d / "tables" / "credit_risk_cleaned.tmdl").write_text(table_tmdl())
    (d / "tables" / "LGD %.tmdl").write_text(lgd_tmdl())
    print(f"Wrote semantic model to {SM}")


if __name__ == "__main__":
    main()
