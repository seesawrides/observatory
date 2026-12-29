"""
The NIFTY 500, from Yahoo Finance: the one series every measure of the market is worked out from.

It is kept in data/raw_ohlcv.csv, which only grows: rows are added and revised, never removed. Every
row records where it came from ("source"). The primary ticker sets the price level. Rows from
anywhere else are merged only if they agree with it on the dates both have (see merge).

Yahoo's terms forbid automated access; using it is the project owner's choice (see README.md).

Run: .venv/bin/python -m observatory.sources.nifty_500 [--refetch]
"""

import argparse
import os
import sys

import pandas as pd

from observatory.shared import DATA, last_settled_day, replacing

FILE = os.path.join(DATA, "raw_ohlcv.csv")
PRIMARY_TICKER = "^CRSLDX"
FALLBACK_TICKER = "^NSE500"
TICKERS = (PRIMARY_TICKER, FALLBACK_TICKER)
RAW_COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]
REVISION_DAYS = 5  # re-fetch this many calendar days before the last stored date
SOURCE_COLUMN = "source"  # kept out of RAW_COLUMNS, which are all numeric after timestamp
STORE_COLUMNS = RAW_COLUMNS + [SOURCE_COLUMN]
FALLBACK_TOLERANCE = 0.005  # non-primary closes must be within 0.5% of primary ones


class SourceMismatchError(RuntimeError):
    """A non-primary fetch could not be verified against the stored primary data."""


def normalise(df):
    """
    Bring a yfinance-style frame (or an already-normalised one) to the raw
    schema: timestamp (UTC midnight of the trading date), open, high, low,
    close, volume, source. Sorted, one row per date, rows without a close
    dropped. A missing source stays missing; it is never assumed.
    """
    if df is None or len(df) == 0:
        return pd.DataFrame(columns=STORE_COLUMNS)

    df = df.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(1)
    df.columns = [str(c).lower() for c in df.columns]

    if "timestamp" not in df.columns:
        df = df.reset_index()
        df.columns = [str(c).lower() for c in df.columns]
        for candidate in ("date", "datetime", "index"):
            if candidate in df.columns:
                df = df.rename(columns={candidate: "timestamp"})
                break

    ts = pd.to_datetime(df["timestamp"])
    if getattr(ts.dt, "tz", None) is not None:
        # Keep the exchange-local trading date; drop the clock time and zone.
        ts = ts.dt.tz_localize(None)
    df["timestamp"] = ts.dt.normalize().dt.tz_localize("UTC")

    if "volume" not in df.columns:
        df["volume"] = float("nan")
    for col in RAW_COLUMNS[1:]:
        if col not in df.columns:
            df[col] = float("nan")
        df[col] = pd.to_numeric(df[col], errors="coerce").astype(float)

    if SOURCE_COLUMN not in df.columns:
        df[SOURCE_COLUMN] = None
    df[SOURCE_COLUMN] = df[SOURCE_COLUMN].astype(object).where(df[SOURCE_COLUMN].notna(), None)

    df = df[STORE_COLUMNS].dropna(subset=["close"])
    df = df.sort_values("timestamp")
    df = df.drop_duplicates(subset="timestamp", keep="last")
    return df.reset_index(drop=True)


def fetch(start=None, tickers=TICKERS):
    """
    Fetch daily OHLCV from Yahoo Finance via yfinance.

    start: first date to fetch (str or Timestamp). None means the earliest
    available date. There is no end date: the fetch runs to the latest bar,
    and today's bar is dropped if the session may not have closed yet.

    Tries each ticker in order and returns the first non-empty result, in the
    raw schema. Returns None if every ticker fails.
    """
    import yfinance as yf

    for ticker in tickers:
        print(f"Fetching {ticker} from {start or 'earliest available'}...")
        try:
            if start is None:
                raw = yf.download(ticker, period="max", auto_adjust=True,
                                  progress=False, actions=False)
            else:
                raw = yf.download(ticker, start=pd.Timestamp(start).strftime("%Y-%m-%d"),
                                  auto_adjust=True, progress=False, actions=False)
        except Exception as e:  # network errors, API changes, rate limits
            print(f"Failed to fetch {ticker}: {e}")
            continue
        df = normalise(raw)
        df = df[df["timestamp"].dt.tz_localize(None) <= last_settled_day()].reset_index(drop=True)
        df[SOURCE_COLUMN] = ticker
        if not df.empty:
            print(f"Fetched {len(df)} row(s) from {ticker}.")
            return df
        print(f"No rows returned for {ticker}.")
    return None


def load(path=FILE):
    """Load the raw store, or return None if it does not exist."""
    if not os.path.exists(path):
        return None
    df = pd.read_csv(path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return normalise(df)


def save(table, path=FILE):
    with replacing(path) as f:
        table.to_csv(f, index=False)


def _verify_non_primary(existing, new):
    """
    Guard for rows that did not come from the primary ticker.

    Their closes must be within FALLBACK_TOLERANCE of primary-sourced closes on
    every date both have, and there must be at least one such date. Otherwise
    SourceMismatchError. Returns `new` without the non-primary rows that would
    overwrite a stored row from a different source.
    """
    if new[SOURCE_COLUMN].isna().any():
        raise SourceMismatchError("Refusing rows with no source ticker recorded.")

    is_other = new[SOURCE_COLUMN] != PRIMARY_TICKER
    if not is_other.any():
        return new

    other = new[is_other]
    names = ", ".join(sorted({str(s) for s in other[SOURCE_COLUMN]}))
    primary = existing[existing[SOURCE_COLUMN] == PRIMARY_TICKER]
    both = primary.merge(other, on="timestamp", suffixes=("_primary", "_other"))
    if both.empty:
        raise SourceMismatchError(
            f"Refusing rows from {names}: no date overlaps stored {PRIMARY_TICKER} "
            "rows, so the price level cannot be checked.")

    gap = (both["close_other"] / both["close_primary"] - 1).abs()
    bad = gap > FALLBACK_TOLERANCE
    if bad.any():
        worst = gap.idxmax()
        raise SourceMismatchError(
            f"Refusing rows from {names}: close differs from {PRIMARY_TICKER} by more than "
            f"{FALLBACK_TOLERANCE:.1%} on {int(bad.sum())} of {len(both)} shared date(s), "
            f"worst {gap[worst]:.2%} on {both.loc[worst, 'timestamp']:%Y-%m-%d}.")

    # A fallback row may revise an earlier row from the same ticker, nothing else.
    stored_source = dict(zip(existing["timestamp"], existing[SOURCE_COLUMN]))
    keep = [not other_row or ts not in stored_source or stored_source[ts] == src
            for ts, src, other_row in zip(new["timestamp"], new[SOURCE_COLUMN], is_other)]
    return new[keep]


def merge(existing, new):
    """
    Merge new rows into the existing store. Where a date exists in both, the
    new (most recently fetched) value wins. No existing date is ever removed.
    Returns (merged, rows_added, rows_revised).

    Exception for rows not from the primary ticker: they are verified against
    the stored primary rows first (SourceMismatchError if they do not match)
    and never overwrite a row from another source. With an empty store there
    is nothing to verify against, so they are accepted and labelled.
    """
    new = normalise(new)
    if existing is None or existing.empty:
        return new, len(new), 0

    existing = normalise(existing)
    new = _verify_non_primary(existing, new)
    merged = pd.concat([existing, new], ignore_index=True)
    merged = merged.sort_values("timestamp", kind="stable")
    merged = merged.drop_duplicates(subset="timestamp", keep="last").reset_index(drop=True)

    missing = set(existing["timestamp"]) - set(merged["timestamp"])
    if missing:  # cannot happen by construction; refuse to write if it ever does
        raise RuntimeError(f"Merge would delete {len(missing)} stored row(s); refusing.")

    overlap = existing.merge(new, on="timestamp", suffixes=("_old", "_new"))
    revised = 0
    if not overlap.empty:
        changed = pd.Series(False, index=overlap.index)
        for col in RAW_COLUMNS[1:]:
            a, b = overlap[f"{col}_old"], overlap[f"{col}_new"]
            changed |= ~((a == b) | (a.isna() & b.isna()))
        revised = int(changed.sum())

    return merged, len(merged) - len(existing), revised


def update(path=FILE, fetcher=None, refetch=False):
    """
    Bring the raw store up to date.

    With no store, or with refetch: fetch the full history. With a store: fetch
    from (last primary-sourced date - REVISION_DAYS) to catch late revisions, so
    that a fallback fetch always overlaps primary rows; then merge and write
    atomically. If the fetch fails, returns nothing or cannot be verified, the
    store is left untouched. Returns the store (None if there is none and the
    fetch failed).
    """
    fetcher = fetcher or fetch  # resolved at call time, not import time
    existing = load(path)

    if existing is None or existing.empty:
        print(f"{path} not found. Fetching full history.")
        start = None
    elif refetch:
        start = None
    else:
        primary = existing[existing[SOURCE_COLUMN] == PRIMARY_TICKER]
        anchor = primary if not primary.empty else existing
        start = anchor["timestamp"].max() - pd.Timedelta(days=REVISION_DAYS)

    new = fetcher(start=start)
    if new is None or len(new) == 0:
        print("Fetch returned no data. Raw store unchanged.")
        return existing

    try:
        merged, added, revised = merge(existing, new)
    except SourceMismatchError as e:
        print(f"{e} Raw store unchanged.")
        return existing
    save(merged, path)

    print(f"Raw store: {added} row(s) added, {revised} row(s) revised.")
    print(f"Raw store: first date {merged['timestamp'].min():%Y-%m-%d}, "
          f"last date {merged['timestamp'].max():%Y-%m-%d}, {len(merged)} rows.")
    return merged


def main(argv=None):
    """Update the store; fail if Yahoo gave nothing, so that it is asked again."""
    parser = argparse.ArgumentParser(description="Update the NIFTY 500 history.")
    parser.add_argument("--refetch", action="store_true", help="fetch the whole history again")
    args = parser.parse_args(argv)
    answered = []

    def fetcher(start=None):
        answered.append(fetch(start))
        return answered[-1]

    update(fetcher=fetcher, refetch=args.refetch)
    if not answered or answered[0] is None:
        sys.exit("Yahoo gave no index data")


if __name__ == "__main__":
    main()
