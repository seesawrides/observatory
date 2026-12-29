"""
What lies inside each day, packed for the page.

A day is drawn as a solar system: the market is its sun, India VIX the sun's
corona, nine sectors its planets, the companies its dust, the rupee and the RBI
rate its outer rings, and inflation and growth two far worlds. This module turns
the stored series into compact arrays the page can read one day at a time.

  sessions   one column per index session, from about a year before the first
             day shown, so that paths and rings have their history
  pairs      how alike each two sectors moved, for each day shown
  crowd      every company of each day shown: who, how far it moved, and how
             closely it had been moving with the market
  until      the last day the rupee and the rate were recorded; later days hold it
  slow       inflation by month and economic growth by quarter, never spread over
             the days: the month each figure begins in, the figure, when it came
             out (nothing if it was never published as a rate), and 1 if that was
             years later, in a series worked out again

Nothing is invented: a value that is missing stays missing (NONE), and slow
series hold their last published value until the next one.
"""

import base64
import json

import numpy as np
import pandas as pd

from observatory import companies as company_file
from observatory import complete_days, slow_series
from observatory.shared import FEWEST, WINDOW
from observatory.sources import tables
from observatory.sources.yahoo_india import SECTORS

HISTORY = 262        # sessions kept before the first day shown: a year for the rings
NONE = -32768
SLOW = {"cpi_inflation_pct": "inflation", "gdp_growth_real_pct": "growth"}


def moves(levels):
    """Change since the last recorded level; no change is claimed on a day without one."""
    return levels / levels.ffill().shift(1) - 1


def held(series, sessions):
    """The last published value on each session."""
    series = series.dropna()
    return series.reindex(series.index.union(sessions)).ffill().reindex(sessions)


def binding(returns, market):
    """Correlation with the market over the last WINDOW sessions."""
    return returns.rolling(WINDOW, min_periods=FEWEST).corr(market)


def whole(values, scale, kind="i2"):
    """Rounded to whole numbers of 1/scale, with NONE where there is no value."""
    scaled = np.asarray(values, dtype=float) * scale
    assert not (np.abs(scaled[~np.isnan(scaled)]) > 32767).any(), "a value does not fit"
    return np.where(np.isnan(scaled), NONE, np.round(np.nan_to_num(scaled))).astype(kind)


def packed(array):
    return base64.b64encode(np.ascontiguousarray(array).tobytes()).decode()


def per_session(raw):
    """Everything known per session: market and sector moves, bindings, fear, rupee and rate."""
    market = pd.Series(raw["close"].to_numpy(float), index=pd.to_datetime(raw["timestamp"]).dt.tz_localize(None))
    prices = tables.load("yahoo_india").pivot(index="date", columns="series", values="close").reindex(market.index)
    sectors = moves(prices[list(SECTORS)])
    ours = moves(market)

    until = {}

    def slow(ring, series, *names):
        """The first source's figures, and the next one's for the days after they end."""
        found = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
        for name in names:
            try:
                table = tables.load(name)
            except FileNotFoundError:   # a file that never arrived costs its own ring, not the day
                continue
            more = table[table["series"] == series].set_index("date")["value"].dropna()
            found = pd.concat([found, more[more.index > found.index.max()]]) if len(found) else more
        if len(found):
            until[ring] = str(found.index.max().date())
        return held(found, market.index)

    return {
        "market": ours, "sectors": sectors,
        "bound": sectors.apply(binding, market=ours),
        "fear": prices["india_vix"],
        "rupee": slow("rupee", "inr_per_usd", "frb_h10", "ecb"),
        "rate": slow("rate", "policy_rate_india", "bis"),
        "until": until,
    }


def slow_figures(path=slow_series.FIGURES):
    """
    {"inflation": [["2012-01", 6.26, "2015-02-12", 1], ...], "growth": [...]}, oldest first, or
    nothing without the file.
    """
    try:
        table = pd.read_csv(path, dtype={"period": str, "published": str}).fillna({"published": ""})
    except FileNotFoundError:
        return {}
    table = table.sort_values("period")
    return {name: [[row.period[:7], row.value, row.published, int(row.restated)]
                   for row in table[table["series"] == series].itertuples()] for series, name in SLOW.items()}


def pairs(sectors, dates):
    """Correlation of every two sectors over the last WINDOW sessions, x100."""
    corner = np.triu_indices(len(SECTORS), 1)
    where = sectors.index.get_indexer(pd.to_datetime(dates))
    lines = [sectors.iloc[max(0, i - WINDOW + 1):i + 1].corr(min_periods=FEWEST).to_numpy()[corner] for i in where]
    return np.round(np.nan_to_num(np.array(lines)) * 100).astype("i1")


def crowd(companies, dates):
    """
    One block per day, back to back in base64: company numbers (u2), moves in
    0.01% (i2), closeness to the market x100 (i1). Each block is padded to three
    bytes, so that a day can be decoded on its own. Returns (text, counts).
    """
    at = {d: i for i, d in enumerate(companies["dates"].tolist())}
    parts, counts = [], []
    for date in dates:
        i = at.get(date)
        a, b = (0, 0) if i is None else companies["start"][i:i + 2]
        block = b"".join(companies[key][a:b].astype(kind).tobytes()
                         for key, kind in (("company", "<u2"), ("move", "<i2"), ("bond", "i1")))
        parts.append(block + b"\0" * (-len(block) % 3))
        counts.append(int(b - a))
    return base64.b64encode(b"".join(parts)).decode(), counts


# What the page is given before anything inside the days has been downloaded.
NOTHING = {"sectors": [], "sessions": [], "series": "", "pairs": "", "usualFear": None,
           "counts": [], "companies": [], "leftOut": {}, "slow": {}, "until": {}}


def pack(found, companies, shown, left_out, slow):
    """({what goes in the page's data}, crowd text) for the days shown."""
    sessions = found["market"].index
    begin = max(0, sessions.get_loc(pd.Timestamp(shown[0])) - HISTORY)
    cut = {key: value.iloc[begin:] for key, value in found.items() if key != "until"}
    rows = np.vstack([whole(cut["market"], 1e4), whole(cut["sectors"].T, 1e4), whole(cut["bound"].T, 1e3),
                      whole(cut["fear"], 100), whole(cut["rupee"], 100), whole(cut["rate"], 100)])
    text, counts = crowd(companies, shown)
    return {
        "sectors": list(SECTORS.values()),
        "sessions": [f"{d:%Y-%m-%d}" for d in sessions[begin:]],
        "series": packed(rows.astype("<i2")),
        "pairs": packed(pairs(found["sectors"], shown)),
        "usualFear": round(float(found["fear"].loc[shown[0]:].median()), 1),
        "counts": counts, "companies": companies["names"].tolist(), "leftOut": left_out, "slow": slow,
        "until": found["until"],
    }, text


def build(raw, dates):
    """
    ({what goes in the page's data}, crowd text, the dates shown) for the wanted dates. Before the
    first download is complete, every date is shown and nothing lies inside.
    """
    companies = company_file.load()
    try:
        with open(complete_days.DAYS, encoding="utf-8") as f:
            days = json.load(f)
        found = per_session(raw)
    except FileNotFoundError:
        companies = None
    if companies is None:
        return NOTHING, "", list(dates)
    complete = set(days["complete"])
    shown = [date for date in dates if date in complete]
    return *pack(found, companies, shown, days["left_out"], slow_figures()), shown
