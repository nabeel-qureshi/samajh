"""Samajh must find the answers built into the practice data (tools/make_practice_data.py)."""
from pathlib import Path

import pytest

from samajh.recipes import BY_ID
from samajh.workspace import Workspace

P = Path(__file__).resolve().parents[1] / "practice_data"
pytestmark = pytest.mark.skipif(not P.exists(), reason="run tools/make_practice_data.py first")


def load(*files):
    ws = Workspace()
    for f in files:
        ws.add_file(Path(f).name, (P / f).read_bytes())
    ws.rebuild()
    return ws


def run(ws, t, rid, **over):
    prof = ws.profile(t)
    p = {f["name"]: f.get("default") for f in BY_ID[rid].fields(prof)}
    p.update(over)
    return BY_ID[rid].run(ws.frame(t), p, prof, ws.view_code(t))


def effect(res, label):
    row = next(r for r in res.tables[0]["rows"] if r[0] == label)
    import re
    pct = float(re.search(r"([\d.]+)%", row[1]).group(1))
    return -pct if "lower" in row[1] else pct


def test_property_effects():
    ws = load("01_Explore_and_Regression_Property/Islamabad_Property_Listings.xlsx")
    r = run(ws, ws.analysis_tables()[0], "drivers")
    assert abs(effect(r, "Property_Type: Apartment (vs House)") - (-20)) < 3
    assert abs(effect(r, "Sector: F-7 (vs Bahria Town)") - 90) < 8
    assert abs(effect(r, "Covered_Area_sqft") - 10) < 1.5


def test_gender_gap_disappears():
    ws = load("03_Regression_Salaries/Staff_Salaries.xlsx")
    t = ws.analysis_tables()[0]
    raw = run(ws, t, "compare", group="Gender", outcome="Monthly_Base_Pay_PKR")
    assert raw.metrics["p_value"] < 0.001
    fair = run(ws, t, "drivers", factors=["Job_Title", "Gender", "Experience_Years", "Education", "Performance_Rating", "Seniority_Level"])
    row = next(r for r in fair.tables[0]["rows"] if r[0].startswith("Gender"))
    assert row[3] == "Could be noise"
    leak = run(ws, t, "drivers")
    assert leak.headline.startswith("Check “Monthly_Tax_PKR”")


def test_loans_leakage_and_realistic_model():
    ws = load("04_Classification_Loans/Loan_Applications.xlsx")
    t = ws.analysis_tables()[0]
    assert run(ws, t, "predict").headline.startswith("Too good to be true")
    f = [c for c in next(x for x in BY_ID["predict"].fields(ws.profile(t)) if x["name"] == "factors")["default"] if c != "Recovery_Amount_PKR"]
    assert 0.66 < run(ws, t, "predict", factors=f).metrics["auc"] < 0.78


def test_tea_families_exact():
    ws = load("06_Clustering/Tea_Blend_Flavour_Scores.xlsx")
    r = run(ws, ws.analysis_tables()[0], "groups")
    assert r.metrics["sizes"] == [30, 22, 16, 12]


def test_topups_forecast_close_to_truth():
    ws = load("07_Forecasting/Sitara_Mobile_Daily_Topups.xlsx")
    r = run(ws, ws.analysis_tables()[0], "forecast", every="month")
    assert abs(r.metrics["total"] / 2.638e9 - 1) < 0.03


def test_messy_shop_cleaning():
    F = "08_Messy_Multi_File_Shop/"
    ws = load(*[F + f for f in ["Sales_Jan_2026.csv", "Sales_Feb_2026.csv", "Sales_Mar_2026.csv", "Shop_Master_Data.xlsx",
                                 "Returns_Q1_2026.csv", "Sales_Apr_2026_NO_HEADER.csv"]])
    st = ws.state()
    assert any("NO_HEADER" in e for e in st["errors"])
    assert any(s["kind"] == "question" and "Return_Date" in s["text"] for s in st["steps"])
    assert str(ws.tables["Sales"]["Amount"].dtype).lower().startswith("float")
    for l in list(ws.links):
        ws.act({"type": "link", "id": l.id, "confirmed": True})
    ws.act({"type": "remove_duplicates", "table": "Sales"})
    ws.act({"type": "remove_outliers", "table": "Sales", "column": "Amount"})
    t = "Sales + Shop_Master_Data_Stores + Shop_Master_Data_Customers"
    r = run(ws, t, "compare", group="Loyalty_Member", outcome="Amount")
    assert r.metrics["p_value"] < 0.001 and 0.15 < r.metrics["diff"] / 2670 < 0.26
