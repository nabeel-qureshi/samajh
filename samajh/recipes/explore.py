"""EXPLORE: What does my data look like?  (Course modules 1–2)"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import charts as ch
from ..narrate import join, num, pct, strength
from .base import CODE_HEADER, Result, cols_by_role, table

ID = "explore"
TAG = "EXPLORE"
QUESTION = "What does my data look like?"
GETS = "Charts of every column, typical values, and which things move together."


def fields(profile):
    return []


def check(profile):
    if profile["rows"] == 0:
        return False, "This table is empty."
    return True, "Works with any table."


def run(df: pd.DataFrame, params: dict, profile: dict, view_code: str) -> Result:
    nums = [c for c in cols_by_role(profile, "number")]
    cats = cols_by_role(profile, "category", "yesno")
    dates = cols_by_role(profile, "date")
    n = len(df)
    charts, tables, facts = [], [], []

    # --- numbers
    rows = []
    skewed = []
    for c in nums:
        s = pd.to_numeric(df[c], errors="coerce").dropna()
        if s.empty:
            continue
        mean, med = s.mean(), s.median()
        rows.append([c, mean, med, s.min(), s.max(), int(df[c].isna().sum())])
        if med != 0 and mean > 1.5 * med and s.min() >= 0:
            skewed.append(c)
    if rows:
        tables.append(table("Number columns at a glance",
                            ["Column", "Average", "Middle value (median)", "Smallest", "Largest", "Empty"], rows,
                            "When the average is much bigger than the middle value, a few very large values are pulling it up."))
    show = nums[:6]
    if show:
        cols_n = 3 if len(show) > 2 else len(show)
        rows_n = int(np.ceil(len(show) / cols_n))
        f, axes = ch.plt.subplots(rows_n, cols_n, figsize=(3.2 * cols_n, 2.5 * rows_n), squeeze=False)
        for ax, c in zip(axes.flat, show):
            s = pd.to_numeric(df[c], errors="coerce").dropna()
            ax.hist(s, bins=30, color=ch.TEAL, edgecolor="white", linewidth=0.4)
            ax.set_title(ch.short(c, 26), fontsize=10)
            ax.tick_params(labelsize=8)
        for ax in list(axes.flat)[len(show):]:
            ax.set_visible(False)
        charts.append(ch.to_chart(f, "How the numbers are spread",
                                  "Histograms of " + join(show),
                                  "Tall bars show the most common values. A long tail to the right means a few very large values."))

    # --- categories
    for c in cats[:4]:
        vc = df[c].astype("string").value_counts(dropna=True).head(10)
        if vc.empty:
            continue
        charts.append(ch.hbar(list(vc.index), list(vc.values), f"Most common values of “{c}”", "Rows",
                              alt=f"Bar chart of the most common values of {c}"))
        top_share = vc.iloc[0] / df[c].notna().sum()
        if top_share > 0.6:
            facts.append(f"most rows ({pct(top_share)}) have “{c}” = {vc.index[0]}")

    # --- relationships
    pairs = []
    if len(nums) >= 2:
        corr = df[nums].apply(pd.to_numeric, errors="coerce").corr()
        for i, a in enumerate(nums):
            for b in nums[i + 1:]:
                r = corr.loc[a, b]
                if pd.notna(r):
                    pairs.append((abs(r), r, a, b))
        pairs.sort(reverse=True)
        if len(nums) >= 3:
            k = min(len(nums), 12)
            cm = corr.iloc[:k, :k]
            f, ax = ch.fig(0.55 * k + 2.6, 0.5 * k + 1.8)
            im = ax.imshow(cm.values, cmap="BrBG", vmin=-1, vmax=1)
            ax.set_xticks(range(k), [ch.short(c, 14) for c in cm.columns], rotation=45, ha="right", fontsize=8)
            ax.set_yticks(range(k), [ch.short(c, 18) for c in cm.index], fontsize=8)
            ax.grid(False)
            for i in range(k):
                for j in range(k):
                    v = cm.values[i, j]
                    if not np.isnan(v):
                        ax.text(j, i, f"{v:.1f}", ha="center", va="center", fontsize=7,
                                color="white" if abs(v) > 0.6 else ch.INK)
            f.colorbar(im, ax=ax, shrink=0.8)
            charts.append(ch.to_chart(f, "Which numbers move together",
                                      "Correlation heatmap of number columns",
                                      "1 = always rise together, −1 = one rises as the other falls, 0 = no link."))

    # --- over time
    if dates and nums:
        d = dates[0]
        value = next((c for c in nums if any(w in c.lower() for w in ("amount", "sales", "revenue", "value", "recharge", "price", "total"))), nums[0])
        span = (df[d].max() - df[d].min()).days if df[d].notna().any() else 0
        freq, word = ("MS", "month") if span > 120 else ("W-MON", "week") if span > 28 else ("D", "day")
        ts = df.groupby(pd.Grouper(key=d, freq=freq))[value].sum(min_count=1).dropna()
        if len(ts) >= 3:
            f, ax = ch.fig(6.4, 3.0)
            ax.plot(ts.index, ts.values, color=ch.TEAL, lw=2, marker="o", ms=3)
            ax.set_ylabel(f"Total {value}")
            ch.date_axis(ax)
            ch.money_axis(ax)
            charts.append(ch.to_chart(f, f"Total “{value}” per {word}", f"Line chart of {value} over time"))

    # --- words
    missing = [(int(df[c].isna().sum()), c) for c in df.columns]
    missing.sort(reverse=True)
    sentences = [f"Your table has {n:,} rows and {df.shape[1]} columns: {len(nums)} with numbers, "
                 f"{len(cats)} with categories{', ' + str(len(dates)) + ' with dates' if dates else ''}."]
    if pairs and pairs[0][0] >= 0.3:
        r, raw, a, b = pairs[0]
        direction = "rise together" if raw > 0 else "move in opposite directions"
        sentences.append(f"“{a}” and “{b}” {strength(raw)} {direction} (correlation {raw:.2f}).")
    if skewed:
        sentences.append(f"In {join(['“' + s + '”' for s in skewed[:3]])}, a few very large values pull the average well above the typical value, so the middle value (median) is the better summary.")
    if facts:
        sentences.append(facts[0][0].upper() + facts[0][1:] + ".")
    if missing and missing[0][0] > 0:
        sentences.append(f"The column with the most gaps is “{missing[0][1]}” ({missing[0][0]:,} empty).")

    code = CODE_HEADER + view_code + "\n" + '''
print(df.shape)
print(df.describe(include="all").T)
print(df.select_dtypes("number").corr().round(2))
'''
    return Result(
        recipe=ID, tag=TAG,
        headline=f"{n:,} rows, {df.shape[1]} columns: here is what stands out",
        summary=" ".join(sentences),
        todo="Use this to spot surprises before asking a bigger question: odd values, big gaps, or two columns that move together.",
        limits="Two things moving together does not mean one causes the other.",
        learn=[{"title": "Look before you leap", "text": "Every analysis starts with a quick look: how many rows, what each column holds, and whether anything looks odd."},
               {"title": "Average vs middle value", "text": "The average can be pulled up by a few huge values. The middle value (median) is what a typical row looks like."},
               {"title": "Correlation", "text": "A number from −1 to 1 showing how closely two columns move together. Near 0 means no link."}],
        charts=charts, tables=tables, code=code,
        metrics={"rows": n, "columns": int(df.shape[1])},
        shareable={"rows": n, "columns": list(map(str, df.columns)),
                   "top_correlations": [(a, b, round(float(r), 2)) for _, r, a, b in pairs[:5]]},
    )
