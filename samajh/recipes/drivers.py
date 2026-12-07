"""WHAT DRIVES A NUMBER: linear regression in plain words.  (Course module 4)

Least squares, the regression table translated into sentences, R-squared on
data the model has seen and on data it hasn't (to catch over-fitting),
feature engineering (log, yes/no and one-hot columns), and leakage checks.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

from .. import charts as ch
from ..narrate import join, num, pct
from .base import CODE_HEADER, NotReady, Result, cols_by_role, design_matrix, table

ID = "drivers"
TAG = "WHAT DRIVES A NUMBER"
QUESTION = "What makes a number go up or down?"
GETS = "Which factors matter most, by how much, and how sure we can be."


def _default_target(profile):
    nums = cols_by_role(profile, "number")
    for w in ("pay", "salary", "price", "sales", "amount", "revenue", "value", "recharge", "spend", "global"):
        for c in nums:
            if w in c.lower():
                return c
    return nums[-1] if nums else None


def fields(profile):
    t = _default_target(profile)
    factors = [c for c in cols_by_role(profile, "number", "category", "yesno") if c != t]
    return [
        {"name": "target", "label": "Which number do you want to explain?", "kind": "column", "roles": ["number"], "default": t},
        {"name": "factors", "label": "Explained by", "kind": "columns", "roles": ["number", "category", "yesno"],
         "default": factors[:15], "help": "Leave out anything only known after the fact."},
        {"name": "log", "label": "Work in percentages?", "kind": "choice", "options": ["auto", "yes", "no"], "default": "auto",
         "help": "Useful for money: “10% higher” instead of “+5,000”. Auto decides from the data."},
    ]


def check(profile):
    if not cols_by_role(profile, "number"):
        return False, "Needs a number column to explain."
    if len(cols_by_role(profile, "number", "category", "yesno")) < 2:
        return False, "Needs at least one other column to explain it with."
    return True, "Uses one number to explain, plus your other columns."


def run(df: pd.DataFrame, params: dict, profile: dict, view_code: str) -> Result:
    target = params.get("target")
    factors = [f for f in (params.get("factors") or []) if f != target]
    if not target or not factors:
        raise NotReady("Pick a number to explain and at least one factor.")
    y_all = pd.to_numeric(df[target], errors="coerce")
    X_all, notes, dummies = design_matrix(df, factors, profile)
    data = pd.concat([y_all.rename("__y"), X_all], axis=1).dropna()
    dropped = len(df) - len(data)
    if len(data) < max(30, 3 * X_all.shape[1]):
        raise NotReady(f"Only {len(data):,} complete rows: too few to separate the effect of {X_all.shape[1]} factors. Use fewer factors or more data.")
    y = data["__y"]
    X = data.drop(columns="__y")
    X = X.loc[:, X.std() > 0]

    log_choice = params.get("log", "auto")
    use_log = (log_choice == "yes") or (log_choice == "auto" and (y > 0).all() and y.skew() > 1.0)
    if use_log and (y <= 0).any():
        use_log = False
        notes.append("Percent mode needs every value above zero, so plain numbers are used.")
    yt = np.log(y) if use_log else y

    # feature engineering (module 4): in percent mode, spread-out positive numbers (area, income, spend)
    # also work in percentages, so "10% more space -> x% higher price"
    logged = []
    if use_log:
        for c in X.columns:
            if (c not in dummies and (X[c] > 0).all() and X[c].nunique() > 10 and X[c].skew() > 0.8
                    and X[c].max() / X[c].min() >= 10):
                X[c] = np.log(X[c])
                logged.append(c)
        if logged:
            notes.append(f"{join(['“' + c + '”' for c in logged])} {'also works' if len(logged) == 1 else 'also work'} "
                         "in percentages, because " + ("it is" if len(logged) == 1 else "they are") + " spread out like money (a log transform).")

    warnings = list(notes)
    if dropped:
        warnings.append(f"{dropped:,} rows with empty values in these columns were left out.")
    leaks = [c for c in X.columns if abs(np.corrcoef(X[c], yt)[0, 1]) > 0.95]
    if leaks:
        warnings.append(f"Watch out: {join(['“' + c + '”' for c in leaks])} almost perfectly matches “{target}”. "
                        "If it is only known after the fact (information leakage), take it out.")

    # out-of-sample check (over-fitting)
    rng = np.random.default_rng(42)
    test = rng.random(len(X)) < 0.2
    Xc = sm.add_constant(X, has_constant="add")
    import warnings as _w
    with _w.catch_warnings(record=True) as caught:
        _w.simplefilter("always")
        fit_train = sm.OLS(yt[~test], Xc[~test]).fit()
        model = sm.OLS(yt, Xc).fit()
    if any("rank" in str(c.message).lower() for c in caught) or np.linalg.matrix_rank(Xc.values) < Xc.shape[1]:
        same = []
        cols_ = list(X.columns)
        for i, a in enumerate(cols_):
            for b in cols_[i + 1:]:
                if X[a].equals(X[b]):
                    same.append(f"“{a}” and “{b}”")
        example = (" For example " + join(same[:2]) + " are exactly the same rows.") if same else ""
        warnings.append("Some factors overlap completely (like a store and its region), so their separate effects "
                        "can't be told apart." + example + " Remove one of them for clearer answers.")
    pred_test = fit_train.predict(Xc[test])
    ss_res = ((yt[test] - pred_test) ** 2).sum()
    ss_tot = ((yt[test] - yt[test].mean()) ** 2).sum()
    r2_test = float(1 - ss_res / ss_tot) if ss_tot > 0 else float("nan")

    r2 = float(model.rsquared)
    if r2 - r2_test > 0.15:
        warnings.append(f"Over-fitting warning: the model explains {pct(r2)} of the data it learned from but only {pct(r2_test)} of new data. Try fewer factors.")

    # translate coefficients
    rows, effects = [], []
    for c in X.columns:
        b, p = float(model.params[c]), float(model.pvalues[c])
        clear = p < 0.05
        if c in dummies:
            col, lvl, base = dummies[c]
            label = f"{col}: {lvl} (vs {base})"
            swing = b
            words = _effect(b, use_log, target) + f" for {lvl} compared with {base}"
        elif c in logged:
            label = c
            swing = b * float(X[c].std())
            p10 = (1.1 ** b - 1) * 100
            words = f"“{target}” is about {abs(p10):.1f}% {'higher' if p10 > 0 else 'lower'} for every 10% more “{c}”"
        else:
            sd = float(X[c].std())
            label = c
            swing = b * sd
            step = 10 ** np.floor(np.log10(sd)) if sd > 0 else 1.0
            if float(X[c].round().eq(X[c]).all()) and step < 1:
                step = 1.0
            step_txt = f"{step:,.0f}" if step >= 1 else f"{step:g}"
            words = _effect(b * step, use_log, target) + f" for each extra {step_txt} of “{c}”"
        effects.append((abs(swing), swing, label, clear, words, p, dummies[c][0] if c in dummies else c))
        rows.append([label, words, f"{p:.3f}", "Yes" if clear else "Could be noise"])
    effects.sort(reverse=True)
    clear_effects = [e for e in effects if e[3]]
    noise = [e[2] for e in effects if not e[3]]

    tbl = table("The regression table, in plain words",
                ["Factor", "Effect (others held the same)", "p-value", "Clear effect?"],
                [r for r in sorted(rows, key=lambda r: float(r[2]))],
                "p-value below 0.05 means the effect is unlikely to be just noise.")

    top = effects[:12]
    if use_log:
        vals = [100 * (np.exp(e[1]) - 1) for e in top]
        xl, fmt = f"% change in {target} for a typical change", "{:+.1f}%"
    else:
        vals = [e[1] for e in top]
        xl, fmt = f"Change in {target} for a typical change", "{:+,.0f}" if max(abs(v) for v in vals) >= 10 else "{:+,.2f}"
    colors = [ch.TEAL if e[3] else "#AEB7BE" for e in top]
    c1 = ch.hbar([e[2] for e in top], vals, "What moves the number most", xl, colors, fmt,
                 alt=f"Bar chart of the biggest drivers of {target}")
    c1["note"] = ("Green = clear effect, grey = could be noise. For number factors the bar shows the effect of a typical "
                  "change (one standard deviation); for categories, the gap versus the base group.")

    f, ax = ch.fig(4.8, 4.0)
    fitted = model.fittedvalues
    actual = yt
    if use_log:
        fitted, actual = np.exp(fitted), np.exp(actual)
    samp = np.random.default_rng(0).choice(len(actual), min(len(actual), 3000), replace=False)
    ax.scatter(np.asarray(fitted)[samp], np.asarray(actual)[samp], s=8, alpha=0.35, color=ch.TEAL)
    lo_, hi_ = float(min(fitted.min(), actual.min())), float(max(fitted.max(), actual.max()))
    ax.plot([lo_, hi_], [lo_, hi_], color=ch.AMBER, lw=1.5)
    ax.set_xlabel(f"Predicted {target}")
    ax.set_ylabel(f"Actual {target}")
    c2 = ch.to_chart(f, "Predicted vs actual", "Scatter of predicted against actual values",
                     "Dots close to the orange line were predicted well.")

    lead = clear_effects[:3]
    if r2 < 0.1:
        fit_words = (f"These {len(factors)} factors explain very little ({pct(r2)}) of the differences in “{target}”: "
                     "most of what moves it is not in your data. ")
    else:
        fit_words = (f"These {len(factors)} factors explain {pct(r2)} of the differences in “{target}” (R-squared). "
                     f"On rows the model did not learn from, they explain {pct(max(r2_test, 0))}, "
                     + ("so the model holds up on new data. " if r2 - r2_test <= 0.15 else "so be careful: it may be memorising. "))
    summary = (fit_words
               + ("The biggest clear effects: " + "; ".join(e[4] for e in lead) + "." if lead else "No factor has a clear effect on its own.")
               + (f" {join(['“' + n + '”' for n in noise[:4]])} could be noise." if noise else ""))
    code = CODE_HEADER + view_code + "\n" + f'''
import statsmodels.formula.api as smf
cols = {[target] + factors!r}
d = df[cols].dropna()
for c in {logged!r}:   # spread-out numbers used as logs (percent effects)
    d[c] = np.log(d[c])
d.columns = [c.replace(" ", "_") for c in d.columns]
formula = "{('np.log(' + target.replace(' ', '_') + ')') if use_log else target.replace(' ', '_')} ~ " + " + ".join(
    (f"C({{c}})" if d[c].dtype == object or str(d[c].dtype) in ("string", "str") else c) for c in d.columns[1:])
model = smf.ols(formula, data=d).fit()
print(model.summary())   # the full regression table
'''
    return Result(
        recipe=ID, tag=TAG,
        headline=(f"Check “{leaks[0]}” first: it almost perfectly matches “{target}”, which usually means it gives the answer away"
                  if leaks else
                  f"Your columns explain little of “{target}” ({pct(r2)}): most of what moves it is not in this data"
                  if r2 < 0.1 else (_lead_headline(lead, target) if lead else f"No clear drivers of “{target}” found")
                  + f" (together the factors explain {pct(r2)})"),
        summary=summary,
        todo=("Focus on the factors with clear, large effects. Use the model to estimate the number for a new case, "
              "but only within the range of data it has seen."),
        limits=("This shows links, not proof of cause. A factor might matter because it travels with something you didn't "
                "include. “Held the same” means comparing otherwise-similar rows."),
        learn=[{"title": "Draw the best straight line", "text": "Least squares finds the line (or flat surface) that sits as close as possible to all the rows at once."},
               {"title": "Read each factor alone", "text": "Each effect is the change in the number when that factor changes and everything else stays the same."},
               {"title": "Check on new data", "text": "We hide 20% of rows while fitting, then test on them. If the model does much worse there, it was memorising, not learning (over-fitting)."}],
        charts=[c1, c2], tables=[tbl], warnings=warnings, code=code,
        metrics={"r2": r2, "r2_test": r2_test, "rows_used": int(len(y)), "log": bool(use_log)},
        shareable={"target": target, "r2": round(r2, 3), "r2_new_data": round(r2_test, 3),
                   "effects": [(e[2], e[4], round(e[5], 4)) for e in effects[:10]]},
    )


def _effect(b, use_log, target):
    if use_log:
        p = (np.exp(b) - 1) * 100
        return f"“{target}” is about {abs(p):.1f}% {'higher' if p > 0 else 'lower'}"
    return f"“{target}” is about {num(abs(b), 2 if abs(b) < 10 else 0)} {'higher' if b > 0 else 'lower'}"


def _lead_headline(lead, target):
    cols = []
    for e in lead:
        if e[6] not in cols:
            cols.append(e[6])
    cols = cols[:2]
    verb = "matters" if len(cols) == 1 else "matter"
    return f"{join(['“' + c + '”' for c in cols])} {verb} most for “{target}”"
