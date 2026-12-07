"""COMPARE TWO GROUPS: Did the change really make a difference?  (Course module 3)

Confidence intervals, hypothesis tests (two-proportion z-test / Welch t-test)
and a sample-size estimate, explained in plain words.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .. import charts as ch
from ..narrate import num, p_value_words, pct, pts, verdict
from .base import CODE_HEADER, NotReady, Result, cols_by_role, guess_outcome, positive_value, role_of, table

ID = "compare"
TAG = "COMPARE TWO GROUPS"
QUESTION = "Did the change really make a difference?"
GETS = "Whether the gap between two groups is real or could be luck, in one sentence, plus how many people you need."

Z = stats.norm.ppf(0.975)
Z_POWER = stats.norm.ppf(0.80)


def fields(profile):
    groups = [c for c in cols_by_role(profile, "category", "yesno")]
    outcomes = cols_by_role(profile, "number", "yesno")
    g = next((c for c in groups if any(w in c.lower() for w in ("version", "group", "variant", "arm", "test"))), groups[0] if groups else None)
    o = guess_outcome(profile, exclude=[g]) or next((c for c in outcomes if c != g), None)
    return [
        {"name": "group", "label": "Which column splits the groups?", "kind": "column", "roles": ["category", "yesno"], "default": g},
        {"name": "outcome", "label": "What are you comparing?", "kind": "column", "roles": ["number", "yesno"], "default": o},
        {"name": "group_a", "label": "Group A (the usual / before)", "kind": "value", "of": "group", "default": None, "optional": True},
        {"name": "group_b", "label": "Group B (the new / after)", "kind": "value", "of": "group", "default": None, "optional": True},
    ]


def check(profile):
    if not cols_by_role(profile, "category", "yesno"):
        return False, "Needs a column that splits rows into groups, like “Version: A/B”."
    if not cols_by_role(profile, "number", "yesno"):
        return False, "Needs a number or yes/no column to compare."
    return True, "Uses a group column and a number or yes/no column."


def run(df: pd.DataFrame, params: dict, profile: dict, view_code: str) -> Result:
    g, o = params.get("group"), params.get("outcome")
    if not g or not o or g == o:
        raise NotReady("Pick a group column and a different column to compare.")
    d = df[[g, o]].dropna()
    labels = d[g].astype("string")
    counts = labels.value_counts()
    if len(counts) < 2:
        raise NotReady(f"“{g}” has only one group, so there is nothing to compare.")
    a = params.get("group_a") or None
    b = params.get("group_b") or None
    if not a or not b:
        ordered = sorted(counts.index[:2], key=str)
        a, b = (a or ordered[0]), (b or [x for x in ordered if x != (a or ordered[0])][0])
    a, b = str(a), str(b)
    A, B = d[labels == a], d[labels == b]
    if len(A) < 2 or len(B) < 2:
        raise NotReady("Each group needs at least a few rows.")
    binary = role_of(profile, o) == "yesno"
    other_groups = len(counts) > 2

    if binary:
        pos = positive_value(d[o])
        xa, xb = (A[o] == pos).sum(), (B[o] == pos).sum()
        na, nb = len(A), len(B)
        pa, pb = xa / na, xb / nb
        diff = pb - pa
        se = np.sqrt(pa * (1 - pa) / na + pb * (1 - pb) / nb)
        lo, hi = diff - Z * se, diff + Z * se
        pbar = (xa + xb) / (na + nb)
        se0 = np.sqrt(pbar * (1 - pbar) * (1 / na + 1 / nb))
        z = diff / se0 if se0 > 0 else 0.0
        p = float(2 * (1 - stats.norm.cdf(abs(z))))
        need = None
        if diff != 0:
            need = int(np.ceil((Z * np.sqrt(2 * pbar * (1 - pbar)) + Z_POWER * np.sqrt(pa * (1 - pa) + pb * (1 - pb))) ** 2 / diff ** 2))
        fmt = pct
        what = f"share with “{o}” = {pos}"
        va, vb = pct(pa, 1), pct(pb, 1)
        gap = pts(diff)
        ci_text = f"between {_signed_pts(lo)} and {_signed_pts(hi)}"
        per = [(lvl, ((d[labels == lvl][o] == pos).mean()), (labels == lvl).sum()) for lvl in counts.index[:8]]
        ci_rows = []
        for lvl, r, n in per:
            e = Z * np.sqrt(r * (1 - r) / n)
            ci_rows.append([lvl, f"{r:.1%}", f"{max(r - e, 0):.1%} to {min(r + e, 1):.1%}", int(n)])
        tbl = table(f"{o} by {g}", ["Group", "Rate", "95% likely range", "Rows"], ci_rows)
        code_test = f'''
pos = {pos!r}
a = df[df[{g!r}].astype(str) == {a!r}][{o!r}] == pos
b = df[df[{g!r}].astype(str) == {b!r}][{o!r}] == pos
pa, pb = a.mean(), b.mean()
from statsmodels.stats.proportion import proportions_ztest, confint_proportions_2indsamp
z, p = proportions_ztest([b.sum(), a.sum()], [len(b), len(a)])
print("A:", pa, "B:", pb, "difference:", pb - pa, "p-value:", p)
print("95% interval for the difference:", confint_proportions_2indsamp(b.sum(), len(b), a.sum(), len(a), compare="diff", method="wald"))
'''
    else:
        ya = pd.to_numeric(A[o], errors="coerce").dropna()
        yb = pd.to_numeric(B[o], errors="coerce").dropna()
        na, nb = len(ya), len(yb)
        ma, mb = ya.mean(), yb.mean()
        va_, vb_ = ya.var(ddof=1), yb.var(ddof=1)
        diff = mb - ma
        se = np.sqrt(va_ / na + vb_ / nb)
        dof = se ** 4 / ((va_ / na) ** 2 / (na - 1) + (vb_ / nb) ** 2 / (nb - 1)) if se > 0 else na + nb - 2
        tcrit = stats.t.ppf(0.975, dof)
        lo, hi = diff - tcrit * se, diff + tcrit * se
        t, p = stats.ttest_ind(yb, ya, equal_var=False)
        p = float(p)
        sd = np.sqrt((va_ + vb_) / 2)
        need = int(np.ceil(2 * (Z + Z_POWER) ** 2 * sd ** 2 / diff ** 2)) if diff != 0 else None
        fmt = num
        what = f"average “{o}”"
        va, vb = num(ma, 1 if abs(ma) < 100 else 0), num(mb, 1 if abs(mb) < 100 else 0)
        gap = num(abs(diff), 1 if abs(diff) < 100 else 0)
        ci_text = f"between {num(lo, 1)} and {num(hi, 1)}"
        ci_rows = []
        for lvl in counts.index[:8]:
            s = pd.to_numeric(d[labels == lvl][o], errors="coerce").dropna()
            e = stats.t.ppf(0.975, max(len(s) - 1, 1)) * s.std(ddof=1) / np.sqrt(len(s)) if len(s) > 1 else np.nan
            dg = 1 if abs(s.mean()) < 100 else 0
            ci_rows.append([lvl, num(s.mean(), dg), f"{num(s.mean() - e, dg)} to {num(s.mean() + e, dg)}", len(s)])
        per = [(lvl, float(pd.to_numeric(d[labels == lvl][o], errors="coerce").mean()), int((labels == lvl).sum()))
               for lvl in counts.index[:8]]
        tbl = table(f"Average {o} by {g}", ["Group", "Average", "95% likely range", "Rows"], ci_rows)
        code_test = f'''
from scipy import stats
a = pd.to_numeric(df[df[{g!r}].astype(str) == {a!r}][{o!r}], errors="coerce").dropna()
b = pd.to_numeric(df[df[{g!r}].astype(str) == {b!r}][{o!r}], errors="coerce").dropna()
t, p = stats.ttest_ind(b, a, equal_var=False)   # Welch t-test
print("A:", a.mean(), "B:", b.mean(), "difference:", b.mean() - a.mean(), "p-value:", p)
'''

    better = "higher" if diff > 0 else "lower"
    real = p < 0.05
    yn = {a.lower(), b.lower()} <= {"yes", "no", "true", "false", "0", "1", "y", "n"}
    A_, B_ = (f"{g} = {a}", f"{g} = {b}") if yn or len(a) <= 2 else (a, b)
    headline = (f"{B_} is {better} than {A_}: {vb} vs {va}" + (" — and the gap looks real" if real else " — but it could be luck"))
    summary = (f"The {what} was {va} for {a} ({na:,} rows) and {vb} for {b} ({nb:,} rows), a gap of {gap}. "
               f"We are 95% sure the true gap is {ci_text}. "
               f"If there were really no difference, a gap this big would turn up by chance {p_value_words(p)} "
               f"(p-value {p:.3f}). So the difference {verdict(p)}.")
    enough = need is not None and min(na, nb) >= need
    if real:
        todo = (f"The evidence favours {b if diff > 0 else a}. If “higher” is good for you, roll it out, and keep checking the "
                f"numbers after launch.")
    elif need:
        todo = (f"Keep the test running. To reliably spot a gap of {gap}, you need about {need:,} rows in each group "
                f"(you have {min(na, nb):,}).")
    else:
        todo = "There is no gap at all between the groups on this measure."
    warnings = []
    if other_groups:
        warnings.append(f"“{g}” has {len(counts)} groups; this compares only {a} and {b}.")
    if need and enough and not real:
        warnings.append("You have enough rows, so if a real gap existed at this size you would probably have seen it.")

    # chart: rates/averages with error bars
    f, ax = ch.fig(6.0, 3.2)
    names = [str(r[0]) for r in per]
    vals = [r[1] for r in per]
    errs = []
    for lvl, v, n in per:
        if binary:
            errs.append(Z * np.sqrt(v * (1 - v) / n))
        else:
            s = pd.to_numeric(d[labels == lvl][o], errors="coerce").dropna()
            errs.append(stats.t.ppf(0.975, max(len(s) - 1, 1)) * s.std(ddof=1) / np.sqrt(len(s)) if len(s) > 1 else 0)
    colors = [ch.TEAL if nm == b else ch.AMBER if nm == a else "#94A3B8" for nm in names]
    ax.bar(range(len(names)), vals, yerr=errs, color=colors, capsize=6, width=0.6, error_kw={"ecolor": ch.INK, "lw": 1.2})
    ax.set_xticks(range(len(names)), [ch.short(n, 16) for n in names])
    if binary:
        ax.yaxis.set_major_formatter(ch.matplotlib.ticker.PercentFormatter(1.0))
    ax.set_ylabel(what[0].upper() + what[1:])
    chart = ch.to_chart(f, f"{o} by {g}", f"Bar chart comparing {o} across {g} with 95% ranges",
                        "The black lines show the likely range for each group. If the ranges barely overlap, the gap is probably real.")

    code = CODE_HEADER + view_code + "\n" + code_test
    return Result(
        recipe=ID, tag=TAG, headline=headline, summary=summary, todo=todo,
        limits=("A real gap is not always a big one: check it matters for the business. This also assumes people were split "
                "into groups at random; if not, other differences between the groups could explain the gap."),
        learn=[{"title": "Compare the two numbers", "text": f"We work out the {what} for each group."},
               {"title": "Ask: could luck do this?", "text": "Imagine there were no real difference. Splitting people at random would still give small gaps. The p-value says how often luck alone would give a gap this big."},
               {"title": "Give a likely range", "text": "The 95% range (confidence interval) is where the true gap probably lies. If it doesn't include zero, the gap is probably real."}],
        charts=[chart], tables=[tbl], warnings=warnings, code=code,
        metrics={"a": a, "b": b, "value_a": va, "value_b": vb, "diff": float(diff), "ci": [float(lo), float(hi)],
                 "p_value": p, "n_a": int(na), "n_b": int(nb), "needed_per_group": need},
        shareable={"comparison": f"{o} by {g}", "group_a": a, "group_b": b, "value_a": va, "value_b": vb,
                   "p_value": round(p, 4), "rows_a": int(na), "rows_b": int(nb)},
    )


def _signed_pts(x):
    return f"{x * 100:+.1f} points"
