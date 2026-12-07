# Samajh User Guide

**From download to your first answer in about 10 minutes. No statistics or coding needed.**

Samajh (Urdu for *understanding*) reads your CSV and Excel files, answers plain-English questions about them,
and explains each answer in simple words. It runs entirely on your own computer: your files are never uploaded,
and no AI service ever sees your data.

**Contents**

1. [Download and start](#1-download-and-start)
2. [Add your data](#2-add-your-data)
3. [Check and clean](#3-check-and-clean)
4. [Ask a question](#4-ask-a-question)
5. [Read the answer](#5-read-the-answer)
6. [Save and share](#6-save-and-share)
7. [Practice with ready-made data](#7-practice-with-ready-made-data)
8. [If something goes wrong](#8-if-something-goes-wrong)

---

## 1. Download and start

**You need:** a Windows 10 or 11 computer. Nothing else: Python and everything Samajh uses are inside the download.

1. Go to **[the download page](https://github.com/nabeel-qureshi/samajh/releases/latest)** and click
   **`Samajh_Tester_v0.1_Windows.zip`** (about 120 MB).
2. Find the zip in your **Downloads** folder, right-click it, and choose **Extract All → Extract**.
   **Wait until the progress window closes.** The zip holds about 7,000 small files, so this takes a minute or two.
3. Open the new **`Samajh_Tester`** folder and double-click **`Start Samajh.bat`**.
4. If Windows shows **"Windows protected your PC"**, click **More info → Run anyway**.
   This appears for most new free tools that aren't sold through a store.
5. A black window opens, and a few seconds later your browser opens Samajh.

![Samajh start screen](guide/01_start.png)

> **Keep the black window open** while you work. It is Samajh running on your computer.
> When you're finished, close it to stop Samajh.
>
> The address in your browser starts with `127.0.0.1`, which means "this computer". Samajh is not a website.

---

## 2. Add your data

Samajh reads **CSV, TXT and Excel** files. There are three ways to add them:

| Way | Best for |
|---|---|
| **Drag files** onto the big box | One or a few files |
| **Choose files** or **Choose a folder** | Picking files without dragging |
| **Paste a folder path** in "Or open a folder on this computer" | Big files (faster: nothing is copied). In File Explorer, right-click a folder → **Copy as path** |

What Samajh does with your files:

- **Every Excel sheet becomes its own table.**
- **Files with the same columns are combined.** For example, `Sales_Jan`, `Sales_Feb` and `Sales_Mar` become one *Sales* table, with a `source_file` column showing which file each row came from.
- **Files that share a column can be linked**, such as a sales file and a customer file that both have `Customer_ID`. You decide in the next step.
- **The same file added twice is ignored.**

> Your original files are **never changed**. Samajh works on a copy in memory.

---

## 3. Check and clean

Next, Samajh shows what it found: how many files became how many tables, and the rows, columns and date range of each.

![Check data screen](guide/02_check.png)

**Red box:** a file that couldn't be used, with the reason. A common one is a file with no column names in its first row. Add a header row and add the file again.

Further down are two panels:

![Linking tables and decisions](guide/03_decisions.png)

### How your tables connect (left)

Samajh suggests links between tables that share a column, and tells you how many rows match.
Click **Use this link** if you want to ask questions that combine the tables, for example *"which store type sells most?"*
when sales and store details are in different files. You can skip this and use one table at a time.

### Needs your decision (right)

Samajh fixes what is safe automatically (numbers saved as text, extra spaces, text dates) and **asks you** about the rest:

| You'll see | What it means | What to choose |
|---|---|---|
| **Dates could be day-first or month-first** | `10/02/2026` could be 10 Feb or 2 Oct | How dates are written in your country. In Pakistan and the UK that's usually **day first** |
| **Rows are exact repeats** | The same row appears twice | **Remove** if they are copy-paste mistakes; **Keep** if repeats are real (e.g. the same customer buying twice) |
| **Extreme values** | A value far from the rest, e.g. `9,999,999` when most are around `2,430` | **Remove** if it is clearly a typing mistake; **Keep** if it's real (e.g. a genuinely huge order) |
| **A column is empty for some rows** | Missing values | **That's fine**: those rows are just left out of questions that use that column |

Open **"What we changed automatically"** to see every fix Samajh made. Nothing is ever dropped silently.
Each table has a **Download clean CSV** button if you want the tidied data for Excel.

When you're happy, click **Continue to questions**.

---

## 4. Ask a question

![The six questions](guide/04_ask.png)

Pick the question closest to yours. Each card says **Ready**, or **Not ready yet** with the reason
(for example, a forecast needs a date column).

| Question | Use it when you want to… | Example |
|---|---|---|
| **What does my data look like?** | Get a first overview before anything else | "What's in this file? Any odd values?" |
| **Are there natural groups in my data?** | Split customers or products into types | "What kinds of customers do we have?" |
| **What makes a number go up or down?** | Find what drives a number, and by how much | "What drives salary?" "Why do some houses cost more?" |
| **Who is likely to say yes (or leave, default, buy)?** | Predict a yes/no outcome and score every row | "Which customers are likely to leave?" |
| **Did the change really make a difference?** | Check an A/B test or compare two groups | "Did the new checkout page really sell more?" |
| **What will the next few weeks or months look like?** | Forecast a number over time | "What will sales be next quarter? Will we hit target?" |

If you added several tables, choose the table at the top of the page first.
Linked tables appear as *Table A + Table B (linked)*.

### Set up the question

After you click a card, a short set-up box opens. **The defaults are usually right**, so you can just press **Work it out**.

![Setting up a prediction](guide/05_setup.png)

Things you might change:

- **What do you want to predict / explain?** Samajh picks the most likely column; change it if needed.
- **Using:** the columns Samajh may use as factors. **Untick anything you would only know *after* the outcome.**
  For example, when predicting loan default, untick "Days late on payment". Otherwise the result looks perfect but is useless.
  Samajh warns you if a result looks too good to be true.
- **Let Samajh choose:** options marked this way are safe to leave alone.
- **Forecast target (optional):** type a number, e.g. a sales target, and Samajh tells you the chance of reaching it.

---

## 5. Read the answer

![A prediction result](guide/06_result.png)

Every result has the same parts, from top to bottom:

1. **The headline:** the answer in one sentence.
2. **Explain like I'm new** (switch at the top right): turn it on for a three-step explanation of how the method works.
3. **Notes** (coloured boxes): anything you should know, e.g. "this outcome is rare, so we adjusted for it".
4. **In plain words:** the full answer with the numbers explained.
5. **What you could do:** a practical next step.
6. **What this can't tell you:** the honest limits. Read it before acting on a result.
7. **Charts and tables:** the evidence, each with a short note on how to read it.

A forecast looks like this:

![A forecast result](guide/09_forecast.png)

![Forecast chart with likely range](guide/10_forecast_chart.png)

The shaded band is the **likely range**. Plan with the range, not just the single line.

### Words you'll see

| Word | Plain meaning |
|---|---|
| **Could be luck / looks real** | Whether a difference is big enough, with enough data, to trust (statisticians say *p-value*) |
| **Likely range** | Where the true value probably lies, 95 times out of 100 |
| **AUC** | How well a prediction ranks people: 0.5 = coin toss, 0.7–0.8 = useful, 0.9+ = excellent (or suspicious, so check for leakage) |
| **Explains X%** | How much of the ups and downs in a number the factors account for |
| **Off by X% (back-test)** | How wrong the forecast was when tested on recent months it hadn't seen |

---

## 6. Save and share

At the bottom of every result:

![Saving results](guide/08_next.png)

| Button | You get |
|---|---|
| **Save report** | An HTML page with the full result and charts. Open it in any browser; use **Print → Save as PDF** for a PDF |
| **Excel with results** | Your data plus the result for each row, e.g. each customer's group or risk score |
| **Python steps** | A script and the cleaned data that re-run this exact analysis, so anyone can check the work |
| **Ask another question** | Back to the question cards, with the same data |
| **Add more data** | Add more files; they join what's already loaded |

The **"What left your computer"** box at the bottom always says **Nothing**, because nothing did.

---

## 7. Practice with ready-made data

No data to hand? The download includes invented practice files built with known answers, so you can see each question work:

- **Inside the app folder:** `Samajh_Tester\app\practice_data\`, plus **`PRACTICE_GUIDE.xlsx`** listing 27 exercises: which file to add, what to click, and what Samajh should say.
- **Or download `Samajh_Test_Data.xlsx`** from the [download page](https://github.com/nabeel-qureshi/samajh/releases/latest). Each sheet is a different exercise.

Good ones to start with:

| Try | File | Question |
|---|---|---|
| A first look | `01_.../Islamabad_Property_Listings.xlsx` | What does my data look like? |
| A/B test | `02_.../Checkout_AB_Test_FULL_12000_users.xlsx` | Did the change really make a difference? |
| Who will leave | `05_.../Sitara_Mobile_Prepaid_Churn.xlsx` | Who is likely to say yes? |
| Customer groups | `06_.../Wholesale_Customers_Annual_Spend.xlsx` | Are there natural groups? |
| Forecast | `07_.../Chain_Store_Monthly_Sales.xlsx` | What will the next few months look like? |
| Messy files | the whole `08_Messy_Multi_File_Shop` folder | Watch the clean-up and linking |

---

## 8. If something goes wrong

| Problem | Fix |
|---|---|
| **"not fully unzipped yet"**, or the black window closes at once | The zip wasn't completely extracted. Delete the folder, **Extract All** again, and wait for it to finish |
| **"Windows protected your PC"** | Click **More info → Run anyway** |
| **The browser didn't open** | Copy the link shown in the black window (starts with `http://127.0.0.1`) into your browser |
| **The page stops responding** | Check that the black window is still open. If you closed it, double-click `Start Samajh.bat` again |
| **A file was skipped** | Read the red box. Usually the first row isn't column names, or the file isn't CSV/Excel |
| **A question says "Not ready yet"** | Read the reason on the card, e.g. forecasts need a date column; predictions need a yes/no column |
| **"Too good to be true" warning** | A factor probably gives away the answer (it's only known *after* the outcome). Untick it and run again |
| **Very large files are slow** | Use "Open a folder on this computer" with a path instead of dragging. Comfortable up to about a million rows |
| **Antivirus blocks it** | Allow `Start Samajh.bat` / the `Samajh_Tester` folder. Samajh makes no internet connections |

**Still stuck, or something confusing?** Please [open an issue on GitHub](https://github.com/nabeel-qureshi/samajh/issues)
and describe what you clicked and what you saw. A screenshot helps. Feedback on what confused you is the most useful thing you can send.

---

*Samajh is free and open source (MIT licence). Results are exploratory: they show patterns and links, not proof of cause.*
