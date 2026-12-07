"""FORECAST: What will the next periods look like?  (Added for recharge-style data)

Totals per day/week/month, a Holt-Winters model (trend + repeating seasons),
a likely range, a back-test on recent history, and the chance of hitting a target.
"""
from __future__ import annotations

import warnings as _w

import numpy as np
import pandas as pd
from scipy import stats
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from .. import charts as ch
from ..narrate import num, pct
from .base import CODE_HEADER, NotReady, Result, cols_by_role

ID = "forecast"
TAG = "FORECAST"
QUESTION = "What will the next few weeks or months look like?"
GETS = "A forecast with a likely range, and the chance of hitting your target."

FREQS = {"day": ("D", 7, "day"), "week": ("W-MON", 52, "week"), "month": ("MS", 12, "month")}


def fields(profile):
    dates = cols_by_role(profile, "date")
    nums = cols_by_role(profile, "number")
    v = next((c for c in nums if any(w in c.lower() for w in ("amount", "sales", "revenue", "recharge", "value", "total", "qty"))),
             nums[0] if nums else None)
    return [
        {"name": "date", "label": "Date column", "kind": "column", "roles": ["date"], "default": dates[0] if dates else None},
        {"name": "value", "label": "What to forecast (total of)", "kind": "column", "roles": ["number"], "default": v,
         "optional": True, "help": "Leave empty to forecast the number of rows (e.g. number of orders)."},
        {"name": "every", "label": "Forecast by", "kind": "choice", "options": ["auto", "day", "week", "month"], "default": "auto"},
        {"name": "ahead", "label": "How many periods ahead?", "kind": "number", "default": None, "optional": True},
        {"name": "target", "label": "Target for that whole period (optional)", "kind": "number", "default": None, "optional": True},
    ]


def check(profile):
    if not cols_by_role(profile, "date"):
        return False, ("Needs a date column (like Date or Month). To see it work, add the practice file "
                       "samples\\practice_daily_revenue.csv from the Samajh folder.")
    return True, "Uses a date column and a number to total up."


def run(df: pd.DataFrame, params: dict, profile: dict, view_code: str) -> Result:
    dcol = params.get("date")
    vcol = params.get("value") or None
    if not dcol:
        raise NotReady("Pick the date column.")
    d = df[[dcol] + ([vcol] if vcol else [])].dropna(subset=[dcol])
    span = (d[dcol].max() - d[dcol].min()).days
    # how often do the dates come? (daily, weekly or monthly data)
    gaps = pd.Series(sorted(d[dcol].dt.normalize().unique())).diff().dt.days.dropna()
    gap = float(gaps.median()) if len(gaps) else 1.0
    native = "day" if gap <= 1.5 else "week" if gap <= 8 else "month"
    order = ["day", "week", "month"]
    every = params.get("every", "auto")
    if every in ("auto", None, ""):
        every = native
        if native == "day":
            every = "month" if span > 730 else "week" if span > 180 else "day"
        elif native == "week" and span > 730:
            every = "month"
    elif order.index(every) < order.index(native):
        raise NotReady(f"Your dates come once a {native}, so you can forecast by {native}"
                       + (" or month." if native != "month" else "."))
    freq, season_len, word = FREQS[every]
    g = d.groupby(pd.Grouper(key=dcol, freq=freq))
    ts = (g[vcol].sum() if vcol else g.size()).astype(float)
    what = f"total “{vcol}”" if vcol else "number of rows"
    warnings = []

    # drop an incomplete last period (only when adding up finer dates, e.g. days into months)
    if order.index(native) < order.index(every):
        step = {"day": pd.Timedelta(days=1), "week": pd.Timedelta(days=7)}[native]
        period_end = (ts.index[-1] + pd.tseries.frequencies.to_offset(freq)) - pd.Timedelta(days=1)
        if d[dcol].max().normalize() + step <= period_end.normalize() + pd.Timedelta(days=1) - pd.Timedelta(seconds=1):
            ts = ts.iloc[:-1]
            warnings.append(f"The last {word} wasn't complete yet, so it was left out.")
    if len(ts) < 8:
        need = {"day": "8 days", "week": "8 weeks", "month": "8 months"}[every]
        raise NotReady(f"A forecast by {word} needs at least {need} of history; you have {len(ts)} {word}s. "
                       "Add more history" + (", or try a shorter period." if every != native else "."))

    seasonal = len(ts) >= 2 * season_len + 2
    if not seasonal:
        warnings.append(f"Not enough history to learn a repeating {('weekly' if every == 'day' else 'yearly')} pattern "
                        f"(needs {2 * season_len} {word}s), so only the trend is used.")
    ahead = params.get("ahead")
    ahead = int(ahead) if ahead not in (None, "", 0) else {"day": 28, "week": 8, "month": 6}[every]

    def fit(series):
        with _w.catch_warnings():
            _w.simplefilter("ignore")
            return ExponentialSmoothing(series, trend="add", damped_trend=True,
                                        seasonal="add" if seasonal else None,
                                        seasonal_periods=season_len if seasonal else None,
                                        initialization_method="estimated").fit()

    # back-test on the most recent stretch
    hold = max(2, min(ahead, len(ts) // 5))
    bt = fit(ts.iloc[:-hold]).forecast(hold)
    actual = ts.iloc[-hold:]
    mape = float((np.abs(bt.values - actual.values) / np.maximum(np.abs(actual.values), 1e-9)).mean())

    model = fit(ts)
    fc = model.forecast(ahead)
    # likely range: simulate 500 possible futures from the fitted model
    try:
        with _w.catch_warnings():
            _w.simplefilter("ignore")
            try:  # statsmodels 0.15+
                sims = model.simulate(ahead, repetitions=500, error="add", anchor="end", rng=np.random.default_rng(42))
            except TypeError:  # statsmodels 0.14
                sims = model.simulate(ahead, repetitions=500, error="add", anchor="end", random_state=np.random.RandomState(42))
        sims = np.asarray(sims)
        if sims.ndim == 1:
            sims = sims.reshape(-1, 1)
        lo, hi = np.percentile(sims, 2.5, axis=1), np.percentile(sims, 97.5, axis=1)
        totals = sims.sum(axis=0)
    except Exception:  # noqa: BLE001 - fall back to a simple widening band
        resid_sd = float(np.std(model.resid, ddof=1))
        band = 1.96 * resid_sd * np.sqrt(np.arange(1, ahead + 1))
        lo, hi = fc.values - band, fc.values + band
        totals = np.random.default_rng(42).normal(float(fc.sum()), resid_sd * np.sqrt(ahead), 500)
    total = float(fc.sum())
    total_lo, total_hi = float(np.percentile(totals, 2.5)), float(np.percentile(totals, 97.5))
    recent = float(ts.iloc[-ahead:].sum()) if len(ts) >= ahead else float("nan")
    change = total / recent - 1 if recent and not np.isnan(recent) else float("nan")

    target = params.get("target")
    target_sentence = ""
    chance = None
    if target not in (None, ""):
        target = float(target)
        chance = float((totals >= target).mean())
        target_sentence = (f" Your target for the whole {ahead} {word}s is {num(target)}; "
                           f"the chance of reaching it is {('about ' + pct(chance)) if 0.01 < chance < 0.99 else ('over 99%' if chance >= 0.99 else 'under 1%')}.")

    f, ax = ch.fig(7.0, 3.4)
    show = ts.iloc[-max(4 * ahead, 3 * season_len if seasonal else 24):]
    ax.plot(show.index, show.values, color=ch.INK, lw=1.8, label="Actual")
    line_x = [show.index[-1]] + list(fc.index)
    ax.plot(line_x, [show.values[-1]] + list(fc.values), color=ch.TEAL, lw=2.2, label="Forecast")
    ax.fill_between(fc.index, lo, hi, color=ch.TEAL, alpha=0.18, label="Likely range (95%)")
    ax.set_ylabel(what[0].upper() + what[1:] + f" per {word}")
    ch.date_axis(ax)
    ch.money_axis(ax)
    ax.legend(fontsize=8, loc="upper left")
    c1 = ch.to_chart(f, f"Forecast for the next {ahead} {word}s", "Line chart of history and forecast with a shaded range",
                     "The shaded band is where the real numbers will most likely fall, based on 500 simulated futures. It widens the further ahead we look.")
    rows = [[str(i.date()), v, f"{l:,.0f} to {u:,.0f}"] for i, v, l, u in zip(fc.index, fc.values, lo, hi)]
    from .base import table
    t1 = table("Forecast by period", [word.title(), "Forecast", "Likely range (95%)"], rows)

    summary = (f"Over the next {ahead} {word}s we expect a {what} of about {num(total)} "
               f"(likely between {num(total_lo)} and {num(total_hi)})"
               + (f", {pct(abs(change))} {'more' if change > 0 else 'less'} than the last {ahead} {word}s" if not np.isnan(change) else "")
               + f". When we tested the method on the most recent {hold} {word}s (pretending we didn't know them), "
               f"it was typically off by {pct(mape)}."
               + (f" It includes a repeating {'weekly' if every == 'day' else 'yearly'} pattern." if seasonal else "")
               + target_sentence)
    code = CODE_HEADER + view_code + "\n" + f'''
from statsmodels.tsa.holtwinters import ExponentialSmoothing
df[{dcol!r}] = pd.to_datetime(df[{dcol!r}])
ts = df.groupby(pd.Grouper(key={dcol!r}, freq={freq!r}))[{(vcol or dcol)!r}].{"sum" if vcol else "size"}().astype(float)
model = ExponentialSmoothing(ts, trend="add", damped_trend=True,
                             seasonal={"'add'" if seasonal else None}, seasonal_periods={season_len if seasonal else None}).fit()
print(model.forecast({ahead}))
'''
    return Result(
        recipe=ID, tag=TAG,
        headline=f"About {num(total)} expected over the next {ahead} {word}s"
        + (f" ({'+' if change > 0 else '−'}{pct(abs(change))} vs the last {ahead})" if not np.isnan(change) else ""),
        summary=summary,
        todo="Use the likely range, not just the single line, when setting targets or stock levels. Re-run every period as new data arrives.",
        limits=("A forecast assumes the future behaves like the past. It can't see one-off events (a price change, a holiday "
                "that moves, a competitor offer) unless they repeat in the history."),
        learn=[{"title": "Add up by period", "text": f"We total the {what} for every {word}."},
               {"title": "Find trend and repeating pattern", "text": "The model learns the general direction and any pattern that repeats (like weekends or year-end)."},
               {"title": "Test on the recent past", "text": "We hide the latest periods, forecast them, and compare with what really happened. That tells you how much to trust it."}],
        charts=[c1], tables=[t1], warnings=warnings, code=code,
        metrics={"total": total, "total_range": [total_lo, total_hi], "mape": mape, "ahead": ahead, "every": every, "seasonal": seasonal, "chance": chance},
        shareable={"forecast_total": round(total), "periods_ahead": ahead, "period": every,
                   "typical_error": round(mape, 3), "change_vs_recent": None if np.isnan(change) else round(change, 3)},
    )
