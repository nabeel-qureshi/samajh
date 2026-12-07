"""Run Samajh on every practice case and write the answer key.

    python tools/make_practice_data.py
    python tools/build_practice_guide.py      -> practice_data/PRACTICE_GUIDE.xlsx and .md
"""
from __future__ import annotations

import sys
import warnings
from pathlib import Path

import pandas as pd

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from samajh.recipes import BY_ID  # noqa: E402
from samajh.workspace import Workspace  # noqa: E402

P = ROOT / "practice_data"
SHOP = ["08_Messy_Multi_File_Shop/" + f for f in
        ["Sales_Jan_2026.csv", "Sales_Feb_2026.csv", "Sales_Mar_2026.csv", "Shop_Master_Data.xlsx", "Returns_Q1_2026.csv"]]
SHOP_ALL = SHOP + ["08_Messy_Multi_File_Shop/Sales_Apr_2026_NO_HEADER.csv"]
LINKED = "Sales + Shop_Master_Data_Stores + Shop_Master_Data_Customers"
TEA = ["Strength", "Malty", "Smoky", "Floral", "Fruity", "Spicy", "Sweet", "Earthy", "Astringent", "Creamy", "Citrus", "Herbal"]


def load(files):
    ws = Workspace()
    for f in files:
        ws.add_file(Path(f).name, (P / f).read_bytes())
    ws.rebuild()
    return ws


def link_all(ws):
    for l in list(ws.links):
        ws.act({"type": "link", "id": l.id, "confirmed": True})


def clean_shop(ws):
    link_all(ws)
    ws.act({"type": "remove_duplicates", "table": "Sales"})
    ws.act({"type": "remove_outliers", "table": "Sales", "column": "Amount"})


def no_tax(ws, t):
    return [c for c in ["Job_Title", "Department", "Gender", "Age", "Experience_Years", "Education",
                        "Performance_Rating", "Seniority_Level"]]


def loan_factors(ws, t):
    prof = ws.profile(t)
    f = next(x for x in BY_ID["predict"].fields(prof) if x["name"] == "factors")["default"]
    return [c for c in f if c != "Recovery_Amount_PKR"]


# (topic, module, files, setup, table, recipe, params, how-to, built-in truth, lesson)
CASES = [
    ("Explore a new dataset", "M1–2 Explore & visualise", ["01_Explore_and_Regression_Property/Islamabad_Property_Listings.xlsx"], None, None, "explore", {},
     "Add the file → Check data → Ask: “What does my data look like?”",
     "3,000 listings. Bedrooms/bathrooms follow area. 4% of ages blank. 3 prices typed 100× too big.",
     "Check data warns about the 3 extreme prices and the blank ages before any analysis."),
    ("What drives property prices", "M4 Regression + log transforms", ["01_Explore_and_Regression_Property/Islamabad_Property_Listings.xlsx"], None, None, "drivers", {},
     "Ask: “What makes a number go up or down?” (defaults: Price_PKR explained by everything)",
     "Price per sq ft: F-7 +90%, F-10 +60%, DHA +45% vs Bahria Town; Apartment −20%, Townhouse −10%; 10% more area = +10% price; corner +6%; each year of age −0.8%; bedrooms/bathrooms add nothing extra.",
     "Percent mode + log of area recovers the true effects; bedrooms show “could be noise” because they only repeat area."),
    ("Raw comparison vs fair comparison", "M3 vs M4 (confounding)", ["01_Explore_and_Regression_Property/Islamabad_Property_Listings.xlsx"], None, None, "compare",
     {"group": "Corner_Plot", "outcome": "Price_PKR"},
     "Ask: “Did the change really make a difference?” → group Corner_Plot, compare Price_PKR",
     "Corner plots really are +6% (same size, sector, age).",
     "The simple comparison says “could be luck” (corners are often smaller); the regression above, holding the rest the same, finds the +7%."),
    ("A/B test: clicks", "M3 Hypothesis test", ["02_AB_Test/Checkout_AB_Test_FULL_12000_users.xlsx"], None, None, "compare", {},
     "Add the FULL file → Ask: compare (defaults: Version, Clicked_Buy)", "Click rate A 12% → B 14%.",
     "Gap is real (p < 0.01) with a 95% range for the true gap."),
    ("A/B test: purchases", "M3 Sample size", ["02_AB_Test/Checkout_AB_Test_FULL_12000_users.xlsx"], None, None, "compare",
     {"group": "Version", "outcome": "Purchased"},
     "Same file → compare Version on Purchased", "Purchases A 4.0% vs B 4.3%: a tiny real gain.",
     "Not provable with 12,000 users: Samajh says how many users per group you would need."),
    ("A/B test: order value", "M3 t-test (numbers)", ["02_AB_Test/Checkout_AB_Test_FULL_12000_users.xlsx"], None, None, "compare",
     {"group": "Version", "outcome": "Order_Value_PKR"},
     "Same file → compare Version on Order_Value_PKR", "Order value is the same for A and B (about PKR 2,600).",
     "Averages are compared with a Welch t-test; only buyers have a value, so 96% of rows are empty (flagged)."),
    ("A/B test: small pilot", "M3 Small samples", ["02_AB_Test/Checkout_AB_Test_PILOT_400_users.xlsx"], None, None, "compare", {},
     "Add the PILOT file → compare (defaults)", "Same +2 point improvement, only 400 users.",
     "Too few users to be sure: wide range, “could be luck”, and the users needed."),
    ("Is there a gender pay gap?", "M3 raw gap", ["03_Regression_Salaries/Staff_Salaries.xlsx"], None, None, "compare",
     {"group": "Gender", "outcome": "Monthly_Base_Pay_PKR"},
     "Add the file → compare Gender on Monthly_Base_Pay_PKR", "Pay rules ignore gender; men are more often in higher-paid jobs.",
     "The raw gap is large and “very likely real”…"),
    ("…holding job, education and experience the same", "M4 Regression (confounding)", ["03_Regression_Salaries/Staff_Salaries.xlsx"], None, None, "drivers",
     {"target": "Monthly_Base_Pay_PKR", "factors": no_tax},
     "Ask: what drives Monthly_Base_Pay_PKR → untick Monthly_Tax_PKR",
     "Masters +10%, PhD +20%, Intermediate −8% vs Bachelors; +4% per performance point; +6% per seniority level; gender 0%.",
     "Gender drops to “could be noise”: the raw gap came from job mix. Department/Job title overlap is flagged by name."),
    ("Leakage trap: tax", "M4 Information leakage", ["03_Regression_Salaries/Staff_Salaries.xlsx"], None, None, "drivers",
     {"target": "Monthly_Base_Pay_PKR"},
     "Same, but keep every column ticked (the default)", "Monthly_Tax_PKR is calculated FROM pay.",
     "Samajh warns that tax “almost perfectly matches” pay: it's leakage, untick it."),
    ("Leakage trap: recovery amount", "M5 Information leakage", ["04_Classification_Loans/Loan_Applications.xlsx"], None, None, "predict", {},
     "Add the file → Ask: “Who is likely to say yes?” (defaults)", "Recovery_Amount_PKR is only filled in after a loan defaults.",
     "AUC 1.00 → headline “Too good to be true” and a leakage warning."),
    ("Predict loan defaults", "M5 Logistic regression, ROC/AUC, threshold", ["04_Classification_Loans/Loan_Applications.xlsx"], None, None, "predict",
     {"factors": loan_factors},
     "Same → untick Recovery_Amount_PKR", "Default risk rises with grade, 60-month term, debt-to-income, late payments, renting, wedding loans; ~17% default.",
     "Realistic AUC ~0.7; confusion matrix, the cautious-vs-catch-more table, and a risk score per loan in the Excel download."),
    ("Do 60-month loans default more?", "M3 Proportions", ["04_Classification_Loans/Loan_Applications.xlsx"], None, None, "compare",
     {"group": "Term_Months", "outcome": "Defaulted"},
     "Compare Term_Months on Defaulted", "60-month loans are riskier.", "About 22% vs 15%, very likely real."),
    ("Predict prepaid churn", "M5 Classification + random forest", ["05_Classification_and_Groups_Telecom_Churn/Sitara_Mobile_Prepaid_Churn.xlsx"], None, None, "predict", {},
     "Add the file → Ask: predict (defaults: Churned)",
     "Churn is driven by short tenure (<6 months), >21 days since last recharge, complaints, no wallet, no bundle; ~19% churn.",
     "Top signals match the truth; random forest compared side by side."),
    ("Customer groups and churn", "M6 Clustering + check column", ["05_Classification_and_Groups_Telecom_Churn/Sitara_Mobile_Prepaid_Churn.xlsx"], None, None, "groups", {},
     "Ask: “Are there natural groups?” (defaults; check against Churned)",
     "Subscribers who haven't recharged for 3 weeks churn far more.",
     "Churned wasn't used to build the groups, yet one group churns ~4× more than another."),
    ("Does the mobile wallet keep customers?", "M3 Proportions", ["05_Classification_and_Groups_Telecom_Churn/Sitara_Mobile_Prepaid_Churn.xlsx"], None, None, "compare",
     {"group": "Uses_Mobile_Wallet", "outcome": "Churned"},
     "Compare Uses_Mobile_Wallet on Churned", "Wallet users churn less.", "About 13% vs 22%, very likely real (a link, not proof of cause)."),
    ("When the data can't explain a number", "M4 Low R²", ["05_Classification_and_Groups_Telecom_Churn/Sitara_Mobile_Prepaid_Churn.xlsx"], None, None, "drivers",
     {"target": "Avg_Monthly_Recharge_PKR"},
     "What drives Avg_Monthly_Recharge_PKR?", "Recharge is mostly random here; only the Monthly bundle adds ~25%.",
     "Headline says the columns explain little; the bundle effect is still found."),
    ("Wholesale customer segments", "M6 Clustering with scaling", ["06_Clustering/Wholesale_Customers_Annual_Spend.xlsx"], None, None, "groups",
     {"check": "Channel"},
     "Add the file → Find groups → check against Channel",
     "4 segments: restaurants (fresh+frozen) 180, retail grocers (grocery+household) 160, small households 140, cafés (dairy+bakery) 120.",
     "Found with the right sizes and names; Channel lines up with the groups."),
    ("Tea flavour families", "M6 Clustering (shared 0–4 scale)", ["06_Clustering/Tea_Blend_Flavour_Scores.xlsx"], None, None, "groups",
     {"columns": TEA, "label": "Blend"},
     "Add the file → Find groups (defaults)", "4 families: strong & malty 30, light & floral 22, spiced 16, smoky 12.",
     "Exact sizes recovered; no rescaling because every score is 0–4 (like the whisky assignment)."),
    ("Forecast monthly top-ups vs target", "Forecasting (added)", ["07_Forecasting/Sitara_Mobile_Daily_Topups.xlsx"], None, None, "forecast",
     {"every": "month", "target": 2_700_000_000},
     "Add the file → Ask: forecast → by month, target 2700000000",
     "True next 6 months: PKR 2.64 billion (growth, yearly cycle, salary days, Eid).",
     "Forecast ≈ 2.64 billion with a likely range and the chance of reaching 2.7 billion."),
    ("Forecast daily top-ups", "Forecasting limits", ["07_Forecasting/Sitara_Mobile_Daily_Topups.xlsx"], None, None, "forecast",
     {"every": "day"},
     "Same → by day", "Salary-day spikes (1st–3rd) and Eid don't repeat weekly.",
     "Daily is harder (typical error ~15%) than monthly (~3%): pick the period that matches the decision."),
    ("Forecast a year ahead", "Forecasting with yearly season", ["07_Forecasting/Chain_Store_Monthly_Sales.xlsx"], None, None, "forecast",
     {"ahead": 12},
     "Add the file → forecast, 12 periods ahead", "True next 12 months: PKR 1.37 billion; December peak; a Covid dip in 2020.",
     "About 1.33 billion with the true value inside the range."),
    ("Too little history", "Forecasting needs history", ["07_Forecasting/Weekly_Signups_TOO_SHORT.xlsx"], None, None, "forecast", {},
     "Add the file → look at the forecast card / try it", "Only 6 weeks of data.",
     "Samajh refuses politely: needs at least 8 weeks."),
    ("Messy files: check step", "Cleaning & multi-file", SHOP_ALL, None, None, None, {},
     "Choose the whole 08 folder → Check data",
     "3 monthly sales files (one with different column spellings, one with “PKR 1,250” text and a 9,999,999 typo, 40 repeats), customers+stores in one Excel, returns with ambiguous dates, a file without headers.",
     "Combines the 3 months, turns text into numbers, asks day-or-month for returns, skips the no-header file, offers to link Sales↔Customers↔Stores."),
    ("Messy files: before cleaning", "Why cleaning matters", SHOP, link_all, LINKED, "compare",
     {"group": "Loyalty_Member", "outcome": "Amount"},
     "Use both links, keep repeats and extreme values → compare Loyalty_Member on Amount",
     "Loyalty members really spend +20%.", "With the 9,999,999 typo still in, the answer is wrong or “could be luck”."),
    ("Messy files: after cleaning", "Why cleaning matters", SHOP, clean_shop, LINKED, "compare",
     {"group": "Loyalty_Member", "outcome": "Amount"},
     "Remove the 40 repeats and the extreme Amount rows → same comparison",
     "Loyalty members really spend +20%.", "Now it shows about +20%, very likely real."),
    ("Messy files: forecast daily sales", "Forecast after cleaning", SHOP, clean_shop, LINKED, "forecast", {"every": "day"},
     "After cleaning → forecast by day", "About 190 sales a day averaging ~PKR 2,900 (≈ PKR 15–16 million per 28 days); weekends +15%.", "Weekly pattern found; typical error under 10%."),
]


def headline_numbers(res):
    m = res.metrics
    keep = {k: v for k, v in m.items() if k in ("r2", "r2_test", "auc", "auc_rf", "p_value", "value_a", "value_b", "k", "sizes",
                                              "total", "mape", "chance", "precision", "recall")}
    out = []
    for k, v in keep.items():
        if isinstance(v, float):
            v = f"{v:,.0f}" if abs(v) > 1000 else f"{v:.3f}"
        out.append(f"{k}={v}")
    return ", ".join(out)


def main():
    rows = []
    for i, (topic, module, files, setup, table, rid, params, how, truth, lesson) in enumerate(CASES, start=1):
        ws = load(files)
        if setup:
            setup(ws)
        if rid is None:
            st = ws.state()
            shows = " | ".join([s["text"] for s in st["steps"] if s["kind"] != "done"][:6] + st["errors"])
            numbers = f"{len(st['tables'])} tables, {len(st['links'])} suggested links"
        else:
            t = table or ws.analysis_tables()[0]
            prof = ws.profile(t)
            r = BY_ID[rid]
            p = {f["name"]: f.get("default") for f in r.fields(prof)}
            p.update({k: (v(ws, t) if callable(v) else v) for k, v in params.items()})
            try:
                res = r.run(ws.frame(t), p, prof, ws.view_code(t))
                shows = res.headline
                numbers = headline_numbers(res)
            except Exception as e:  # noqa: BLE001 - e.g. NotReady is the expected answer
                shows, numbers = f"Not ready: {e}", ""
        print(f"{i:2d}. {topic}: {shows}")
        rows.append({"#": i, "Course topic": module, "Case": topic,
                     "Files to add": "\n".join(files), "In Samajh": how,
                     "Built into the data (the truth)": truth, "Samajh says": shows, "Key numbers": numbers,
                     "What to notice": lesson})
    df = pd.DataFrame(rows)
    with pd.ExcelWriter(P / "PRACTICE_GUIDE.xlsx", engine="openpyxl") as xw:
        df.to_excel(xw, sheet_name="Cases", index=False)
        ws_ = xw.sheets["Cases"]
        widths = [5, 26, 30, 42, 42, 50, 50, 34, 50]
        from openpyxl.styles import Alignment, Font, PatternFill
        for i, w in enumerate(widths, start=1):
            ws_.column_dimensions[ws_.cell(1, i).column_letter].width = w
        for row in ws_.iter_rows():
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        for c in ws_[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor="0F766E")
        ws_.freeze_panes = "D2"
    md = ["# Samajh practice data: answer key", "",
          "Every file here is invented (fictional people, shops and a fictional mobile operator, “Sitara Mobile”), "
          "but built from known rules, so each question has a right answer to check Samajh against.",
          "Rebuild everything with `python tools/make_practice_data.py` then `python tools/build_practice_guide.py`.", ""]
    for r in rows:
        md += [f"## {r['#']}. {r['Case']}  ·  *{r['Course topic']}*", "",
               f"- **Files:** {', '.join('`' + f + '`' for f in r['Files to add'].splitlines())}",
               f"- **In Samajh:** {r['In Samajh']}",
               f"- **Built into the data:** {r['Built into the data (the truth)']}",
               f"- **Samajh says:** {r['Samajh says']}",
               f"- **Notice:** {r['What to notice']}", ""]
    (P / "PRACTICE_GUIDE.md").write_text("\n".join(md), encoding="utf-8")
    print("written", P / "PRACTICE_GUIDE.xlsx")


if __name__ == "__main__":
    main()
