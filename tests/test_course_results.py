"""Samajh must reproduce known results from the course datasets.

Run:  python -m pytest tests -q
Set SAMAJH_DATA to the folder that holds the course datasets (one sub-folder per module).
Tests are skipped when a dataset isn't there.
"""
import os
from pathlib import Path

import pytest

from samajh.recipes import BY_ID
from samajh.workspace import Workspace

DATA = Path(os.environ.get("SAMAJH_DATA", "datasets"))
WHISKY = ["Body", "Sweetness", "Smoky", "Medicinal", "Tobacco", "Honey", "Spicy", "Winey", "Nutty", "Malty", "Fruity", "Floral"]


def load(rel):
    p = DATA / rel
    if not p.exists():
        pytest.skip(f"{p} not found")
    ws = Workspace()
    ws.add_file(p.name, p.read_bytes())
    ws.rebuild()
    t = ws.analysis_tables()[0]
    return ws, t, ws.profile(t)


def run(ws, t, prof, rid, **over):
    r = BY_ID[rid]
    params = {f["name"]: f.get("default") for f in r.fields(prof)}
    params.update(over)
    return r.run(ws.frame(t), params, prof, ws.view_code(t))


def test_whisky_four_flavour_families():
    ws, t, prof = load("Module_6_Whisky/Whisky_dataset.csv")
    res = run(ws, t, prof, "groups", columns=WHISKY, label="Distillery")
    assert res.metrics["k"] == 4
    assert res.metrics["sizes"] == [36, 29, 15, 6]


def test_bank_churn_groups_and_prediction():
    ws, t, prof = load("Module_5_Lending_Club_and_Churn/Bank_Customer_Churn.csv")
    cols = ["credit_score", "age", "tenure", "balance", "products_number", "estimated_salary", "active_member"]
    g = run(ws, t, prof, "groups", columns=cols, check="churn")
    assert g.metrics["k"] == 4 and sorted(g.metrics["sizes"]) == [1125, 2789, 2856, 3230]
    p = run(ws, t, prof, "predict", target="churn")
    assert 0.74 < p.metrics["auc"] < 0.80
    assert p.metrics["auc_rf"] > p.metrics["auc"]


def test_ab_test_version_b_wins_on_clicks():
    ws, t, prof = load("Module_3_AB_Testing/comprehensive_ab_test.csv")
    res = run(ws, t, prof, "compare", group="version", outcome="clicked")
    assert res.metrics["value_a"] == "14.0%" and res.metrics["value_b"] == "16.6%"
    assert res.metrics["p_value"] < 0.001


def test_salary_regression():
    ws, t, prof = load("Module_4_Salary/Salary_data.csv")
    res = run(ws, t, prof, "drivers", target="BasePay")
    assert 0.80 < res.metrics["r2"] < 0.90


def test_multi_file_stack_and_link(tmp_path):
    import pandas as pd
    for m in ("Jan", "Feb"):
        pd.DataFrame({"Customer_ID": ["C1", "C2", "C3"], "Amount": ["1,200", "300", "4,500"]}).to_csv(tmp_path / f"Sales_{m}.csv", index=False)
    pd.DataFrame({"Customer_ID": ["C1", "C2", "C3"], "City": ["Lahore", "Karachi", "Islamabad"]}).to_csv(tmp_path / "Customers.csv", index=False)
    ws = Workspace()
    for f in sorted(tmp_path.iterdir()):
        ws.add_file(f.name, f.read_bytes())
    ws.rebuild()
    assert set(ws.tables) == {"Sales", "Customers"}
    assert len(ws.tables["Sales"]) == 6
    assert ws.tables["Sales"]["Amount"].sum() == 12000
    assert ws.links and ws.links[0].left == "Sales" and ws.links[0].coverage == 1.0
    ws.act({"type": "link", "id": ws.links[0].id})
    assert "Sales + Customers" in ws.analysis_tables()
    assert "City" in ws.frame("Sales + Customers").columns
