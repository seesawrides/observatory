"""
What the loaders store: for each source, a long table (date, series, value) in
data/external/<source>/<source>.csv, and what was downloaded in raw/ beside it.
"""

import os

import pandas as pd

from observatory.shared import EXTERNAL, replacing
from observatory.sources.download import Blocked

COLUMNS = ["date", "series", "value"]


def path(source):
    return os.path.join(EXTERNAL, source, f"{source}.csv")


def raw(source, *names):
    return os.path.join(EXTERNAL, source, "raw", *names)


def load(source):
    """A stored table. FileNotFoundError if the source has never been fetched."""
    return pd.read_csv(path(source), parse_dates=["date"])


def long_table(rows):
    """A table from (date, series, value) rows, sorted. Blank values stay."""
    table = pd.DataFrame(rows, columns=COLUMNS)
    table["date"] = pd.to_datetime(table["date"], format="mixed")
    table["value"] = pd.to_numeric(table["value"], errors="coerce")
    if table.duplicated(["series", "date"]).any():
        raise ValueError("more than one value for the same series and date")
    return table.sort_values(["series", "date"]).reset_index(drop=True)


def need(table, wanted, where):
    """Fail if a series that should be in a file is not."""
    absent = sorted(set(wanted) - set(table["series"]))
    if absent:
        raise ValueError(f"series not found in {where}: {', '.join(absent)}")
    return table


def merge(old, new):
    """New values win; rows only the old table has are kept."""
    both = pd.concat([x for x in (old, new) if x is not None and len(x)], ignore_index=True)
    both = both.drop_duplicates(["series", "date"], keep="last")
    return both.sort_values(["series", "date"]).reset_index(drop=True)


def save(table, source):
    """Store a table. A source can quietly drop history: then the longer copy is kept beside it."""
    target = path(source)
    if os.path.exists(target) and len(table) < (stored := len(pd.read_csv(target, usecols=[0]))):
        print(f"WARNING: {source} shrank from {stored} to {len(table)} rows; previous copy kept")
        os.replace(target, target + ".previous")
    with replacing(target) as f:
        table.to_csv(f, index=False)
    print(f"  {source}: {len(table):,} rows")


def update(source, datasets):
    """
    Store one table made of several independent datasets, {label: function returning rows}.

    A dataset that fails is reported and skipped; the others, and every row stored on an earlier
    run, are kept. A refusal stops the loader, but what was already fetched is still stored.
    """
    stored = load(source) if os.path.exists(path(source)) else None
    fetched, failed, refusal = [], [], None
    for label, fetch in datasets.items():
        try:
            table = long_table(fetch()).dropna(subset=["value"])
            if table.empty:
                raise ValueError("no rows")
            fetched.append(table)
        except Blocked as e:
            refusal = e
            break
        except Exception as e:      # whatever one dataset does, the others are stored
            print(f"  {label}: {type(e).__name__}: {str(e)[:200]}")
            failed.append(label)
    if fetched:
        save(merge(stored, pd.concat(fetched, ignore_index=True)), source)
    if failed:
        print("  not stored:", ", ".join(failed))
    if refusal:
        raise refusal
    if not fetched:
        raise RuntimeError("no dataset could be fetched")
