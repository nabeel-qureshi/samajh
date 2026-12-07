"""PREDICT YES / NO: classification.  (Course module 5)

Logistic regression, probability -> yes/no threshold, confusion matrix,
precision/recall, ROC curve and AUC, out-of-sample testing, class balancing
(the oversampling idea), and a random-forest comparison.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, roc_auc_score, roc_curve
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from .. import charts as ch
from ..narrate import join, num, pct
from .base import (CODE_HEADER, NotReady, Result, cols_by_role, design_matrix, guess_outcome,
                   positive_value, table)

ID = "predict"
TAG = "PREDICT YES / NO"
QUESTION = "Who is likely to say yes (or leave, default, buy)?"
GETS = "A risk score for each row, how often it is right, and the cost of a wrong guess."


def fields(profile):
    t = guess_outcome(profile) or next(iter(cols_by_role(profile, "yesno")), None)
    factors = [c for c in cols_by_role(profile, "number", "category", "yesno") if c != t]
    return [
        {"name": "target", "label": "What do you want to predict?", "kind": "column", "roles": ["yesno"], "default": t},
        {"name": "positive", "label": "Which answer are you looking for?", "kind": "value", "of": "target", "default": None, "optional": True},
        {"name": "factors", "label": "Using", "kind": "columns", "roles": ["number", "category", "yesno"], "default": factors[:15],
         "help": "Only use things you would know BEFORE the outcome happens."},
        {"name": "threshold", "label": "Flag a row when the chance is at least", "kind": "choice",
         "options": ["auto", "0.3", "0.4", "0.5", "0.6", "0.7"], "default": "auto"},
    ]


def check(profile):
    if not cols_by_role(profile, "yesno"):
        return False, "Needs a yes/no column from the past, like “Left: yes/no” or “Defaulted: 0/1”."
    if len(cols_by_role(profile, "number", "category", "yesno")) < 2:
        return False, "Needs some other columns to predict with."
    return True, "Uses a past yes/no column and your other columns."


def run(df: pd.DataFrame, params: dict, profile: dict, view_code: str) -> Result:
    target = params.get("target")
    factors = [f for f in (params.get("factors") or []) if f != target]
    if not target or not factors:
        raise NotReady("Pick what to predict and at least one column to predict it with.")
    pos = positive_value(df[target], params.get("positive"))
    P = (f"{target} = {pos}" if str(pos).strip().lower() in ("1", "1.0", "true", "0", "0.0", "false", "yes", "no", "y", "n")
         or isinstance(pos, (int, float, bool)) else str(pos))
    X_all, notes, dummies = design_matrix(df, factors, profile)
    y_all = (df[target] == pos).astype(float).where(df[target].notna())
    data = pd.concat([y_all.rename("__y"), X_all], axis=1).dropna()
    if len(data) < 60 or data["__y"].nunique() < 2:
        raise NotReady("Too few complete rows (or only one answer) to learn from.")
    y = data["__y"].astype(int)
    X = data.drop(columns="__y")
    X = X.loc[:, X.std() > 0]
    rate = y.mean()
    balance = rate < 0.2 or rate > 0.8
    warnings = list(notes)
    if len(df) - len(data):
        warnings.append(f"{len(df) - len(data):,} rows with empty values in these columns were left out.")

    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3, random_state=42, stratify=y)
    scaler = StandardScaler().fit(Xtr)
    cw = "balanced" if balance else None
    logit = LogisticRegression(max_iter=3000, class_weight=cw).fit(scaler.transform(Xtr), ytr)
    p_te = logit.predict_proba(scaler.transform(Xte))[:, 1]
    auc = float(roc_auc_score(yte, p_te))
    rf = RandomForestClassifier(n_estimators=300, min_samples_leaf=5, class_weight=cw, random_state=42, n_jobs=-1)
    rf.fit(Xtr, ytr)
    p_rf = rf.predict_proba(Xte)[:, 1]
    auc_rf = float(roc_auc_score(yte, p_rf))
    if auc > 0.99:
        warnings.append("Almost perfect predictions usually mean information leakage: a column that is only known after the outcome. Check your factors.")

    thr_choice = params.get("threshold", "auto")
    if thr_choice in ("auto", None, ""):
        # the threshold that best balances catching cases and avoiding false alarms (Youden's J)
        fpr, tpr, thr = roc_curve(yte, p_te)
        thr_val = float(np.clip(thr[np.argmax(tpr - fpr)], 0.05, 0.95))
    else:
        thr_val = float(thr_choice)
    pred = (p_te >= thr_val).astype(int)
    tn, fp, fn, tp = confusion_matrix(yte, pred, labels=[0, 1]).ravel()
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    accuracy = (tp + tn) / len(yte)
    baseline = max(rate, 1 - rate)

    # drivers from the (standardised) logistic coefficients
    coefs = pd.Series(logit.coef_[0], index=X.columns).sort_values(key=np.abs, ascending=False)
    drivers = []
    for c, b in coefs.head(10).items():
        if c in dummies:
            col, lvl, base = dummies[c]
            label = f"{col}: {lvl} (vs {base})"
            words = f"{col} = {lvl} makes “{P}” {'more' if b > 0 else 'less'} likely than {base}"
        else:
            label = c
            words = f"higher “{c}” makes “{P}” {'more' if b > 0 else 'less'} likely"
        drivers.append((label, float(b), words))

    rows = []
    for t in (0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
        pr = (p_te >= t)
        tp_, fp_ = int(((pr == 1) & (yte == 1)).sum()), int(((pr == 1) & (yte == 0)).sum())
        rows.append([f"{t:.1f}", f"{pr.mean():.0%}", f"{tp_ / (tp_ + fp_):.0%}" if tp_ + fp_ else "–",
                     f"{tp_ / max(int(yte.sum()), 1):.0%}"])
    t_tbl = table("Choose how cautious to be", ["Flag when chance ≥", "Rows flagged", "Right when flagged (precision)", f"Real “{P}” caught (recall)"],
                  rows, "A lower bar catches more real cases but raises more false alarms. Pick based on which mistake costs you more.")

    # charts
    f, ax = ch.fig(4.6, 4.0)
    for probs, name, color in ((p_te, f"Logistic regression (AUC {auc:.2f})", ch.TEAL), (p_rf, f"Random forest (AUC {auc_rf:.2f})", ch.AMBER)):
        fpr, tpr, _ = roc_curve(yte, probs)
        ax.plot(fpr, tpr, color=color, lw=2, label=name)
    ax.plot([0, 1], [0, 1], color="#AEB7BE", ls="--", lw=1, label="Guessing (AUC 0.50)")
    ax.set_xlabel("False alarms (share of “no” wrongly flagged)")
    ax.set_ylabel(f"Caught (share of real “{P}”)")
    ax.legend(fontsize=8, loc="lower right")
    c_roc = ch.to_chart(f, "ROC curve: how well the model ranks risk", "ROC curves for logistic regression and random forest",
                        "The further the curve bulges towards the top-left, the better. AUC 0.5 = guessing, 1.0 = perfect.")

    f, ax = ch.fig(4.4, 3.4)
    m = np.array([[tn, fp], [fn, tp]])
    ax.imshow(m, cmap="Greens", alpha=0.85)
    ax.grid(False)
    labels_ = [[f"Correctly cleared\n{tn:,}", f"False alarm\n{fp:,}"], [f"Missed\n{fn:,}", f"Correctly caught\n{tp:,}"]]
    for i in range(2):
        for j in range(2):
            ax.text(j, i, labels_[i][j], ha="center", va="center", fontsize=10, fontweight="bold",
                    color="white" if m[i, j] > 0.6 * m.max() else ch.INK)
    ax.set_xticks([0, 1], [f"Predicted no", f"Predicted yes"])
    ax.set_yticks([0, 1], [f"Really no", f"Really yes"])
    c_cm = ch.to_chart(f, f"Confusion matrix on {len(yte):,} unseen rows (yes = {ch.short(P, 24)}, flag at {thr_val:.2f})", "Confusion matrix",
                       "Tested on rows the model never saw while learning.")
    c_dr = ch.hbar([d[0] for d in drivers], [d[1] for d in drivers], "What pushes the chance up or down",
                   "Push (standardised)", [ch.AMBER if d[1] > 0 else ch.TEAL for d in drivers], "{:+.2f}",
                   alt="Bar chart of the strongest factors")
    c_dr["note"] = "Orange pushes towards “" + P + "”, green pushes away. Longer bar = stronger push."

    # risk score for every row (for the Excel export)
    scored = df.copy()
    full = X_all.reindex(columns=X.columns)
    ok = full.notna().all(axis=1)
    scored["samajh_chance"] = np.nan
    scored.loc[ok, "samajh_chance"] = logit.predict_proba(scaler.transform(full[ok]))[:, 1].round(4)

    better = ("a random forest does clearly better: it can pick up patterns a straight-line model misses, "
              "(for example, a risk that peaks in the middle of a range)" if auc_rf - auc > 0.05 else
              "a random forest does a little better" if auc_rf - auc > 0.02 else
              "a more complex random forest does no better, so the simpler model is fine")
    summary = (f"{pct(rate)} of rows are “{P}”. We trained on 70% of the rows and tested on the other {len(yte):,}. "
               f"AUC is {auc:.2f}: pick one “{P}” row and one other at random, and the model ranks the “{P}” one as "
               f"riskier {pct(auc)} of the time. Flagging rows with a chance of {thr_val:.2f} or more, it caught "
               f"{pct(recall)} of the real “{P}” cases, and when it raised a flag it was right {pct(precision)} of the time. "
               f"Compared with this, {better} (AUC {auc_rf:.2f}). The strongest signals: "
               + "; ".join(d[2] for d in drivers[:3]) + ".")
    if balance:
        warnings.append(f"“{P}” is rare ({pct(rate)}), so the model gives those rows extra weight while learning, "
                        "the same idea as oversampling. Otherwise it would learn to always say “no”.")
    code = CODE_HEADER + view_code + "\n" + f'''
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, confusion_matrix
cols = {factors!r}
d = df[cols + [{target!r}]].dropna()
y = (d[{target!r}] == {pos!r}).astype(int)
X = pd.get_dummies(d[cols], drop_first=True).astype(float)
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.3, random_state=42, stratify=y)
sc = StandardScaler().fit(Xtr)
m = LogisticRegression(max_iter=3000, class_weight={cw!r}).fit(sc.transform(Xtr), ytr)
p = m.predict_proba(sc.transform(Xte))[:, 1]
print("AUC:", roc_auc_score(yte, p))
print(confusion_matrix(yte, (p >= {thr_val:.3f}).astype(int)))
'''
    return Result(
        recipe=ID, tag=TAG,
        headline=f"Too good to be true: almost perfect predictions (AUC {auc:.2f}) usually mean a column gives the answer away"
        if auc > 0.99 else f"The model spots “{P}” well above chance (AUC {auc:.2f})" if auc >= 0.7 else
        f"The model does only a bit better than guessing (AUC {auc:.2f})",
        summary=summary,
        todo=(f"Use the risk score (in the Excel download) to focus attention on the highest-risk rows first. "
              f"Choose the flag level in the table below by weighing the cost of a missed “{P}” against a false alarm."),
        limits=("Predicting is not explaining: a factor can be a good warning sign without causing the outcome. "
                "The model assumes the future looks like the past."),
        learn=[{"title": "From factors to a chance", "text": "Logistic regression turns your columns into a chance between 0% and 100% for each row."},
               {"title": "From a chance to yes/no", "text": f"We pick a bar (here {thr_val:.2f}): rows above it are flagged. Moving the bar trades missed cases against false alarms."},
               {"title": "Test on unseen rows", "text": "We hide 30% of rows while learning and check the model on them, so the scores show how it would do on new cases."}],
        charts=[c_roc, c_cm, c_dr], tables=[t_tbl], warnings=warnings, code=code, data=scored,
        metrics={"auc": auc, "auc_rf": auc_rf, "precision": precision, "recall": recall, "accuracy": accuracy,
                 "baseline_accuracy": baseline, "threshold": thr_val, "positive_rate": float(rate), "rows_used": int(len(y))},
        shareable={"target": target, "positive": str(pos), "auc": round(auc, 3), "auc_random_forest": round(auc_rf, 3),
                   "precision": round(precision, 3), "recall": round(recall, 3),
                   "drivers": [d[2] for d in drivers[:6]]},
    )
