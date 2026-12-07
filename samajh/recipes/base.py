"""Shared pieces for every analysis recipe.

A recipe is a plain-English question plus the maths to answer it:

    fields(profile)  -> what the user can set (with smart defaults)
    check(profile)   -> is the data ready? if not, why
    run(df, params)  -> Result (charts, plain words, caveats, python steps)

Recipes never touch the UI and never call an AI. `Result.shareable` is the only
thing that may ever be shown to an AI, and it holds aggregates only.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd

OUTCOME_WORDS = re.compile(r"(?i)(churn|left|exit|default|status|target|convert|purchas|bought|clicked|fraud|"
                           r"cancel|won|lost|success|outcome|label|y$)")


@dataclass
class Result:
    recipe: str
    tag: str
    headline: str
    summary: str
    todo: str = ""
    limits: str = ""
    learn: list = field(default_factory=list)      # [{title, text}]
    charts: list = field(default_factory=list)     # [{title, alt, png, note}]
    tables: list = field(default_factory=list)     # [{title, columns, rows, note}]
    warnings: list = field(default_factory=list)   # [str]
    metrics: dict = field(default_factory=dict)
    code: str = ""
    shareable: dict = field(default_factory=dict)  # aggregates only, for optional AI write-ups
    data: pd.DataFrame | None = None               # optional: rows with results, for Excel export

    def to_dict(self):
        d = asdict(self)
        d.pop("data", None)
        d["has_data"] = self.data is not None
        return d


class NotReady(Exception):
    """Raised with a plain-English reason when the data can't answer the question."""


def cols_by_role(profile: dict, *roles: str) -> list[str]:
    return [c["name"] for c in profile["columns"] if c["role"] in roles]


def role_of(profile: dict, name: str) -> str | None:
    for c in profile["columns"]:
        if c["name"] == name:
            return c["role"]
    return None


def guess_outcome(profile: dict, exclude=()) -> str | None:
    for name in cols_by_role(profile, "yesno"):
        if name not in exclude and OUTCOME_WORDS.search(name):
            return name
    return None


def positive_value(s: pd.Series, wanted=None):
    vals = list(pd.unique(s.dropna()))
    if wanted not in (None, "") and str(wanted) in map(str, vals):
        return next(v for v in vals if str(v) == str(wanted))
    norm = {str(v).strip().lower(): v for v in vals}
    for key in ("1", "1.0", "true", "yes", "y", "charged off", "default", "churned", "left", "exited"):
        if key in norm:
            return norm[key]
    counts = s.value_counts()
    return counts.index[-1]  # the rarer value is usually the one we care about


def to_float(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in out.columns:
        if pd.api.types.is_bool_dtype(out[c]):
            out[c] = out[c].astype(float)
        elif pd.api.types.is_numeric_dtype(out[c]):
            out[c] = pd.to_numeric(out[c], errors="coerce").astype(float)
    return out


def yesno_to_float(s: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_numeric(s, errors="coerce").astype(float)
    pos = positive_value(s)
    return (s == pos).astype(float).where(s.notna())


def design_matrix(df: pd.DataFrame, cols: list[str], profile: dict, max_levels: int = 15
                  ) -> tuple[pd.DataFrame, list[str], dict]:
    """Turn chosen columns into numbers: categories become yes/no columns (one-hot).

    Returns X, notes, and a map {dummy column: (original column, level, base level)}.
    """
    parts, notes, dummies = [], [], {}
    for c in cols:
        role = role_of(profile, c)
        s = df[c]
        if role == "number":
            parts.append(pd.to_numeric(s, errors="coerce").astype(float).rename(c))
        elif role == "yesno" and pd.api.types.is_numeric_dtype(s):
            parts.append(pd.to_numeric(s, errors="coerce").astype(float).rename(c))
        elif role in ("category", "yesno"):
            s = s.astype("string")
            counts = s.value_counts()
            if len(counts) > max_levels:
                keep = counts.index[: max_levels - 1]
                s = s.where(s.isin(keep) | s.isna(), "Other")
                notes.append(f"“{c}” has {len(counts)} different values; the {max_levels - 1} most common are kept and the rest grouped as “Other”.")
                counts = s.value_counts()
            base = counts.index[0]
            for lvl in counts.index[1:]:
                name = f"{c} = {lvl}"
                parts.append((s == lvl).astype(float).where(s.notna()).rename(name))
                dummies[name] = (c, lvl, base)
        else:
            notes.append(f"“{c}” was skipped (it is an ID, date or free text).")
    X = pd.concat(parts, axis=1) if parts else pd.DataFrame(index=df.index)
    return X, notes, dummies


def table(title, columns, rows, note=""):
    return {"title": title, "columns": columns, "rows": [[_c(v) for v in r] for r in rows], "note": note}


def _c(v):
    if isinstance(v, (float, np.floating)):
        if np.isnan(v):
            return "–"
        return f"{v:,.3f}".rstrip("0").rstrip(".") if abs(v) < 100 else f"{v:,.0f}"
    if isinstance(v, (int, np.integer)):
        return f"{v:,}"
    return str(v)


CODE_HEADER = '''# Samajh: re-run this analysis yourself.
# Put this file next to the clean CSV file(s) that came in the same download, then run:
#   python samajh_steps.py
# Needs: pip install pandas numpy scipy statsmodels scikit-learn matplotlib
import pandas as pd
import numpy as np
'''
