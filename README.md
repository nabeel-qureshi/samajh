# Samajh

**Ask your spreadsheet a question. Get a plain-English answer.**

Samajh (Urdu for *understanding*) is a free, open-source analytics tool for beginners.
Drop in your CSV or Excel files, pick a question, and get charts with a clear explanation:
what it means, what you could do, and what the result *can't* tell you.

- **Runs on your computer.** Your files are never uploaded. No account, no AI service, no tracking.
- **No statistics needed.** Every result has an “Explain like I’m new” switch.
- **Shows its working.** Every result comes with the Python steps that re-run it, so anyone can check.

> Version 0.1, an early release. Feedback is very welcome: tell me where it confused you.

📘 **New here? Read the [User Guide](docs/USER_GUIDE.md)**: from download to your first answer, step by step with screenshots
(also as a [PDF](https://github.com/nabeel-qureshi/samajh/releases/latest)).

---

## Download and start (Windows, nothing to install)

1. Go to **[Releases](https://github.com/nabeel-qureshi/samajh/releases/latest)** and download **`Samajh_Tester_v0.1_Windows.zip`** (about 120 MB, Python included).
2. Right-click the zip → **Extract All**. Wait until extracting finishes (about 7,000 small files).
3. Open the `Samajh_Tester` folder and double-click **`Start Samajh.bat`**. Your browser opens Samajh.
   If Windows says “Windows protected your PC”, click **More info → Run anyway** (normal for new free tools).

No data to hand? Use the practice files inside `app\practice_data` (or `Samajh_Test_Data.xlsx` from the same release).

### If you already have Python 3.10+

Download this repository (green **Code** button → **Download ZIP**), then double-click **`run_samajh.bat`**
(first run installs the libraries). Or from a terminal:

```bash
pip install -r requirements.txt
python -m samajh
```

## What it does

### 1. Add data
One file or a whole folder: **CSV, TXT or Excel** (every sheet becomes a table). Drop them in, choose them,
or **type a folder path** (e.g. `D:\Data\Sales`): files are then read straight from disk, which is faster for big files.
- Monthly files with the same columns are **combined** into one table, with a `source_file` column.
- Files that share a column (like `Customer_ID`, or `Store_Code` ↔ `Code`) can be **linked**, after it shows you how many rows match.

### 2. Check and clean
Samajh fixes what is safe and asks about the rest. Nothing is dropped silently.

| Automatic | Asks you first |
|---|---|
| Numbers saved as text (`"1,250"`, `"PKR 500"`) | Exact repeat rows: remove or keep? |
| Text dates → real dates | Dates like `03/02/2026`: day-first or month-first? |
| Extra spaces, hidden characters in headers | Columns with many empty values |
| Same column spelled differently across files | Extreme values that may be typing mistakes: remove or keep? |
| The same file added twice is ignored | A file without column names is skipped, with a note |

Download any cleaned table as a CSV. Your original files are never changed.

### 3. Ask a question

| Question | Methods (in plain words) |
|---|---|
| **What does my data look like?** | Summaries, distributions, most common values, correlations, trend over time |
| **Are there natural groups?** | K-means clustering, scaling, elbow method with automatic pick, group profiles, check against a column not used |
| **What makes a number go up or down?** | Linear regression (least squares), the regression table in sentences, R² on new data (over-fitting check), log / one-hot features, leakage warning |
| **Who is likely to say yes / leave / default?** | Logistic regression, threshold choice, confusion matrix, precision & recall, ROC / AUC, train/test split, class balancing, random-forest comparison, risk score per row |
| **Did the change really make a difference?** | A/B test: confidence intervals, two-proportion z-test or Welch t-test, p-value in words, sample size needed |
| **What will the next periods look like?** | Holt-Winters forecast (trend + repeating pattern), likely range, back-test accuracy, chance of hitting a target |

### 4. Results
Plain-English summary · what you could do · what this can’t tell you · charts · tables ·
**Save report** (HTML, print to PDF) · **Excel with results** (e.g. each row’s group or risk score) · **Python steps** (script + clean data).

## Practice data (try every feature)

`practice_data/` holds 17 invented files (fictional people, shops and a fictional mobile operator) built from
known rules, so every question has a right answer. **`practice_data/PRACTICE_GUIDE.xlsx`** lists 27 cases:
which files to add, what to click, what is built into the data, and what Samajh should say.

| Folder | Try |
|---|---|
| `01_Explore_and_Regression_Property` | exploring, regression with percent effects, raw vs fair comparison |
| `02_AB_Test` | A/B tests on clicks, purchases, order value, a small pilot, sample size |
| `03_Regression_Salaries` | the “gender pay gap” that disappears once job is held the same; a leakage trap |
| `04_Classification_Loans` | predicting defaults, ROC/AUC, thresholds; a leakage trap |
| `05_Classification_and_Groups_Telecom_Churn` | churn prediction, customer groups checked against churn |
| `06_Clustering` | wholesale customer segments (needs rescaling), tea flavour families (doesn't) |
| `07_Forecasting` | daily and monthly forecasts, a target, and a file that is too short |
| `08_Messy_Multi_File_Shop` | combining monthly files, text numbers, a typo, repeats, ambiguous dates, a file without headers, linking 4 tables |

Rebuild them any time: `python tools/make_practice_data.py` then `python tools/build_practice_guide.py`.

## Checked against known results

The test suite re-creates results from public teaching datasets:

| Dataset | Samajh finds |
|---|---|
| Whisky flavours (86 distilleries) | 4 flavour families of 36 / 29 / 15 / 6 |
| Bank customers (10,000) | 4 groups; leave rate ranges from 12% to 37%; churn model AUC 0.77 (random forest 0.87) |
| Website A/B test (10,000 users) | Version B clicks 16.6% vs A 14.0%, p < 0.001 |
| Salaries (1,000 staff) | Job title, seniority, age, etc. explain 84% of pay |

Plus every practice case above (exact tea families, property effects within a few points, the vanishing pay gap,
leakage alarms, forecasts within 3% of the true value, and the messy-file clean-up).

```bash
pip install pytest
SAMAJH_DATA=path/to/datasets python -m pytest tests -q
```

## Privacy and safety

- Samajh listens only on `127.0.0.1` (this computer) and requires a secret key created at each launch, so other websites can't reach it.
- Files are read into memory and a temporary folder that is removed when you start over.
- No telemetry, no update checks, no network calls.
- Results are **exploratory**: they show patterns and links, not proof of cause. Clusters and forecasts involve judgement calls.

## Limits in v0.1

- Data is held in memory: comfortable up to about a million rows on a normal laptop.
- Explanations come from built-in templates. Optional AI write-ups (a local model, or your own AI account receiving summaries only) are planned, behind a “check before sending” screen.
- Windows installer (`.exe`) is planned; for now Python is required.

## Project layout

```
samajh/
  workspace.py   files → clean, linked tables
  cleaning.py    explainable cleaning steps
  recipes/       one file per question (explore, groups, drivers, predict, compare, forecast)
  server.py      local web app (127.0.0.1 only)
  static/        the page you see
tests/           checks against known results
tools/           build the practice data and its answer key
practice_data/   invented example files + PRACTICE_GUIDE.xlsx
```

Each recipe is a plain Python module with `fields()`, `check()` and `run()`, so the same engine can be reused in other tools or called by an offline agent.

## Licence

MIT. Free to use, change and share. Built by Nabeel Qureshi.
