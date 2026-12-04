"""
Writes the 3-page Power BI report (PBIR format) and the .pbip project file.
Run build_model.py first; then open powerbi/Bank_Loan_Dashboard.pbip in Power BI Desktop.

    python powerbi/build_model.py
    python powerbi/build_report.py
"""
import json
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PBI = ROOT / "powerbi"
RPT = PBI / "Bank_Loan_Dashboard.Report"
DEF = RPT / "definition"
T = "credit_risk_cleaned"
LGD = "LGD %"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
THEME = "CY26SU11"
BLUE, RED, GREY = "#2E5EAA", "#C8553D", "#5B6573"
W, H = 1280, 720


# ---------- query helpers ----------------------------------------------
def col(prop, table=T):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": prop}}


def meas(prop, table=T):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": prop}}


def proj(field):
    kind = "Column" if "Column" in field else "Measure"
    f = field[kind]
    ent, prop = f["Expression"]["SourceRef"]["Entity"], f["Property"]
    return {"field": field, "queryRef": f"{ent}.{prop}", "nativeQueryRef": prop}


def lit(v):
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, (int, float)):
        s = f"{v}D"
    else:
        s = f"'{v}'"
    return {"expr": {"Literal": {"Value": s}}}


def color(hexcode):
    return {"solid": {"color": lit(hexcode)}}


def title_obj(text):
    return {"title": [{"properties": {"show": lit(True), "text": lit(text),
                                      "fontSize": lit(12), "bold": lit(True)}}]}


def in_filter(column, values):
    """Visual-level categorical filter: column IN values."""
    return {
        "name": uuid.uuid4().hex[:20],
        "field": col(column),
        "type": "Categorical",
        "filter": {
            "Version": 2,
            "From": [{"Name": "c", "Entity": T, "Type": 0}],
            "Where": [{"Condition": {"In": {
                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "c"}}, "Property": column}}],
                "Values": [[{"Literal": {"Value": f"'{v}'"}}] for v in values]}}}],
        },
    }


# ---------- visual builders ---------------------------------------------
def container(name, x, y, w, h, visual, z, filters=None):
    v = {
        "$schema": f"{SCHEMA}/visualContainer/2.13.0/schema.json",
        "name": name,
        "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z},
        "visual": visual,
    }
    if filters:
        v["filterConfig"] = {"filters": filters}
    return v


def textbox(text, size="20pt", bold=True, fg="#1F2937"):
    return {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": [
        {"textRuns": [{"value": text, "textStyle": {"fontWeight": "bold" if bold else "normal",
                                                     "fontSize": size, "color": fg}}]}]}}]},
            "drillFilterOtherVisuals": True}


def card(measure, whole=False):
    label_props = {"fontSize": lit(22), "color": color(BLUE)}
    if whole:
        label_props["labelDisplayUnits"] = lit(1)  # show 32,409 rather than 32K
    return {"visualType": "card",
            "query": {"queryState": {"Values": {"projections": [proj(meas(measure))]}}},
            "objects": {"labels": [{"properties": label_props}],
                        "categoryLabels": [{"properties": {"show": lit(True), "fontSize": lit(10)}}]},
            "visualContainerObjects": {"title": [{"properties": {"show": lit(False)}}],
                                       "border": [{"properties": {"show": lit(True), "color": color("#D9DEE5"),
                                                                  "radius": lit(6)}}]},
            "drillFilterOtherVisuals": True}


def bar(vtype, category, measure, title, fill=BLUE, sort=None, direction="Ascending"):
    sort_field = sort or col(category)
    return {"visualType": vtype,
            "query": {"queryState": {"Category": {"projections": [proj(col(category))]},
                                     "Y": {"projections": [proj(meas(measure))]}},
                      "sortDefinition": {"sort": [{"field": sort_field, "direction": direction}],
                                         "isDefaultSort": False}},
            "objects": {"dataPoint": [{"properties": {"fill": color(fill)}}],
                        "labels": [{"properties": {"show": lit(True), "fontSize": lit(9)}}],
                        "valueAxis": [{"properties": {"show": lit(False)}}],
                        "categoryAxis": [{"properties": {"fontSize": lit(9)}}]},
            "visualContainerObjects": title_obj(title),
            "drillFilterOtherVisuals": True}


def bar2(category, measures_, title, sort=None):
    """Clustered column chart with several measures side by side (e.g. predicted vs actual)."""
    return {"visualType": "clusteredColumnChart",
            "query": {"queryState": {"Category": {"projections": [proj(col(category))]},
                                     "Y": {"projections": [proj(meas(m)) for m in measures_]}},
                      "sortDefinition": {"sort": [{"field": sort or col(category), "direction": "Ascending"}],
                                         "isDefaultSort": False}},
            "objects": {"labels": [{"properties": {"show": lit(True), "fontSize": lit(8)}}],
                        "legend": [{"properties": {"show": lit(True), "position": lit("Top")}}],
                        "valueAxis": [{"properties": {"show": lit(False)}}],
                        "categoryAxis": [{"properties": {"fontSize": lit(9)}}]},
            "visualContainerObjects": title_obj(title),
            "drillFilterOtherVisuals": True}


def donut(category, measure, title):
    return {"visualType": "donutChart",
            "query": {"queryState": {"Category": {"projections": [proj(col(category))]},
                                     "Y": {"projections": [proj(meas(measure))]}},
                      "sortDefinition": {"sort": [{"field": col(category), "direction": "Ascending"}],
                                         "isDefaultSort": False}},
            "objects": {"labels": [{"properties": {"show": lit(True), "labelStyle": lit("Category, percent of total")}}],
                        "legend": [{"properties": {"show": lit(False)}}]},
            "visualContainerObjects": title_obj(title),
            "drillFilterOtherVisuals": True}


def slicer(field, title, single=False, selected=None):
    objs = {"data": [{"properties": {"mode": lit("Basic")}}],
            "header": [{"properties": {"show": lit(True), "text": lit(title)}}]}
    if single:
        objs["selection"] = [{"properties": {"singleSelect": lit(True)}}]
    if selected is not None:
        c = field["Column"]
        objs["general"] = [{"properties": {"filter": {"filter": {
            "Version": 2,
            "From": [{"Name": "s", "Entity": c["Expression"]["SourceRef"]["Entity"], "Type": 0}],
            "Where": [{"Condition": {"In": {
                "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": c["Property"]}}],
                "Values": [[{"Literal": {"Value": f"{selected}D"}}]]}}}]}}}}]
    return {"visualType": "slicer",
            "query": {"queryState": {"Values": {"projections": [proj(field)]}}},
            "objects": objs,
            "drillFilterOtherVisuals": True}


def table(columns, measures_, title, sort_field):
    projs = [proj(col(c)) for c in columns] + [proj(meas(m)) for m in measures_]
    return {"visualType": "tableEx",
            "query": {"queryState": {"Values": {"projections": projs}},
                      "sortDefinition": {"sort": [{"field": sort_field, "direction": "Descending"}],
                                         "isDefaultSort": False}},
            "visualContainerObjects": title_obj(title),
            "drillFilterOtherVisuals": True}


def matrix(rows, columns, measure, title):
    return {"visualType": "pivotTable",
            "query": {"queryState": {"Rows": {"projections": [proj(col(rows))]},
                                     "Columns": {"projections": [proj(col(columns))]},
                                     "Values": {"projections": [proj(meas(measure))]}}},
            "objects": {"values": [{"properties": {"backColor": {"solid": {"color": {"expr": {
                "FillRule": {"Input": meas(measure), "FillRule": {"linearGradient2": {
                    "min": {"color": {"Literal": {"Value": "'#F3F6FB'"}}},
                    "max": {"color": {"Literal": {"Value": f"'{RED}'"}}},
                    "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'asZero'"}}}}}}}}}}},
                "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}]},
            "visualContainerObjects": title_obj(title),
            "drillFilterOtherVisuals": True}


# ---------- pages -------------------------------------------------------
def kpi_row(y, items, x0=24, x1=W - 24):
    n = len(items)
    gap = 16
    w = (x1 - x0 - gap * (n - 1)) / n
    return [(x0 + i * (w + gap), y, w, 96, card(m, whole=(m == "Total Loans"))) for i, m in enumerate(items)]


def header(title, subtitle, sub_h=28):
    return [(24, 12, 900, 44, textbox(title)),
            (24, 50, 1232, sub_h, textbox(subtitle, size="10pt", bold=False, fg=GREY))]


M = json.loads((ROOT / "reports" / "pd_metrics.json").read_text())
MODEL_TEXT = (f"{M['model']} on 11 application features. Held-out test set: AUC {M['test_auc']:.3f} "
              f"(logistic regression {M['logit_test_auc']:.3f}, loan grade alone {M['grade_only_auc']:.3f}), "
              f"Gini {M['test_gini']:.3f}, KS {M['test_ks']:.3f}. The riskiest 20% of loans by PD hold "
              f"{M['top20_capture']:.0%} of defaults. PDs below are out-of-fold, so no loan is scored by a model "
              f"trained on it.")

pages = [
    ("Portfolio Overview", header(
        "Portfolio Overview",
        "32,409 funded consumer loans after cleaning. Source: public Credit Risk Dataset (Kaggle: laotse/credit-risk-dataset).")
     + kpi_row(88, ["Total Loans", "Total Exposure", "Default Rate", "Avg Interest Rate", "Avg Loan Amount"])
     + [(24, 200, 400, 500, donut("loan_grade", "Total Exposure", "Exposure share by loan grade")),
        (440, 200, 400, 500, bar("barChart", "loan_purpose", "Total Loans", "Loans by purpose",
                                 sort=meas("Total Loans"), direction="Descending")),
        (856, 200, 400, 500, bar("columnChart", "income_band", "Avg Loan Amount", "Average loan by income band",
                                 fill=GREY))]),
    ("Default & Risk Drivers", header(
        "Default & Risk Drivers",
        "Which borrowers default? Grade, purpose, prior defaults and income compared on the same default-rate scale.")
     + [(24, 88, 610, 300, bar("columnChart", "loan_grade", "Default Rate", "Default rate by loan grade (A to G)",
                                fill=RED)),
        (646, 88, 610, 300, bar("barChart", "loan_purpose", "Default Rate", "Default rate by loan purpose",
                                 sort=meas("Default Rate"), direction="Descending")),
        (24, 400, 400, 300, bar("columnChart", "prior_default_on_file", "Default Rate",
                                 "Default rate by prior default on credit file", fill=RED)),
        (440, 400, 400, 300, bar("columnChart", "income_band", "Default Rate", "Default rate by income band")),
        (856, 400, 400, 300, bar("columnChart", "credit_history_band", "Default Rate",
                                  "Default rate by credit-history length", fill=GREY))]),
    ("Expected Loss & Monitoring", header(
        "Expected Loss & Monitoring",
        "Expected loss = exposure at default x LGD. LGD is an assumption (no recovery data): pick a value; 60% if none is selected.")
     + [(24, 88, 220, 260, slicer(col("LGD %", LGD), "LGD % (assumption)", single=True, selected=0.6))]
     + kpi_row(88, ["Exposure at Default", "Expected Loss", "Recovery Rate", "Estimated Recovered Amount"], x0=260)
     + [(260, 200, 520, 500, table(["loan_id", "loan_grade", "loan_purpose", "annual_income", "loan_amount",
                                    "interest_rate"], [], "Watchlist: defaulted loans in grades D-G",
                                   col("loan_amount")),
         [in_filter("is_default", ["Yes"]), in_filter("loan_grade", list("DEFG"))]),
        (796, 200, 460, 500, matrix("loan_grade", "credit_history_band", "Default Rate",
                                    "Default rate: grade x credit-history length"))]),
    ("PD Model", header("Probability-of-Default Model", MODEL_TEXT, sub_h=46)
     + kpi_row(100, ["Avg Predicted PD", "Default Rate", "Model Expected Loss", "High-Risk Loans (PD > 40%)"])
     + [(24, 212, 610, 250, bar2("pd_band", ["Avg Predicted PD", "Default Rate"],
                                 "Calibration: predicted PD vs actual default rate by risk band")),
        (646, 212, 610, 250, bar2("loan_grade", ["Avg Predicted PD", "Default Rate"],
                                  "Predicted PD vs actual default rate by loan grade")),
        (24, 474, 1232, 230, table(["loan_id", "loan_grade", "loan_purpose", "home_ownership", "annual_income",
                                    "loan_percent_income", "loan_amount", "pd", "pd_band"], [],
                                   "Highest-PD loans (sorted by predicted PD)", col("pd")))]),
]


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")


def main():
    if RPT.exists():
        shutil.rmtree(RPT)
    write(PBI / "Bank_Loan_Dashboard.pbip", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": "Bank_Loan_Dashboard.Report"}}],
        "settings": {"enableAutoRecovery": True}})
    write(RPT / "definition.pbir", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": "../Bank_Loan_Dashboard.SemanticModel"}}})
    write(RPT / ".platform", {
        "$schema": "https://developer.microsoft.com/json-schemas/fabric/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": "Bank_Loan_Dashboard"},
        "config": {"version": "2.0", "logicalId": str(uuid.uuid4())}})
    write(DEF / "version.json", {"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"})
    write(DEF / "report.json", {
        "$schema": f"{SCHEMA}/report/3.2.0/schema.json",
        "themeCollection": {"baseTheme": {"name": THEME, "type": "SharedResources",
                                          "reportVersionAtImport": {"visual": "2.13.0", "report": "3.2.0",
                                                                    "page": "2.1.0"}}},
        "resourcePackages": [{"name": "SharedResources", "type": "SharedResources",
                              "items": [{"name": THEME, "path": f"BaseThemes/{THEME}.json", "type": "BaseTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True}})
    theme_src = PBI / "theme" / f"{THEME}.json"  # copied from Power BI Desktop's bundled base themes
    dst = RPT / "StaticResources" / "SharedResources" / "BaseThemes" / f"{THEME}.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(theme_src, dst)

    order = []
    for i, (display, visuals) in enumerate(pages, 1):
        pname = f"page{i}"
        order.append(pname)
        write(DEF / "pages" / pname / "page.json", {
            "$schema": f"{SCHEMA}/page/2.1.0/schema.json", "name": pname, "displayName": display,
            "displayOption": "FitToPage", "height": H, "width": W})
        for z, item in enumerate(visuals):
            x, y, w, h, vis = item[:5]
            filters = item[5] if len(item) > 5 else None
            vname = f"p{i}v{z:02d}"
            write(DEF / "pages" / pname / "visuals" / vname / "visual.json",
                  container(vname, round(x, 1), y, round(w, 1), h, vis, z * 1000, filters))
    write(DEF / "pages" / "pages.json", {"$schema": f"{SCHEMA}/pagesMetadata/1.1.0/schema.json",
                                         "pageOrder": order, "activePageName": order[0]})
    print(f"Wrote report with {len(pages)} pages to {RPT}")


if __name__ == "__main__":
    main()
