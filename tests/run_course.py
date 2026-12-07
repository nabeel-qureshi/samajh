"""Run every recipe on the LBS course datasets and print the headline numbers."""
import sys, time
from pathlib import Path
from samajh.workspace import Workspace
from samajh.recipes import BY_ID

D = Path(sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads/LBS/Datasets")

def load(*files):
    ws = Workspace()
    for f in files:
        p = D / f
        ws.add_file(p.name, p.read_bytes())
    ws.rebuild()
    return ws

def go(ws, table, rid, **over):
    prof = ws.profile(table)
    r = BY_ID[rid]
    params = {f["name"]: f.get("default") for f in r.fields(prof)}
    params.update(over)
    t = time.time()
    res = r.run(ws.frame(table), params, prof, ws.view_code(table))
    print(f"\n### {rid} on {table} ({time.time()-t:.1f}s) params={ {k:v for k,v in params.items() if k!='factors' and k!='columns'} }")
    print("HEADLINE:", res.headline)
    print("SUMMARY:", res.summary)
    for w in res.warnings: print("WARN:", w)
    print("METRICS:", {k: (round(v,4) if isinstance(v,float) else v) for k,v in res.metrics.items() if k!='inertia'})
    return res

ws = load("Module_6_Whisky/Whisky_dataset.csv")
t = ws.analysis_tables()[0]
print(ws.profile(t)["columns"])
go(ws, t, "groups", columns=['Body','Sweetness','Smoky','Medicinal','Tobacco','Honey','Spicy','Winey','Nutty','Malty','Fruity','Floral'], label="Distillery")
go(ws, t, "explore")

ws = load("Module_5_Lending_Club_and_Churn/Bank_Customer_Churn.csv")
t = ws.analysis_tables()[0]
go(ws, t, "groups", columns=['credit_score','age','tenure','balance','products_number','estimated_salary','active_member'])
go(ws, t, "predict")

ws = load("Module_3_AB_Testing/comprehensive_ab_test.csv")
t = ws.analysis_tables()[0]
print([ (c['name'],c['role']) for c in ws.profile(t)['columns']])
go(ws, t, "compare")
go(ws, t, "compare", outcome="clicked")

ws = load("Module_4_Salary/Salary_data.csv")
t = ws.analysis_tables()[0]
print([ (c['name'],c['role']) for c in ws.profile(t)['columns']])
go(ws, t, "drivers")

ws = load("Module_5_Lending_Club_and_Churn/LendingClub_Data_BAGAI.csv")
t = ws.analysis_tables()[0]
print([ (c['name'],c['role']) for c in ws.profile(t)['columns']])
for s in ws.state()['steps']: print('STEP', s['kind'], s['text'])
go(ws, t, "predict")
