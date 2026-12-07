"""Automatic, explainable data cleaning.

Every function here returns the cleaned data *and* a list of plain-English
steps, so the user (and the exported Python script) can see exactly what
changed. Nothing is ever deleted silently.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

NUM_JUNK = re.compile(r"(?i)\b(pkr|rs\.?|usd|eur|gbp|inr)\b|[$€£₹,\s]")
NUM_PATTERN = re.compile(r"^[-+]?\(?\d+(\.\d+)?\)?%?$")
SLASH_DATE = re.compile(r"^\s*(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{2,4})")


@dataclass
class Step:
    """One cleaning action, written for humans and for the Python export."""

    table: str
    text: str            # plain-English description
    code: str = ""       # equivalent pandas line(s), using `df`
    kind: str = "done"   # done | question | warning
    action: dict = field(default_factory=dict)  # what the UI can ask to do next

    def to_dict(self):
        return {"table": self.table, "text": self.text, "code": self.code,
                "kind": self.kind, "action": self.action}


def canonical(name: str) -> str:
    """Lower-case letters and digits only: 'Customer ID ' -> 'customerid'."""
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def tidy_headers(df: pd.DataFrame, table: str) -> tuple[pd.DataFrame, list[Step]]:
    steps = []
    new_cols, seen = [], {}
    for i, c in enumerate(df.columns):
        name = re.sub(r"\s+", " ", str(c).replace("﻿", "")).strip()
        if not name or name.lower().startswith("unnamed:"):
            name = f"column_{i + 1}"
        base, n = name, 1
        while name in seen:
            n += 1
            name = f"{base}_{n}"
        seen[name] = True
        new_cols.append(name)
    if list(map(str, df.columns)) != new_cols:
        steps.append(Step(table, "Tidied column names (removed extra spaces and hidden characters).",
                          f"df.columns = {new_cols!r}"))
    df = df.copy()
    df.columns = new_cols
    return df, steps


def _to_number(s: pd.Series) -> pd.Series:
    t = s.astype("string").str.strip()
    neg = t.str.match(r"^\(.*\)$", na=False)
    t = t.str.replace(NUM_JUNK, "", regex=True).str.replace(r"[()]", "", regex=True)
    pct = t.str.endswith("%", na=False)
    t = t.str.rstrip("%")
    out = pd.to_numeric(t, errors="coerce")
    out = out.where(~neg, -out)
    if pct.mean() > 0.9:
        out = out / 100
    return out


def _date_order(values: pd.Series) -> str | None:
    """'dayfirst', 'monthfirst', 'ambiguous' or None if not slash-style dates."""
    m = values.astype("string").str.extract(SLASH_DATE)
    m = m.dropna()
    if len(m) == 0:
        return None
    a = pd.to_numeric(m[0]); b = pd.to_numeric(m[1])
    if (a > 12).any():
        return "dayfirst"
    if (b > 12).any():
        return "monthfirst"
    return "ambiguous"


def convert_types(df: pd.DataFrame, table: str, date_order: dict | None = None
                  ) -> tuple[pd.DataFrame, list[Step]]:
    """Trim text, turn number-looking text into numbers and date-looking text into dates."""
    date_order = date_order or {}
    steps: list[Step] = []
    df = df.copy()
    for col in df.columns:
        s = df[col]
        if pd.api.types.is_numeric_dtype(s) or pd.api.types.is_datetime64_any_dtype(s):
            continue
        if not (pd.api.types.is_string_dtype(s) or s.dtype == object):
            continue
        st = s.astype("string")
        stripped = st.str.strip()
        if (stripped != st).fillna(False).any():
            df[col] = stripped
            steps.append(Step(table, f"Removed extra spaces in “{col}”.",
                              f"df[{col!r}] = df[{col!r}].astype('string').str.strip()"))
        st = stripped.replace("", pd.NA)
        nonnull = st.dropna()
        if len(nonnull) == 0:
            continue
        sample = nonnull.sample(min(len(nonnull), 5000), random_state=0)

        # numbers stored as text
        num = _to_number(sample)
        letters = sample.str.replace(NUM_JUNK, "", regex=True).str.contains(r"[A-Za-z]", regex=True).mean()
        if num.notna().mean() >= 0.95 and letters <= 0.05:
            full = _to_number(st)
            if full.notna().sum() >= 0.95 * st.notna().sum():
                df[col] = full
                if sample.str.contains(r"[,$€£₹%]|PKR|Rs", regex=True).any():  # only mention it when text was really changed
                    steps.append(Step(table, f"“{col}” had numbers saved as text (like “1,250”); they now count as numbers.",
                                      f"df[{col!r}] = pd.to_numeric(df[{col!r}].astype(str).str.replace(r'[^0-9.\\-]', '', regex=True), errors='coerce')"))
                continue

        # dates stored as text
        if sample.str.contains(r"\d", regex=True).mean() > 0.9 and sample.str.len().median() <= 30:
            order = date_order.get(col) or _date_order(sample)
            dayfirst = order in ("dayfirst", "ambiguous", None)
            if order == "monthfirst":
                dayfirst = False
            try:
                parsed = pd.to_datetime(st, errors="coerce", dayfirst=dayfirst, format="mixed")
            except (ValueError, TypeError):
                parsed = pd.Series(pd.NaT, index=st.index)
            if parsed.notna().sum() >= 0.9 * st.notna().sum() and parsed.notna().sum() > 0:
                df[col] = parsed
                if order == "ambiguous" and col not in date_order:
                    ex = sample.iloc[0]
                    steps.append(Step(table,
                                      f"Dates in “{col}” could be day-first or month-first (e.g. {ex}). "
                                      "We read them as day/month. Is that right?",
                                      f"df[{col!r}] = pd.to_datetime(df[{col!r}], dayfirst=True, format='mixed')",
                                      kind="question",
                                      action={"type": "date_order", "column": col,
                                              "options": ["dayfirst", "monthfirst"]}))
                else:
                    steps.append(Step(table, f"Turned “{col}” into proper dates.",
                                      f"df[{col!r}] = pd.to_datetime(df[{col!r}], dayfirst={dayfirst}, format='mixed')"))
                continue
    return df, steps


def find_issues(df: pd.DataFrame, table: str) -> list[Step]:
    """Things a human should decide: duplicates, gaps, outliers."""
    steps: list[Step] = []
    n = len(df)
    if n == 0:
        return steps
    dup = int(df.duplicated().sum())
    if dup:
        steps.append(Step(table, f"{dup:,} rows are exact repeats of another row. They may be mistakes or real repeat purchases.",
                          "df = df.drop_duplicates()", kind="warning",
                          action={"type": "remove_duplicates", "count": dup}))
    for col in df.columns:
        miss = int(df[col].isna().sum())
        if miss and miss / n >= 0.02:
            steps.append(Step(table, f"“{col}” is empty for {miss:,} rows ({miss / n:.0%}). Those rows are left out of any question that uses it.",
                              "", kind="warning", action={"type": "missing", "column": col, "count": miss}))
    for col in df.select_dtypes("number").columns:
        s = df[col].dropna()
        if s.nunique() < 10:
            continue
        q1, q3 = s.quantile([0.25, 0.75])
        iqr = q3 - q1
        if iqr <= 0:
            continue
        mask = (s > q3 + 6 * iqr) | (s < q1 - 6 * iqr)
        far = int(mask.sum())
        if far and far / len(s) < 0.01:
            biggest = s[mask].abs().max()
            steps.append(Step(table, f"“{col}” has {far:,} extreme value{'s' if far > 1 else ''} far from the rest "
                                     f"(the most extreme is {biggest:,.0f}; a typical value is {s.median():,.0f}). "
                                     "Typing mistakes like this can swing averages and forecasts.",
                              "", kind="warning", action={"type": "outliers", "column": col, "count": far}))
    return steps


def column_role(s: pd.Series, name: str = "") -> str:
    """number | yesno | category | date | id | text"""
    nn = s.dropna()
    lname = canonical(name)
    if pd.api.types.is_datetime64_any_dtype(s):
        return "date"
    if lname == "sourcefile":
        return "source"
    if len(nn) == 0:
        return "text"
    uniq = nn.nunique()
    if uniq == 2:
        return "yesno"
    if pd.api.types.is_bool_dtype(s):
        return "yesno"
    idish = lname.endswith("id") or lname in ("index", "rowid", "rank") or lname.endswith("code") or lname.endswith("no")
    if pd.api.types.is_numeric_dtype(s):
        if idish and uniq > 0.9 * len(nn):
            return "id"
        if lname in ("index", "rowid"):
            return "id"
        return "number"
    if idish and uniq > 20:
        return "id"
    if uniq <= max(15, int(0.02 * len(nn))) and uniq <= 50:
        return "category"
    avg_len = nn.astype("string").str.len().mean()
    if uniq > 0.9 * len(nn) and avg_len < 25:
        return "id"
    return "text"


def extreme_mask(s: "pd.Series") -> "pd.Series":
    """Rows whose value is very far from the rest (6 x the middle spread beyond the quartiles)."""
    v = pd.to_numeric(s, errors="coerce")
    q1, q3 = v.quantile([0.25, 0.75])
    iqr = q3 - q1
    return ((v > q3 + 6 * iqr) | (v < q1 - 6 * iqr)).fillna(False)
