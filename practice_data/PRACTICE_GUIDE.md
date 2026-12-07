# Samajh practice data: answer key

Every file here is invented (fictional people, shops and a fictional mobile operator, “Sitara Mobile”), but built from known rules, so each question has a right answer to check Samajh against.
Rebuild everything with `python tools/make_practice_data.py` then `python tools/build_practice_guide.py`.

## 1. Explore a new dataset  ·  *M1–2 Explore & visualise*

- **Files:** `01_Explore_and_Regression_Property/Islamabad_Property_Listings.xlsx`
- **In Samajh:** Add the file → Check data → Ask: “What does my data look like?”
- **Built into the data:** 3,000 listings. Bedrooms/bathrooms follow area. 4% of ages blank. 3 prices typed 100× too big.
- **Samajh says:** 3,000 rows, 11 columns: here is what stands out
- **Notice:** Check data warns about the 3 extreme prices and the blank ages before any analysis.

## 2. What drives property prices  ·  *M4 Regression + log transforms*

- **Files:** `01_Explore_and_Regression_Property/Islamabad_Property_Listings.xlsx`
- **In Samajh:** Ask: “What makes a number go up or down?” (defaults: Price_PKR explained by everything)
- **Built into the data:** Price per sq ft: F-7 +90%, F-10 +60%, DHA +45% vs Bahria Town; Apartment −20%, Townhouse −10%; 10% more area = +10% price; corner +6%; each year of age −0.8%; bedrooms/bathrooms add nothing extra.
- **Samajh says:** “Sector” and “Covered_Area_sqft” matter most for “Price_PKR” (together the factors explain 92%)
- **Notice:** Percent mode + log of area recovers the true effects; bedrooms show “could be noise” because they only repeat area.

## 3. Raw comparison vs fair comparison  ·  *M3 vs M4 (confounding)*

- **Files:** `01_Explore_and_Regression_Property/Islamabad_Property_Listings.xlsx`
- **In Samajh:** Ask: “Did the change really make a difference?” → group Corner_Plot, compare Price_PKR
- **Built into the data:** Corner plots really are +6% (same size, sector, age).
- **Samajh says:** Corner_Plot = Yes is lower than Corner_Plot = No: 46.7 million vs 50.8 million — but it could be luck
- **Notice:** The simple comparison says “could be luck” (corners are often smaller); the regression above, holding the rest the same, finds the +7%.

## 4. A/B test: clicks  ·  *M3 Hypothesis test*

- **Files:** `02_AB_Test/Checkout_AB_Test_FULL_12000_users.xlsx`
- **In Samajh:** Add the FULL file → Ask: compare (defaults: Version, Clicked_Buy)
- **Built into the data:** Click rate A 12% → B 14%.
- **Samajh says:** Version = B is higher than Version = A: 14.4% vs 12.6% — and the gap looks real
- **Notice:** Gap is real (p < 0.01) with a 95% range for the true gap.

## 5. A/B test: purchases  ·  *M3 Sample size*

- **Files:** `02_AB_Test/Checkout_AB_Test_FULL_12000_users.xlsx`
- **In Samajh:** Same file → compare Version on Purchased
- **Built into the data:** Purchases A 4.0% vs B 4.3%: a tiny real gain.
- **Samajh says:** Version = B is higher than Version = A: 4.5% vs 4.3% — but it could be luck
- **Notice:** Not provable with 12,000 users: Samajh says how many users per group you would need.

## 6. A/B test: order value  ·  *M3 t-test (numbers)*

- **Files:** `02_AB_Test/Checkout_AB_Test_FULL_12000_users.xlsx`
- **In Samajh:** Same file → compare Version on Order_Value_PKR
- **Built into the data:** Order value is the same for A and B (about PKR 2,600).
- **Samajh says:** Version = B is lower than Version = A: 2,630 vs 2,668 — but it could be luck
- **Notice:** Averages are compared with a Welch t-test; only buyers have a value, so 96% of rows are empty (flagged).

## 7. A/B test: small pilot  ·  *M3 Small samples*

- **Files:** `02_AB_Test/Checkout_AB_Test_PILOT_400_users.xlsx`
- **In Samajh:** Add the PILOT file → compare (defaults)
- **Built into the data:** Same +2 point improvement, only 400 users.
- **Samajh says:** Page_Version = B is higher than Page_Version = A: 10.9% vs 6.3% — but it could be luck
- **Notice:** Too few users to be sure: wide range, “could be luck”, and the users needed.

## 8. Is there a gender pay gap?  ·  *M3 raw gap*

- **Files:** `03_Regression_Salaries/Staff_Salaries.xlsx`
- **In Samajh:** Add the file → compare Gender on Monthly_Base_Pay_PKR
- **Built into the data:** Pay rules ignore gender; men are more often in higher-paid jobs.
- **Samajh says:** Male is higher than Female: 206,742 vs 161,283 — and the gap looks real
- **Notice:** The raw gap is large and “very likely real”…

## 9. …holding job, education and experience the same  ·  *M4 Regression (confounding)*

- **Files:** `03_Regression_Salaries/Staff_Salaries.xlsx`
- **In Samajh:** Ask: what drives Monthly_Base_Pay_PKR → untick Monthly_Tax_PKR
- **Built into the data:** Masters +10%, PhD +20%, Intermediate −8% vs Bachelors; +4% per performance point; +6% per seniority level; gender 0%.
- **Samajh says:** “Job_Title” matters most for “Monthly_Base_Pay_PKR” (together the factors explain 98%)
- **Notice:** Gender drops to “could be noise”: the raw gap came from job mix. Department/Job title overlap is flagged by name.

## 10. Leakage trap: tax  ·  *M4 Information leakage*

- **Files:** `03_Regression_Salaries/Staff_Salaries.xlsx`
- **In Samajh:** Same, but keep every column ticked (the default)
- **Built into the data:** Monthly_Tax_PKR is calculated FROM pay.
- **Samajh says:** Check “Monthly_Tax_PKR” first: it almost perfectly matches “Monthly_Base_Pay_PKR”, which usually means it gives the answer away
- **Notice:** Samajh warns that tax “almost perfectly matches” pay: it's leakage, untick it.

## 11. Leakage trap: recovery amount  ·  *M5 Information leakage*

- **Files:** `04_Classification_Loans/Loan_Applications.xlsx`
- **In Samajh:** Add the file → Ask: “Who is likely to say yes?” (defaults)
- **Built into the data:** Recovery_Amount_PKR is only filled in after a loan defaults.
- **Samajh says:** Too good to be true: almost perfect predictions (AUC 1.00) usually mean a column gives the answer away
- **Notice:** AUC 1.00 → headline “Too good to be true” and a leakage warning.

## 12. Predict loan defaults  ·  *M5 Logistic regression, ROC/AUC, threshold*

- **Files:** `04_Classification_Loans/Loan_Applications.xlsx`
- **In Samajh:** Same → untick Recovery_Amount_PKR
- **Built into the data:** Default risk rises with grade, 60-month term, debt-to-income, late payments, renting, wedding loans; ~17% default.
- **Samajh says:** The model spots “Defaulted = Yes” well above chance (AUC 0.71)
- **Notice:** Realistic AUC ~0.7; confusion matrix, the cautious-vs-catch-more table, and a risk score per loan in the Excel download.

## 13. Do 60-month loans default more?  ·  *M3 Proportions*

- **Files:** `04_Classification_Loans/Loan_Applications.xlsx`
- **In Samajh:** Compare Term_Months on Defaulted
- **Built into the data:** 60-month loans are riskier.
- **Samajh says:** Term_Months = 60 is higher than Term_Months = 36: 22.3% vs 14.6% — and the gap looks real
- **Notice:** About 22% vs 15%, very likely real.

## 14. Predict prepaid churn  ·  *M5 Classification + random forest*

- **Files:** `05_Classification_and_Groups_Telecom_Churn/Sitara_Mobile_Prepaid_Churn.xlsx`
- **In Samajh:** Add the file → Ask: predict (defaults: Churned)
- **Built into the data:** Churn is driven by short tenure (<6 months), >21 days since last recharge, complaints, no wallet, no bundle; ~19% churn.
- **Samajh says:** The model spots “Churned = Yes” well above chance (AUC 0.74)
- **Notice:** Top signals match the truth; random forest compared side by side.

## 15. Customer groups and churn  ·  *M6 Clustering + check column*

- **Files:** `05_Classification_and_Groups_Telecom_Churn/Sitara_Mobile_Prepaid_Churn.xlsx`
- **In Samajh:** Ask: “Are there natural groups?” (defaults; check against Churned)
- **Built into the data:** Subscribers who haven't recharged for 3 weeks churn far more.
- **Samajh says:** 10,000 rows fall into 5 groups, and “Churned” differs a lot between them
- **Notice:** Churned wasn't used to build the groups, yet one group churns ~4× more than another.

## 16. Does the mobile wallet keep customers?  ·  *M3 Proportions*

- **Files:** `05_Classification_and_Groups_Telecom_Churn/Sitara_Mobile_Prepaid_Churn.xlsx`
- **In Samajh:** Compare Uses_Mobile_Wallet on Churned
- **Built into the data:** Wallet users churn less.
- **Samajh says:** Uses_Mobile_Wallet = Yes is lower than Uses_Mobile_Wallet = No: 13.4% vs 22.1% — and the gap looks real
- **Notice:** About 13% vs 22%, very likely real (a link, not proof of cause).

## 17. When the data can't explain a number  ·  *M4 Low R²*

- **Files:** `05_Classification_and_Groups_Telecom_Churn/Sitara_Mobile_Prepaid_Churn.xlsx`
- **In Samajh:** What drives Avg_Monthly_Recharge_PKR?
- **Built into the data:** Recharge is mostly random here; only the Monthly bundle adds ~25%.
- **Samajh says:** Your columns explain little of “Avg_Monthly_Recharge_PKR” (3%): most of what moves it is not in this data
- **Notice:** Headline says the columns explain little; the bundle effect is still found.

## 18. Wholesale customer segments  ·  *M6 Clustering with scaling*

- **Files:** `06_Clustering/Wholesale_Customers_Annual_Spend.xlsx`
- **In Samajh:** Add the file → Find groups → check against Channel
- **Built into the data:** 4 segments: restaurants (fresh+frozen) 180, retail grocers (grocery+household) 160, small households 140, cafés (dairy+bakery) 120.
- **Samajh says:** 600 rows fall into 4 groups, and “Channel” differs a lot between them
- **Notice:** Found with the right sizes and names; Channel lines up with the groups.

## 19. Tea flavour families  ·  *M6 Clustering (shared 0–4 scale)*

- **Files:** `06_Clustering/Tea_Blend_Flavour_Scores.xlsx`
- **In Samajh:** Add the file → Find groups (defaults)
- **Built into the data:** 4 families: strong & malty 30, light & floral 22, spiced 16, smoky 12.
- **Samajh says:** 80 rows fall into 4 groups
- **Notice:** Exact sizes recovered; no rescaling because every score is 0–4 (like the whisky assignment).

## 20. Forecast monthly top-ups vs target  ·  *Forecasting (added)*

- **Files:** `07_Forecasting/Sitara_Mobile_Daily_Topups.xlsx`
- **In Samajh:** Add the file → Ask: forecast → by month, target 2700000000
- **Built into the data:** True next 6 months: PKR 2.64 billion (growth, yearly cycle, salary days, Eid).
- **Samajh says:** About 2.6 billion expected over the next 6 months (+0.8% vs the last 6)
- **Notice:** Forecast ≈ 2.64 billion with a likely range and the chance of reaching 2.7 billion.

## 21. Forecast daily top-ups  ·  *Forecasting limits*

- **Files:** `07_Forecasting/Sitara_Mobile_Daily_Topups.xlsx`
- **In Samajh:** Same → by day
- **Built into the data:** Salary-day spikes (1st–3rd) and Eid don't repeat weekly.
- **Samajh says:** About 369.1 million expected over the next 28 days (−3% vs the last 28)
- **Notice:** Daily is harder (typical error ~15%) than monthly (~3%): pick the period that matches the decision.

## 22. Forecast a year ahead  ·  *Forecasting with yearly season*

- **Files:** `07_Forecasting/Chain_Store_Monthly_Sales.xlsx`
- **In Samajh:** Add the file → forecast, 12 periods ahead
- **Built into the data:** True next 12 months: PKR 1.37 billion; December peak; a Covid dip in 2020.
- **Samajh says:** About 1.3 billion expected over the next 12 months (+7% vs the last 12)
- **Notice:** About 1.33 billion with the true value inside the range.

## 23. Too little history  ·  *Forecasting needs history*

- **Files:** `07_Forecasting/Weekly_Signups_TOO_SHORT.xlsx`
- **In Samajh:** Add the file → look at the forecast card / try it
- **Built into the data:** Only 6 weeks of data.
- **Samajh says:** Not ready: A forecast by week needs at least 8 weeks of history; you have 6 weeks. Add more history.
- **Notice:** Samajh refuses politely: needs at least 8 weeks.

## 24. Messy files: check step  ·  *Cleaning & multi-file*

- **Files:** `08_Messy_Multi_File_Shop/Sales_Jan_2026.csv`, `08_Messy_Multi_File_Shop/Sales_Feb_2026.csv`, `08_Messy_Multi_File_Shop/Sales_Mar_2026.csv`, `08_Messy_Multi_File_Shop/Shop_Master_Data.xlsx`, `08_Messy_Multi_File_Shop/Returns_Q1_2026.csv`, `08_Messy_Multi_File_Shop/Sales_Apr_2026_NO_HEADER.csv`
- **In Samajh:** Choose the whole 08 folder → Check data
- **Built into the data:** 3 monthly sales files (one with different column spellings, one with “PKR 1,250” text and a 9,999,999 typo, 40 repeats), customers+stores in one Excel, returns with ambiguous dates, a file without headers.
- **Samajh says:** 40 rows are exact repeats of another row. They may be mistakes or real repeat purchases. | “Amount” has 12 extreme values far from the rest (the most extreme is 9,999,999; a typical value is 2,430). Typing mistakes like this can swing averages and forecasts. | “Age” is empty for 120 rows (8%). Those rows are left out of any question that uses it. | Dates in “Return_Date” could be day-first or month-first (e.g. 10/02/2026). We read them as day/month. Is that right? | Sales_Apr_2026_NO_HEADER.csv: the first row looks like data, not column names, so this file was skipped. Add a header row (column names) and add the file again.
- **Notice:** Combines the 3 months, turns text into numbers, asks day-or-month for returns, skips the no-header file, offers to link Sales↔Customers↔Stores.

## 25. Messy files: before cleaning  ·  *Why cleaning matters*

- **Files:** `08_Messy_Multi_File_Shop/Sales_Jan_2026.csv`, `08_Messy_Multi_File_Shop/Sales_Feb_2026.csv`, `08_Messy_Multi_File_Shop/Sales_Mar_2026.csv`, `08_Messy_Multi_File_Shop/Shop_Master_Data.xlsx`, `08_Messy_Multi_File_Shop/Returns_Q1_2026.csv`
- **In Samajh:** Use both links, keep repeats and extreme values → compare Loyalty_Member on Amount
- **Built into the data:** Loyalty members really spend +20%.
- **Samajh says:** Loyalty_Member = Yes is lower than Loyalty_Member = No: 3,243 vs 3,606 — but it could be luck
- **Notice:** With the 9,999,999 typo still in, the answer is wrong or “could be luck”.

## 26. Messy files: after cleaning  ·  *Why cleaning matters*

- **Files:** `08_Messy_Multi_File_Shop/Sales_Jan_2026.csv`, `08_Messy_Multi_File_Shop/Sales_Feb_2026.csv`, `08_Messy_Multi_File_Shop/Sales_Mar_2026.csv`, `08_Messy_Multi_File_Shop/Shop_Master_Data.xlsx`, `08_Messy_Multi_File_Shop/Returns_Q1_2026.csv`
- **In Samajh:** Remove the 40 repeats and the extreme Amount rows → same comparison
- **Built into the data:** Loyalty members really spend +20%.
- **Samajh says:** Loyalty_Member = Yes is higher than Loyalty_Member = No: 3,222 vs 2,670 — and the gap looks real
- **Notice:** Now it shows about +20%, very likely real.

## 27. Messy files: forecast daily sales  ·  *Forecast after cleaning*

- **Files:** `08_Messy_Multi_File_Shop/Sales_Jan_2026.csv`, `08_Messy_Multi_File_Shop/Sales_Feb_2026.csv`, `08_Messy_Multi_File_Shop/Sales_Mar_2026.csv`, `08_Messy_Multi_File_Shop/Shop_Master_Data.xlsx`, `08_Messy_Multi_File_Shop/Returns_Q1_2026.csv`
- **In Samajh:** After cleaning → forecast by day
- **Built into the data:** About 190 sales a day averaging ~PKR 2,900 (≈ PKR 15–16 million per 28 days); weekends +15%.
- **Samajh says:** About 15.4 million expected over the next 28 days (−2% vs the last 28)
- **Notice:** Weekly pattern found; typical error under 10%.
