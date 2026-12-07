"""Build Samajh's practice data pack.

Every file is invented (fictional companies, people and products) but built from
known rules, so each analysis has a "right answer" to check Samajh against.

    python tools/make_practice_data.py            -> writes practice_data/
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parents[1] / "practice_data"
rng = np.random.default_rng(2026)


def save_xlsx(df_or_sheets, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    sheets = df_or_sheets if isinstance(df_or_sheets, dict) else {"Data": df_or_sheets}
    with pd.ExcelWriter(path, engine="openpyxl") as xw:
        for name, df in sheets.items():
            df.to_excel(xw, sheet_name=name, index=False)
            ws = xw.sheets[name]
            for i, col in enumerate(df.columns, start=1):
                width = min(max(len(str(col)), int(df[col].astype(str).str.len().quantile(0.9)) if len(df) else 8) + 2, 40)
                ws.column_dimensions[ws.cell(1, i).column_letter].width = width
            ws.freeze_panes = "A2"


def save_csv(df, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


# ---------------------------------------------------------------- 01 property
def property_listings():
    n = 3000
    sectors = {"F-7": 1.90, "F-10": 1.60, "E-11": 1.35, "DHA Phase 2": 1.45, "I-8": 1.20, "G-11": 1.15,
               "Bahria Town": 1.00, "Gulberg Greens": 0.95, "G-13": 0.90, "PWD Housing": 0.85}
    sector = rng.choice(list(sectors), n, p=[.07, .09, .08, .12, .09, .10, .18, .09, .10, .08])
    ptype = rng.choice(["House", "Apartment", "Townhouse"], n, p=[.55, .35, .10])
    area = np.where(ptype == "House", rng.lognormal(np.log(2600), 0.35, n),
                    np.where(ptype == "Apartment", rng.lognormal(np.log(1150), 0.30, n), rng.lognormal(np.log(1700), 0.2, n)))
    area = np.clip(area, 450, 9000).round(-1)
    beds = np.clip(np.round(area / 650 + rng.normal(0, 0.6, n)), 1, 7).astype(int)
    baths = np.clip(beds + rng.choice([-1, 0, 0, 1], n), 1, 8).astype(int)
    age = np.clip(rng.gamma(2.0, 5.0, n), 0, 40).round()
    corner = rng.random(n) < 0.15
    parking = np.where(ptype == "Apartment", rng.random(n) < 0.6, rng.random(n) < 0.95)
    listed = pd.to_datetime("2025-01-01") + pd.to_timedelta(rng.integers(0, 668, n), unit="D")
    months = (listed.year - 2025) * 12 + listed.month - 1
    type_mult = pd.Series(ptype).map({"House": 1.0, "Apartment": 0.80, "Townhouse": 0.90}).values
    rate = 18000 * pd.Series(sector).map(sectors).values * type_mult           # PKR per sq ft
    price = (rate * area * np.exp(-0.008 * age) * np.where(corner, 1.06, 1.0) * np.where(parking, 1.03, 1.0)
             * (1.005 ** months) * rng.lognormal(0, 0.12, n))
    price = (price / 1e5).round() * 1e5
    df = pd.DataFrame({"Listing_ID": [f"L-{i:05d}" for i in range(1, n + 1)], "Sector": sector, "Property_Type": ptype,
                       "Covered_Area_sqft": area.astype(int), "Bedrooms": beds, "Bathrooms": baths,
                       "Age_Years": age, "Corner_Plot": np.where(corner, "Yes", "No"),
                       "Parking": np.where(parking, "Yes", "No"), "Listed_Date": listed.normalize(),
                       "Price_PKR": price.astype("int64")})
    df.loc[rng.choice(n, 120, replace=False), "Age_Years"] = np.nan            # 4% unknown age
    typo = rng.choice(n, 3, replace=False)
    df.loc[typo, "Price_PKR"] = df.loc[typo, "Price_PKR"] * 100                # 3 data-entry mistakes
    save_xlsx(df, OUT / "01_Explore_and_Regression_Property" / "Islamabad_Property_Listings.xlsx")


# ----------------------------------------------------------------- 02 A/B test
def ab_test():
    n = 12000
    version = rng.choice(["A", "B"], n)
    device = rng.choice(["Mobile", "Desktop"], n, p=[.7, .3])
    p_click = np.where(version == "A", 0.120, 0.140) * np.where(device == "Mobile", 0.95, 1.12)
    clicked = (rng.random(n) < p_click).astype(int)
    p_buy = np.where(version == "A", 0.335, 0.310)
    purchased = (clicked & (rng.random(n) < p_buy)).astype(int)
    value = np.where(purchased == 1, rng.lognormal(np.log(2400), 0.45, n).round(-1), np.nan)
    full = pd.DataFrame({"User_ID": np.arange(100001, 100001 + n), "Version": version, "Device": device,
                         "Clicked_Buy": clicked, "Purchased": purchased, "Order_Value_PKR": value})
    save_xlsx(full, OUT / "02_AB_Test" / "Checkout_AB_Test_FULL_12000_users.xlsx")
    m = 400
    v2 = rng.choice(["A", "B"], m)
    c2 = (rng.random(m) < np.where(v2 == "A", 0.12, 0.14)).astype(int)
    pilot = pd.DataFrame({"Visitor": np.arange(1, m + 1), "Page_Version": v2, "Clicked": c2})
    save_xlsx(pilot, OUT / "02_AB_Test" / "Checkout_AB_Test_PILOT_400_users.xlsx")


# ------------------------------------------------------------------ 03 salary
def salaries():
    n = 1200
    titles = {"Customer Service Rep": (70000, .45, ["Customer Care"]), "Sales Associate": (85000, .70, ["Sales"]),
              "HR Officer": (100000, .35, ["Human Resources"]), "Marketing Specialist": (120000, .50, ["Marketing"]),
              "Finance Officer": (130000, .60, ["Finance"]), "Data Analyst": (140000, .65, ["Technology", "Finance", "Marketing"]),
              "Software Engineer": (210000, .80, ["Technology"]), "Manager": (260000, .75, ["Sales", "Finance", "Technology", "Marketing", "Customer Care"])}
    t = rng.choice(list(titles), n, p=[.18, .16, .08, .10, .10, .12, .14, .12])
    male_p = np.array([titles[x][1] for x in t])
    gender = np.where(rng.random(n) < male_p, "Male", "Female")
    dept = np.array([rng.choice(titles[x][2]) for x in t])
    exp_ = np.clip(rng.gamma(2.2, 3.0, n) + np.where(t == "Manager", 6, 0), 0, 35).round()
    age = np.clip(22 + exp_ + rng.normal(2, 2.5, n), 21, 62).round()
    edu = rng.choice(["Intermediate", "Bachelors", "Masters", "PhD"], n, p=[.12, .50, .33, .05])
    edu_mult = pd.Series(edu).map({"Intermediate": 0.92, "Bachelors": 1.0, "Masters": 1.10, "PhD": 1.20}).values
    perf = rng.choice([1, 2, 3, 4, 5], n, p=[.05, .15, .45, .25, .10])
    senior = np.clip(np.round(exp_ / 4 + rng.normal(1, 0.6, n)), 1, 5).astype(int)
    base = np.array([titles[x][0] for x in t])
    pay = base * (1 + 0.02 * exp_) * edu_mult * (1 + 0.04 * (perf - 3)) * (1 + 0.06 * (senior - 1)) * rng.lognormal(0, 0.07, n)
    pay = (pay / 100).round() * 100
    tax = (pay * 0.12 + rng.normal(0, 300, n)).round()
    df = pd.DataFrame({"Employee_ID": [f"E{i:04d}" for i in range(1, n + 1)], "Job_Title": t, "Department": dept,
                       "Gender": gender, "Age": age.astype(int), "Experience_Years": exp_.astype(int), "Education": edu,
                       "Performance_Rating": perf, "Seniority_Level": senior, "Monthly_Base_Pay_PKR": pay.astype(int),
                       "Monthly_Tax_PKR": tax.astype(int)})
    save_xlsx(df, OUT / "03_Regression_Salaries" / "Staff_Salaries.xlsx")


# -------------------------------------------------------------------- 04 loans
def loans():
    n = 8000
    grades = np.array(list("ABCDEFG"))
    g_idx = rng.choice(7, n, p=[.18, .26, .22, .15, .10, .06, .03])
    rate = np.clip(0.11 + 0.025 * g_idx + rng.normal(0, 0.008, n), 0.09, 0.32).round(3)
    term = rng.choice([36, 60], n, p=[.7, .3])
    amount = np.clip(rng.lognormal(np.log(600000), 0.6, n), 50000, 5000000).round(-3)
    income = np.clip(rng.lognormal(np.log(1800000), 0.5, n), 360000, 20000000).round(-3)
    dti = np.clip(rng.normal(18, 8, n), 0, 45).round(1)
    late = rng.poisson(0.35 + 0.1 * g_idx)
    emp = rng.choice(["< 1 year", "1-3 years", "4-6 years", "7-9 years", "10+ years"], n, p=[.12, .25, .25, .15, .23])
    home = rng.choice(["Rented", "Owned", "Family house"], n, p=[.40, .30, .30])
    purpose = rng.choice(["Business", "Education", "Home improvement", "Medical", "Wedding", "Debt consolidation", "Vehicle"], n,
                         p=[.22, .12, .14, .08, .14, .20, .10])
    logit = (-3.6 + 0.38 * g_idx + 0.55 * (term == 60) + 0.035 * dti + 0.30 * late
             - 0.35 * np.log(income / 1.8e6) + 0.25 * (home == "Rented") + 0.3 * (purpose == "Wedding"))
    default = rng.random(n) < 1 / (1 + np.exp(-logit))
    recovery = np.where(default, (amount * rng.uniform(0.05, 0.45, n)).round(-3), 0)
    df = pd.DataFrame({"Loan_ID": [f"LN{i:06d}" for i in range(1, n + 1)], "Loan_Amount_PKR": amount.astype(int),
                       "Term_Months": term, "Interest_Rate": rate, "Grade": grades[g_idx], "Annual_Income_PKR": income.astype(int),
                       "Debt_to_Income": dti, "Past_Late_Payments": late, "Employment_Length": emp, "Home": home,
                       "Purpose": purpose, "Recovery_Amount_PKR": recovery.astype(int),
                       "Defaulted": np.where(default, "Yes", "No")})
    save_xlsx(df, OUT / "04_Classification_Loans" / "Loan_Applications.xlsx")


# ------------------------------------------------------------- 05 telco churn
def telco():
    n = 10000
    tenure = np.clip(rng.gamma(1.6, 14, n), 1, 120).round()
    region = rng.choice(["Punjab North", "Punjab South", "Sindh", "KP", "Balochistan", "Islamabad"], n,
                        p=[.27, .22, .22, .14, .05, .10])
    handset = rng.choice(["Smartphone", "Feature phone"], n, p=[.72, .28])
    smart = handset == "Smartphone"
    bundle = rng.choice(["Daily", "Weekly", "Monthly", "No bundle"], n, p=[.20, .30, .30, .20])
    recharge = np.clip(rng.lognormal(np.log(650), 0.6, n) * np.where(bundle == "Monthly", 1.25, 1.0), 50, 6000).round(-1)
    data_gb = np.clip(np.where(smart, rng.lognormal(np.log(9), 0.7, n), rng.lognormal(np.log(0.3), 0.5, n)), 0, 80).round(1)
    minutes = np.clip(rng.lognormal(np.log(380), 0.6, n), 0, 4000).round()
    rc_count = np.clip(rng.poisson(np.where(bundle == "Daily", 14, np.where(bundle == "Weekly", 5, 2))), 0, 40)
    complaints = rng.poisson(0.35, n)
    wallet = rng.random(n) < np.where(smart, 0.45, 0.08)
    days = np.clip(rng.exponential(7, n), 0, 60).round()
    logit = (-2.25 + 1.6 * (tenure < 6) + 0.5 * ((tenure >= 6) & (tenure < 12)) + 1.7 * (days > 21) + 0.04 * days
             + 0.45 * complaints - 0.7 * wallet - 0.5 * (bundle == "Monthly") + 0.35 * (bundle == "No bundle")
             + 0.3 * (~smart) - 0.25 * np.log(recharge / 650))
    churn = rng.random(n) < 1 / (1 + np.exp(-logit))
    df = pd.DataFrame({"Subscriber_ID": [f"SM-{i:06d}" for i in range(1, n + 1)], "Region": region, "Handset": handset,
                       "Bundle_Type": bundle, "Tenure_Months": tenure.astype(int), "Avg_Monthly_Recharge_PKR": recharge.astype(int),
                       "Data_GB_per_Month": data_gb, "Voice_Minutes_per_Month": minutes.astype(int),
                       "Recharges_per_Month": rc_count, "Days_Since_Last_Recharge": days.astype(int),
                       "Complaints_90d": complaints, "Uses_Mobile_Wallet": np.where(wallet, "Yes", "No"),
                       "Churned": np.where(churn, "Yes", "No")})
    save_xlsx(df, OUT / "05_Classification_and_Groups_Telecom_Churn" / "Sitara_Mobile_Prepaid_Churn.xlsx")


# ------------------------------------------------------------ 06 clustering
def grocery_customers():
    seg = {"Restaurant": (180, [42000, 6000, 7000, 16000, 1500, 4000]),
           "Retail grocer": (160, [9000, 16000, 26000, 3000, 12000, 2500]),
           "Cafe": (120, [6000, 14000, 4000, 2500, 1500, 9000]),
           "Small household": (140, [3500, 3000, 4000, 1500, 1200, 800])}
    rows = []
    for name, (k, centre) in seg.items():
        X = np.clip(rng.lognormal(np.log(centre), 0.30, (k, 6)), 50, None).round(-1) * 12  # annual PKR '000 -> PKR
        if name == "Small household":
            channel = rng.choice(["Retail", "Hotel/Restaurant/Cafe"], k, p=[.75, .25])
        else:
            channel = np.repeat("Hotel/Restaurant/Cafe" if name in ("Restaurant", "Cafe") else "Retail", k)
        for i in range(k):
            rows.append([str(channel[i]), rng.choice(["Lahore", "Karachi", "Islamabad"])] + list(X[i]))
    df = pd.DataFrame(rows, columns=["Channel", "City", "Fresh_PKR", "Dairy_PKR", "Grocery_PKR", "Frozen_PKR", "Household_PKR", "Bakery_Deli_PKR"])
    df = df.sample(frac=1, random_state=1).reset_index(drop=True)
    df.insert(0, "Customer_ID", [f"W{i:04d}" for i in range(1, len(df) + 1)])
    save_xlsx(df, OUT / "06_Clustering" / "Wholesale_Customers_Annual_Spend.xlsx")


def tea_blends():
    cols = ["Strength", "Malty", "Smoky", "Floral", "Fruity", "Spicy", "Sweet", "Earthy", "Astringent", "Creamy", "Citrus", "Herbal"]
    fam = {"Strong & malty": (30, [4, 3.5, 0.5, 0.3, 0.8, 0.8, 1.5, 2.2, 2.5, 3.2, 0.2, 0.2]),
           "Light & floral": (22, [1.2, 0.3, 0.1, 3.5, 2.5, 0.2, 1.5, 0.5, 1.0, 0.3, 1.8, 1.5]),
           "Spiced": (16, [3.0, 1.5, 0.4, 0.5, 0.8, 3.8, 2.8, 1.0, 1.2, 3.0, 0.5, 1.5]),
           "Smoky": (12, [3.5, 1.2, 3.8, 0.2, 0.3, 0.6, 0.4, 3.2, 2.8, 0.5, 0.2, 0.4])}
    words1 = ["Saffron", "Morning", "Mountain", "Garden", "Royal", "Silk", "Monsoon", "Desert", "River", "Valley", "Amber", "Cedar",
              "Jasmine", "Copper", "Golden", "Misty", "Ember", "Lotus", "Velvet", "Harvest"]
    words2 = ["Brew", "Leaf", "Blend", "Cup", "Chai", "Infusion", "Reserve", "Tips"]
    names = list(dict.fromkeys(f"{a} {b}" for a in words1 for b in words2))
    rng.shuffle(names)
    rows, i = [], 0
    for f, (k, c) in fam.items():
        X = np.clip(np.round(np.array(c) + rng.normal(0, 0.55, (k, 12))), 0, 4).astype(int)
        for r in X:
            rows.append([names[i]] + list(r))
            i += 1
    df = pd.DataFrame(rows, columns=["Blend"] + cols).sample(frac=1, random_state=3).reset_index(drop=True)
    df.insert(1, "Origin", rng.choice(["Assam-style", "Kenya-style", "Ceylon-style", "China-style", "House blend"], len(df)))
    save_xlsx(df, OUT / "06_Clustering" / "Tea_Blend_Flavour_Scores.xlsx")


# ------------------------------------------------------------- 07 forecasting
EIDS = ["2023-04-21", "2023-06-29", "2024-04-10", "2024-06-17", "2025-03-31", "2025-06-07", "2026-03-20", "2026-05-27"]


def topups_daily():
    days = pd.date_range("2023-01-01", "2026-10-31", freq="D")
    t = np.arange(len(days))
    level = 9_000_000 * (1.12 ** (t / 365))
    week = np.array([1.00, 0.97, 0.96, 0.98, 1.05, 1.10, 1.04])[days.dayofweek]
    month_start = np.where(days.day <= 3, 1.15, 1.0)            # salary days
    season = 1 + 0.05 * np.sin(2 * np.pi * (days.dayofyear - 60) / 365)
    eid = np.ones(len(days))
    for e in pd.to_datetime(EIDS):
        eid[(days >= e - pd.Timedelta(days=3)) & (days < e)] = 1.40
    total = level * week * month_start * season * eid * rng.lognormal(0, 0.03, len(days))
    rows = []
    for d, v in zip(days, total):
        shares = rng.dirichlet([55, 30, 15])
        for ch, s in zip(["Retailer", "Mobile wallet", "App"], shares):
            amt = round(v * s, -2)
            rows.append([d, ch, amt, int(amt / rng.normal(140, 6))])
    df = pd.DataFrame(rows, columns=["Date", "Channel", "Topup_Revenue_PKR", "Topup_Count"])
    save_xlsx(df, OUT / "07_Forecasting" / "Sitara_Mobile_Daily_Topups.xlsx")


def monthly_sales():
    months = pd.date_range("2018-01-01", "2026-09-01", freq="MS")
    t = np.arange(len(months))
    level = 42_000_000 * (1.009 ** t)
    season = np.array([0.92, 0.88, 0.97, 1.00, 1.03, 0.98, 0.95, 1.02, 1.00, 1.04, 1.08, 1.25])[months.month - 1]
    covid = np.where((months >= "2020-04-01") & (months <= "2020-06-01"), 0.65, 1.0)
    sales = level * season * covid * rng.lognormal(0, 0.025, len(months))
    df = pd.DataFrame({"Month": months, "Sales_PKR": sales.round(-3).astype("int64"),
                       "Orders": (sales / rng.normal(3200, 60, len(months))).astype(int)})
    save_xlsx(df, OUT / "07_Forecasting" / "Chain_Store_Monthly_Sales.xlsx")


def short_series():
    weeks = pd.date_range("2026-09-07", periods=6, freq="W-MON")
    df = pd.DataFrame({"Week_Starting": weeks, "New_Signups": [140, 152, 149, 171, 168, 180]})
    save_xlsx(df, OUT / "07_Forecasting" / "Weekly_Signups_TOO_SHORT.xlsx")


# ----------------------------------------------------------- 08 messy files
def messy_multi_file():
    folder = OUT / "08_Messy_Multi_File_Shop"
    n_cust, stores = 1500, [f"S{i:02d}" for i in range(1, 13)]
    cities = {"S01": "Lahore", "S02": "Lahore", "S03": "Lahore", "S04": "Karachi", "S05": "Karachi", "S06": "Karachi",
              "S07": "Islamabad", "S08": "Islamabad", "S09": "Rawalpindi", "S10": "Faisalabad", "S11": "Multan", "S12": "Peshawar"}
    region = {"Lahore": "Central", "Karachi": "South", "Islamabad": "North", "Rawalpindi": "North", "Faisalabad": "Central",
              "Multan": "Central", "Peshawar": "North"}
    cust = pd.DataFrame({"Customer_ID": [f"C{i:05d}" for i in range(1, n_cust + 1)],
                         "Age": rng.integers(18, 70, n_cust).astype(float),
                         "Gender": rng.choice(["Female", "Male"], n_cust),
                         "City": rng.choice(list(set(cities.values())), n_cust),
                         "Loyalty_Member": rng.choice(["Yes", "No"], n_cust, p=[.35, .65]),
                         "Joined": pd.to_datetime("2022-01-01") + pd.to_timedelta(rng.integers(0, 1400, n_cust), unit="D")})
    cust.loc[rng.choice(n_cust, 120, replace=False), "Age"] = np.nan            # 8% missing age
    store_df = pd.DataFrame({"Code": stores, "Store_Name": [f"{cities[s]} {['Mall', 'Market', 'Road'][i % 3]}" for i, s in enumerate(stores)],
                             "City": [cities[s] for s in stores], "Region": [region[cities[s]] for s in stores]})
    save_xlsx({"Customers": cust, "Stores": store_df}, folder / "Shop_Master_Data.xlsx")

    loyal = set(cust.loc[cust.Loyalty_Member == "Yes", "Customer_ID"])
    for m, (mname, days_in) in enumerate([("Jan", 31), ("Feb", 28), ("Mar", 31)], start=1):
        k = 5200 + 300 * m
        day = rng.integers(1, days_in + 1, k)
        dates = pd.to_datetime({"year": 2026, "month": m, "day": day})
        wkend = dates.dt.dayofweek.isin([5, 6])
        ids = rng.choice(cust.Customer_ID, k)
        ids = np.where(rng.random(k) < 0.03, rng.choice([f"C9{i:04d}" for i in range(200)], k), ids)  # 3% unknown customers
        amount = rng.lognormal(np.log(2200), 0.55, k) * np.where(wkend, 1.15, 1.0) * np.where(pd.Series(ids).isin(loyal), 1.2, 1.0)
        df = pd.DataFrame({"Date": dates.dt.strftime("%d/%m/%Y"), "Customer_ID": ids, "Store_Code": rng.choice(stores, k),
                           "Category": rng.choice(["Grocery", "Household", "Personal care", "Snacks", "Beverages"], k),
                           "Items": rng.integers(1, 12, k), "Amount": amount.round(-1)})
        if mname == "Feb":
            df = df.rename(columns={"Customer_ID": "customer id", "Amount": " amount "})   # different spelling
        if mname == "Mar":
            df["Amount"] = ["PKR " + f"{v:,.0f}" for v in df["Amount"]]                    # numbers saved as text
            df["Category"] = df["Category"] + "  "                                         # trailing spaces
            df = pd.concat([df, df.sample(40, random_state=2)])                             # 40 repeated rows
            df.iloc[7, df.columns.get_loc("Amount")] = "PKR 9,999,999"                     # a typing mistake
        save_csv(df, folder / f"Sales_{mname}_2026.csv")

    # returns: dates where every day is 12 or less -> day/month order is ambiguous
    k = 300
    rd = pd.to_datetime({"year": 2026, "month": rng.integers(1, 4, k), "day": rng.integers(1, 13, k)})
    ret = pd.DataFrame({"Return_Date": rd.dt.strftime("%d/%m/%Y"), "Customer_ID": rng.choice(cust.Customer_ID, k),
                        "Reason": rng.choice(["Damaged", "Wrong item", "Expired", "Changed mind"], k),
                        "Refund_PKR": rng.lognormal(np.log(900), 0.5, k).round(-1)})
    save_csv(ret, folder / "Returns_Q1_2026.csv")

    # April file saved without a header row
    apr = pd.DataFrame({"a": ["01/04/2026", "01/04/2026"], "b": ["C00001", "C00002"], "c": ["S01", "S04"],
                        "d": ["Grocery", "Snacks"], "e": [3, 2], "f": [2450, 1300]})
    apr.to_csv(folder / "Sales_Apr_2026_NO_HEADER.csv", index=False, header=False)


def main():
    for f in (property_listings, ab_test, salaries, loans, telco, grocery_customers, tea_blends,
              topups_daily, monthly_sales, short_series, messy_multi_file):
        f()
        print("made", f.__name__)


if __name__ == "__main__":
    main()
