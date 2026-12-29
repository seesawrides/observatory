"""
India VIX and the nine Nifty sector indices from Yahoo Finance, through yfinance.

Yahoo's terms forbid automated access; using it is the project owner's choice
(see README.md). A rate-limit answer stops the loader.

The whole history is fetched once. After that only recent days are asked for,
and they must agree with the days already stored, which catches a ticker that
has started to serve something else. A series with less than a year of history
is left out. History is merged: a row once stored is never deleted.

Run: .venv/bin/python -m observatory.sources.yahoo_india
"""

import os
import time

import pandas as pd

from observatory.shared import last_settled_day
from observatory.sources import nifty_500, tables
from observatory.sources.download import Blocked

SOURCE = "yahoo_india"
# series name -> (Yahoo ticker, what people call it)
TICKERS = {
    "india_vix": ("^INDIAVIX", "India VIX"),
    "nifty_bank": ("^NSEBANK", "Nifty Bank"),
    "nifty_psu_bank": ("^CNXPSUBANK", "Nifty PSU Bank"),
    "nifty_auto": ("^CNXAUTO", "Nifty Auto"),
    "nifty_metal": ("^CNXMETAL", "Nifty Metal"),
    "nifty_realty": ("^CNXREALTY", "Nifty Realty"),
    "nifty_energy": ("^CNXENERGY", "Nifty Energy"),
    "nifty_it": ("^CNXIT", "Nifty IT"),
    "nifty_fmcg": ("^CNXFMCG", "Nifty FMCG"),
    "nifty_pharma": ("^CNXPHARMA", "Nifty Pharma"),
}
SECTORS = {series: name.removeprefix("Nifty ") for series, (_, name) in TICKERS.items() if series != "india_vix"}
TOLERANCE = 0.005
PAUSE = 1.0
MIN_ROWS = 250      # Yahoo serves a single day for some indices
OVERLAP = pd.Timedelta(days=10)     # stored days asked for again
COLUMNS = ["date", "series", "open", "high", "low", "close", "volume"]


def fetch(ticker, start=None):
    """Daily rows from `start`, or the whole history."""
    import yfinance

    yfinance.config.debug.hide_exceptions = False   # so rate limits are visible
    period = {"period": "max"} if start is None else {"start": f"{start:%Y-%m-%d}"}
    out = nifty_500.normalise(yfinance.Ticker(ticker).history(auto_adjust=False, **period))
    if out.empty:
        raise ValueError("no rows")
    out["timestamp"] = out["timestamp"].dt.tz_localize(None)
    return out.rename(columns={"timestamp": "date"})


def agrees(old, new):
    """Whether most of the days both have show the same close."""
    both = old.merge(new, on="date", suffixes=("_old", "_new")).dropna(subset=["close_old", "close_new"])
    return len(both) > 0 and bool((both["close_new"] / both["close_old"] - 1).abs().median() <= TOLERANCE)


def run(fetcher=fetch, pause=PAUSE):
    stored = tables.load(SOURCE) if os.path.exists(tables.path(SOURCE)) else None
    frames, failed, refusal = [], [], None
    for series, (ticker, _) in TICKERS.items():
        kept = None if stored is None else stored[stored["series"] == series]
        recent = kept is not None and len(kept) >= MIN_ROWS
        try:
            table = fetcher(ticker, kept["date"].max() - OVERLAP if recent else None)
            table = table[table["date"] <= last_settled_day()]
        except Exception as e:      # whatever one index does, the others are stored
            if "RateLimit" in type(e).__name__ or "Too Many Requests" in str(e):
                refusal = Blocked("Yahoo is rate limiting; stopping.")
                break
            failed.append(f"{series} ({type(e).__name__})")
            continue
        finally:
            time.sleep(pause)
        if recent and not agrees(kept, table):
            failed.append(f"{series} (does not agree with the stored history)")
        elif len(table) + (0 if kept is None else len(kept)) < MIN_ROWS:
            failed.append(f"{series} (only {len(table)} day(s) available)")
        else:
            frames.append(table.assign(series=series)[COLUMNS])

    if frames:
        tables.save(tables.merge(stored, pd.concat(frames, ignore_index=True)), SOURCE)
    if failed:
        print("  not stored:", ", ".join(failed))
    if refusal:
        raise refusal
    if not frames:
        raise RuntimeError("no Yahoo series could be fetched")


if __name__ == "__main__":
    run()
