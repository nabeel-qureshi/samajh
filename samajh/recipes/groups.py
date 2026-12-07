"""FIND GROUPS: k-means clustering.  (Course module 6)

Scaling, the elbow method (with an automatic "knee" pick), group profiles,
plain names for each group, and a check against a column that was NOT used
for grouping (the best test that groups mean something).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from .. import charts as ch
from ..narrate import join, num, pct
from .base import (CODE_HEADER, NotReady, Result, cols_by_role, guess_outcome, positive_value,
                   role_of, table)

ID = "groups"
TAG = "FIND GROUPS"
QUESTION = "Are there natural groups in my data?"
GETS = "Groups of similar rows, a profile and name for each, and what makes them different."


def fields(profile):
    nums = cols_by_role(profile, "number")
    check_col = guess_outcome(profile)
    labels = cols_by_role(profile, "id", "text", "category")
    return [
        {"name": "columns", "label": "Compare rows on", "kind": "columns", "roles": ["number", "yesno"], "default": nums[:12],
         "help": "Leave out anything you want to use afterwards to check the groups."},
        {"name": "k", "label": "How many groups?", "kind": "choice", "options": ["auto", "2", "3", "4", "5", "6", "7", "8"], "default": "auto"},
        {"name": "check", "label": "Check the groups against (optional)", "kind": "column", "roles": ["yesno", "category"],
         "default": check_col, "optional": True},
        {"name": "label", "label": "Name column for examples (optional)", "kind": "column", "roles": ["id", "text", "category"],
         "default": _label_default(profile, labels),
         "optional": True},
    ]


def check(profile):
    if len(cols_by_role(profile, "number")) < 2:
        return False, "Needs at least two number columns to compare rows on."
    return True, "Uses your number columns."


def knee(inertia: np.ndarray) -> int:
    """The k furthest below the straight line from k=1 to k=max (the 'elbow')."""
    k = np.arange(1, len(inertia) + 1)
    x = (k - 1) / (k[-1] - 1)
    y = (inertia - inertia[-1]) / (inertia[0] - inertia[-1])
    return int(k[np.argmax((1 - x) - y)])


def run(df: pd.DataFrame, params: dict, profile: dict, view_code: str) -> Result:
    cols = params.get("columns") or []
    if len(cols) < 2:
        raise NotReady("Pick at least two columns to compare rows on.")
    check_col = params.get("check") or None
    if check_col in cols:
        check_col = None
    label_col = params.get("label") or None
    data = df[cols].apply(pd.to_numeric, errors="coerce").astype(float)
    ok = data.notna().all(axis=1)
    data = data[ok]
    if len(data) < 20:
        raise NotReady("Too few complete rows to find groups.")
    warnings = []
    if (~ok).sum():
        warnings.append(f"{int((~ok).sum()):,} rows with empty values in these columns were left out.")

    rng_ = (data.max() - data.min()).replace(0, np.nan)
    sd = data.std().replace(0, np.nan)
    # rescale only when columns live on very different scales (e.g. money vs age);
    # scores that share a scale (like 0-4 ratings) are compared as they are
    scaled = bool(rng_.max() / rng_.min() > 5) if rng_.notna().all() else True
    Z = ((data - data.mean()) / sd).fillna(0) if scaled else data.copy()

    fit_rows = Z.sample(min(len(Z), 20000), random_state=42) if len(Z) > 20000 else Z
    kmax = int(min(10, len(fit_rows) - 1))
    inertia = np.array([KMeans(k, n_init=20, random_state=42).fit(fit_rows).inertia_ for k in range(1, kmax + 1)])
    k_auto = max(2, knee(inertia))
    k_choice = params.get("k", "auto")
    k = k_auto if k_choice in ("auto", None, "") else int(k_choice)
    km = KMeans(k, n_init=50, random_state=42).fit(Z)
    lab = pd.Series(km.labels_, index=data.index)

    # order groups by size, biggest first
    order = lab.value_counts().index.tolist()
    remap = {old: new for new, old in enumerate(order)}
    lab = lab.map(remap)

    overall_mean, overall_sd = data.mean(), data.std().replace(0, 1)
    prof = data.groupby(lab).mean()
    zprof = (prof - overall_mean) / overall_sd
    names, descs = [], []
    for g in prof.index:
        z = zprof.loc[g].sort_values(key=np.abs, ascending=False)
        top = [(c, v) for c, v in z.items() if abs(v) >= 0.4][:2]
        nm = " · ".join(f"{'High' if v > 0 else 'Low'} {c}" for c, v in top) or "Close to average"
        names.append(nm)
        bits = [f"{'higher' if v > 0 else 'lower'} “{c}” ({num(prof.loc[g, c], 1 if abs(prof.loc[g, c]) < 100 else 0)} vs "
                f"{num(overall_mean[c], 1 if abs(overall_mean[c]) < 100 else 0)} overall)"
                for c, v in top]
        descs.append(join(bits) if bits else "close to average on everything")
    sizes = lab.value_counts().sort_index()

    # check against an unused column
    check_rows, check_sentence, check_chart = [], "", None
    if check_col:
        cs = df.loc[data.index, check_col]
        if role_of(profile, check_col) == "yesno":
            pos = positive_value(cs)
            rates = (cs == pos).groupby(lab).mean()
            overall = float((cs == pos).mean())
            check_rows = [[f"Group {g + 1}: {names[g]}", f"{rates[g]:.0%}"] for g in rates.index]
            hi, lo = rates.idxmax(), rates.idxmin()
            check_sentence = (f" We did not use “{check_col}” to make the groups, yet it differs a lot between them: "
                              f"{pct(rates[hi])} of Group {hi + 1} have “{check_col}” = {pos}, against {pct(rates[lo])} of Group {lo + 1} "
                              f"({pct(overall)} overall). That is a good sign the groups are meaningful."
                              if rates[hi] - rates[lo] > 0.05 else
                              f" “{check_col}” is about the same in every group, so the groups don't explain it.")
            check_chart = ch.hbar([f"Group {g + 1}: {names[g]}" for g in rates.index], list(rates.values * 100),
                                  f"Share with “{check_col}” = {pos}, by group", "%",
                                  [ch.AMBER if v == rates.max() else ch.TEAL for v in rates.values], "{:.0f}%",
                                  alt=f"Bar chart of {check_col} by group")
        else:
            ct = pd.crosstab(lab, cs.astype("string"), normalize="index")
            top_lvl = ct.max().idxmax()
            check_rows = [[f"Group {g + 1}: {names[g]}", f"{ct.loc[g].idxmax()} ({ct.loc[g].max():.0%})"] for g in ct.index]
            check_sentence = f" The most common “{check_col}” in each group is shown in the table."

    # examples
    examples = {}
    if label_col:
        dist = ((Z - km.cluster_centers_[order][lab.values]) ** 2).sum(axis=1)
        tmp = pd.DataFrame({"g": lab, "d": dist, "name": df.loc[data.index, label_col].astype("string")})
        for g, part in tmp.sort_values("d").groupby("g"):
            examples[g] = list(dict.fromkeys(part["name"].dropna()))[:3]

    # charts
    f, ax = ch.fig(4.8, 3.2)
    ks = np.arange(1, len(inertia) + 1)
    ax.plot(ks, inertia / inertia[0] * 100, color=ch.TEAL, lw=2.4, marker="o")
    ax.scatter([k], [inertia[k - 1] / inertia[0] * 100], s=320, facecolors="none", edgecolors=ch.AMBER, lw=2, zorder=5)
    ax.set_xticks(ks)
    ax.set_xlabel("Number of groups")
    ax.set_ylabel("Difference left inside groups (%)")
    ax.set_ylim(0, 105)
    drops = 1 - inertia[1:] / inertia[:-1]
    c_elbow = ch.to_chart(f, f"Why {k} groups?", "Elbow chart",
                          f"More groups always fit a bit better. After {k_auto}, each extra group helps "
                          f"{pct(drops[k_auto - 1]) if k_auto - 1 < len(drops) else 'little'} or less, so it's not worth the added complexity.")

    show = list(zprof.columns)[:14]
    f, ax = ch.fig(max(5.2, 0.62 * len(show) + 2.2), 0.62 * k + 1.6)
    im = ax.imshow(zprof[show].values, cmap="BrBG", vmin=-1.5, vmax=1.5, aspect="auto")
    ax.set_yticks(range(k), [f"Group {g + 1} ({sizes[g]:,})" for g in range(k)], fontsize=9)
    ax.set_xticks(range(len(show)), [ch.short(c, 14) for c in show], rotation=40, ha="right", fontsize=9)
    ax.grid(False)
    for i in range(k):
        for j, c in enumerate(show):
            v = prof.iloc[i][c]
            ax.text(j, i, num(v, 1) if abs(v) < 1000 else f"{v / 1000:,.0f}k", ha="center", va="center", fontsize=8,
                    color="white" if abs(zprof.iloc[i][c]) > 1.0 else ch.INK)
    c_prof = ch.to_chart(f, "What each group looks like", "Heatmap of each group's averages",
                         "Each cell is the group's average. Green = well above the overall average, brown = well below, pale = about average.")

    group_rows = [[f"Group {g + 1}", names[g], f"{sizes[g]:,}", descs[g]] + ([", ".join(examples.get(g, []))] if label_col else [])
                  for g in range(k)]
    tables = [table("The groups", ["Group", "Suggested name", "Rows", "What stands out"] + (["Examples"] if label_col else []),
                    group_rows, "Names are suggestions from each group's standout traits; rename them to fit your business.")]
    if check_rows:
        tables.append(table(f"Checking the groups against “{check_col}”", ["Group", check_col], check_rows))

    out = df.copy()
    out["samajh_group"] = pd.Series(lab + 1, index=data.index).reindex(df.index)
    big = sizes.idxmax()
    summary = (f"Your {len(data):,} rows fall into {k} groups. " +
               " ".join(f"Group {g + 1} ({sizes[g]:,} rows) has {descs[g]}." for g in range(k)) +
               check_sentence +
               (" Columns were put on the same scale first, so big numbers (like money) don't drown out small ones." if scaled else ""))
    code = CODE_HEADER + view_code + "\n" + f'''
from sklearn.cluster import KMeans
cols = {cols!r}
X = df[cols].dropna().astype(float)
{"X = (X - X.mean()) / X.std()   # same scale for every column" if scaled else "# columns already share a scale, so no rescaling"}
for k in range(1, 11):                      # the elbow chart
    print(k, KMeans(k, n_init=10, random_state=42).fit(X).inertia_)
km = KMeans({k}, n_init=50, random_state=42).fit(X)
df.loc[X.index, "group"] = km.labels_
print(df.groupby("group")[cols].mean().round(2))
'''
    return Result(
        recipe=ID, tag=TAG,
        headline=f"{len(data):,} rows fall into {k} groups" + (f", and “{check_col}” differs a lot between them" if check_rows and "good sign" in check_sentence else ""),
        summary=summary,
        todo="Give each group a name your team will remember, then decide one action per group. The Excel download has every row with its group.",
        limits=("Groups describe who is similar, not why. The number of groups is a judgement call: try one more and one fewer "
                "and keep the version that tells the clearest story."),
        learn=[{"title": "Put columns on the same scale", "text": "Money can be in thousands and age in tens. Rescaling stops the biggest numbers from deciding everything."},
               {"title": "Sort rows into groups", "text": "K-means keeps moving each row to the group it is most like, and re-centres each group, until nothing changes."},
               {"title": "Pick how many groups", "text": "We try 1 to 10 groups and stop where adding another barely helps (the “elbow”)."}],
        charts=[c for c in (c_prof, check_chart, c_elbow) if c], tables=tables, warnings=warnings, code=code, data=out,
        metrics={"k": k, "k_auto": k_auto, "sizes": [int(sizes[g]) for g in range(k)], "scaled": scaled,
                 "inertia": [float(v) for v in inertia]},
        shareable={"k": k, "group_sizes": [int(sizes[g]) for g in range(k) if sizes[g] >= 10],
                   "group_profiles": {names[g]: {c: round(float(prof.loc[g, c]), 2) for c in cols}
                                      for g in range(k) if sizes[g] >= 10}},
    )


def _label_default(profile, labels):
    """A column of readable names (with spaces) beats an ID code for examples."""
    for c in profile["columns"]:
        if c["name"] in labels and c["role"] in ("id", "text") and " " in str(c.get("example", "")):
            return c["name"]
    return next((c for c in labels if any(w in c.lower() for w in ("name", "title", "distillery", "blend", "customer", "product"))), None)
