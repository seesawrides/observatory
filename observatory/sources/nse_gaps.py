"""
Trading sessions that the main sources lack, from other public copies of NSE's
daily files.

A hole shows itself: each daily file carries every share's previous close, so
when those do not match the last file's closes, a session is missing between
the two. That finds special weekend sessions no source mentioned, and proves
afterwards that a hole was filled with the right day. The candidates are then
asked for by date. Nothing is estimated: a day no copy has stays missing.

  companies      the day's price file, in raw/companies/, which nse_archive reads
  index closes   NIFTY 500, India VIX and the sectors, added to the Yahoo tables
                 where Yahoo has no close. If a day has no file of its own, its
                 close is the next session's close less that file's "Points
                 Change", which is how NSE states the previous close.
  actions        bonus and rights issues, splits and demergers, since the list in
                 by_hand/corporate_actions.csv ends

The copies have no data licence of their own; see README.md. NSE's site
is never asked. Files are only read, never run.

Run after the index and the archive: .venv/bin/python -m observatory.sources.nse_gaps
"""

import json
import os
import re
import threading
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from observatory import by_hand
from observatory.shared import EXTERNAL, FIRST_DAY, replacing
from observatory.sources import download, nifty_500, nse_archive, tables, yahoo_india

SOURCE = "nse_gaps"
FOLDER = os.path.join(EXTERNAL, SOURCE)
RAW = "https://raw.githubusercontent.com/"
POWERNSE = RAW + "inquilabee/powernse/main/nse-data/raw/"
RECENT = RAW + "anujbansalai/ansh0011/main/data/"
HISTORY = RAW + "Harikrish0406/nse-equity-bhavcopy-archive/main/raw/"
UDIFF_FROM = pd.Timestamp("2024-07-08")     # NSE's file changed its layout
ACTIONS = os.path.join(FOLDER, "actions.csv")
CHANGES_PRICE = re.compile(r"bonus|rights|split|sub-?div|de-?merger|spin|scheme|arr?angement|amalgam|consolidat"
                           r"|capital reduction", re.I)
FILLED = "NSE"                              # what filled rows say in the raw store

AT_ONCE = 4             # downloads under way at a time
MATCHING = 0.5          # share of previous closes that must agree between neighbours
MIN_SHARES = 1000       # fewer ordinary shares than this is a broken file
THIN = 0.6              # rows, as a share of the days around it
# A copy may get a recent day later; an older one it lacks, it will not get.
STILL_COMING, ASK_AGAIN = timedelta(days=40), timedelta(hours=12)

NIFTY500 = "nifty_500"
# NSE renamed its indices in 2013 and 2015.
INDICES = {"nifty 500": NIFTY500, "cnx 500": NIFTY500, "s&p cnx 500": NIFTY500, "india vix": "india_vix"}
INDICES |= {f"{brand} {name.lower()}": series
            for series, name in yahoo_india.SECTORS.items() for brand in ("nifty", "cnx")}


def company_urls(day):
    """Where a day's price file may be, best first: [(url, file extension)]."""
    month = day.strftime("%b").upper()
    old = (f"legacy/{day:%Y}/cm{day:%d}{month}{day:%Y}bhav.csv.zip" if day < UDIFF_FROM else
           f"udiff/{day:%Y}/BhavCopy_NSE_CM_0_0_0_{day:%Y%m%d}_F_0000.csv.zip")
    return [(f"{POWERNSE}bhavcopy/{day:%Y}/{day:%Y-%m-%d}.csv", ".csv"),
            (f"{RECENT}sec_bhavdata_full_{day:%d%m%Y}.csv", ".csv"), (HISTORY + old, ".csv.zip")]


class Asked:
    """Which addresses answered "no such file", so that they are not asked every time."""

    def __init__(self, path, now=None):
        self.path, self.now, self.lock = path, now or datetime.now(timezone.utc), threading.Lock()
        try:
            with open(path, encoding="utf-8") as f:
                self.absent = json.load(f)
        except (OSError, ValueError):
            self.absent = {}

    def skip(self, url, day):
        when = self.absent.get(url)
        if when is None:
            return False
        recent = self.now.replace(tzinfo=None) - day < STILL_COMING
        return not recent or self.now - datetime.fromisoformat(when) < ASK_AGAIN

    def note(self, url):
        """Kept at once, so that a run cut short does not ask it all again."""
        with self.lock:
            self.absent[url] = self.now.isoformat(timespec="seconds")
            with replacing(self.path) as f:
                json.dump(self.absent, f, indent=0)


def fetch(url, day, folder, filename, asked, get=download.download):
    """The path of the file, or None if this copy does not have it."""
    path = os.path.join(folder, "raw", filename)
    if os.path.exists(path):
        return path
    if asked.skip(url, day):
        return None
    try:
        return get(url, path)
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        asked.note(url)
        return None


# ---- companies ----

def shares(rows):
    return rows[rows["series"].astype(str) == "EQ"].astype({"symbol": str})


def neighbours(index):
    """
    [(session, the one before it, share of previous closes that agree, rows)],
    read from the cached archive a year at a time.
    """
    days = nse_archive.choose_days(index).sort_values("inside")
    out, before, before_day = [], None, None
    for year in sorted(days["named"].dt.year.unique()):
        rows = shares(nse_archive.load_days(days[days["named"].dt.year == year]))
        for day, table in rows.groupby("date", sort=True):
            table = table.drop_duplicates("symbol").set_index("symbol")
            agree = np.nan
            if before is not None:
                was = before.reindex(table.index)
                both = was.notna() & (table["prev_close"] > 0)
                if both.any():
                    agree = float(((table["prev_close"] / was - 1).abs()[both] < 1e-4).mean())
            out.append((day, before_day, agree, len(table)))
            before, before_day = table["close"], day
    return pd.DataFrame(out, columns=["day", "before", "agree", "rows"])


def candidates(found, sessions):
    """
    Dates to ask for: broken files, sessions the index had and the archive
    lacks, and every date between two neighbours whose closes do not match.
    """
    normal = found["rows"].rolling(21, center=True, min_periods=1).median()
    wanted = set(found.loc[found["rows"] < THIN * normal, "day"])
    whole = set(found["day"]) - wanted
    wanted |= {day for day in sessions if day not in whole}
    for row in found[found["agree"] < MATCHING].itertuples():
        wanted |= set(pd.date_range(row.before, row.day, inclusive="neither"))
    start = found["day"].min()
    return sorted(day for day in wanted if day >= start and day not in whole)


def sound(path, day):
    """Whether a file is that day's, and whole."""
    table = nse_archive.parse_file(path, "gaps")
    return table is not None and (table["date"] == day).all() and len(shares(table)) >= MIN_SHARES


def fill_companies(wanted, folder, asked, get=download.download):
    """Fetch the price file of each wanted date some copy has. Returns the dates filled."""
    def fill(day):
        for url, extension in company_urls(day):
            path = fetch(url, day, folder, f"companies/{day:%Y-%m-%d}{extension}", asked, get)
            if path is None:
                continue
            if sound(path, day):
                return True
            os.remove(path)         # a holiday's copy of the day before, or a broken file
            asked.note(url)
        return False

    with ThreadPoolExecutor(AT_ONCE) as pool:
        return [day for day, done in zip(wanted, pool.map(fill, wanted)) if done]


# ---- index closes ----

def read_closes(path, day):
    """{series: (close, previous close)} from one of NSE's daily index files."""
    table = pd.read_csv(path, encoding="utf-8-sig", skipinitialspace=True)
    table.columns = [str(c).strip() for c in table.columns]
    stamp = str(table["Index Date"].iloc[0]).strip()
    # Three files of April 2023 write the month first.
    if stamp not in (f"{day:%d-%m-%Y}", f"{day:%m-%d-%Y}"):
        raise ValueError(f"{path} is dated {stamp}")
    out = {}
    for name, close, change in zip(table["Index Name"], table["Closing Index Value"], table["Points Change"]):
        series = INDICES.get(str(name).strip().lower())
        close, change = pd.to_numeric(close, errors="coerce"), pd.to_numeric(change, errors="coerce")
        if series and close > 0:
            out[series] = (float(close), round(float(close - change), 2))
    return out


def missing_closes(sessions, have):
    """The sessions for which some series has no close. have: {series: dates with one}."""
    return [day for day in sessions if day >= pd.Timestamp(FIRST_DAY)
            and any(day not in dates for dates in have.values())]


def index_closes(wanted, sessions, folder, asked, get=download.download):
    """Rows (date, series, close) for the wanted sessions, from their own file or the next session's."""
    after = dict(zip(sessions, sessions[1:]))
    rows = []

    def closes(day):
        url = f"{POWERNSE}index_closes/{day:%Y}/{day:%Y-%m-%d}.csv"
        path = fetch(url, day, folder, f"index/{day:%Y-%m-%d}.csv", asked, get)
        try:
            return None if path is None else read_closes(path, day)
        except (ValueError, KeyError, IndexError) as e:     # another day's copy, or broken
            print(f"  not used: {e}")
            os.remove(path)
            asked.note(url)
            return None

    # The last whole session before the first one wanted: its closes are known,
    # so they show whether these files and the stored tables are on one level.
    lacking = set(wanted)
    known = [day for day in sessions if pd.Timestamp(FIRST_DAY) <= day < wanted[-1] and day not in lacking]
    days = ([known[-1]] if known else []) + list(wanted)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for day, own in zip(days, list(pool.map(closes, days))):
            if own is not None:
                rows += [(day, series, close) for series, (close, _) in own.items()]
            elif day in after and (following := closes(after[day])) is not None:
                rows += [(day, series, before) for series, (_, before) in following.items() if before > 0]
    return pd.DataFrame(rows, columns=["date", "series", "close"])


def add_closes(found, raw_path, yahoo_path):
    """Add closes the stored tables lack; a close they have is never replaced. Returns how many."""
    index = found[found["series"] == NIFTY500]
    stored = nifty_500.load(raw_path)
    rows = pd.DataFrame({"timestamp": index["date"], "close": index["close"], "source": FILLED})
    merged, added, _ = nifty_500.merge(stored, rows)
    if added:
        nifty_500.save(merged, raw_path)

    prices = pd.read_csv(yahoo_path, parse_dates=["date"])
    for series, new in found[found["series"] != NIFTY500].groupby("series"):
        old = prices[(prices["series"] == series) & prices["close"].notna()]
        new = new[["date", "close"]]
        shared = new[new["date"].isin(old["date"])]
        new = new[~new["date"].isin(old["date"])]
        if new.empty:
            continue
        if not yahoo_india.agrees(old, shared):
            print(f"  not stored: {series} (does not agree with the stored history)")
            continue
        prices = tables.merge(prices, new.assign(series=series))
        added += len(new)
    if added:
        nifty_500.save(prices, yahoo_path)
    return added


# ---- corporate actions ----

def read_actions(path):
    """{(symbol, date)} of the actions in one daily list that change a share's price."""
    try:
        with open(path, encoding="utf-8") as f:
            return {(row["symbol"], f"{datetime.strptime(row['exDate'], '%d-%b-%Y'):%Y-%m-%d}")
                    for row in json.load(f) if CHANGES_PRICE.search(row["subject"])}
    except (ValueError, KeyError, TypeError):       # a broken download, to be fetched again
        os.remove(path)
        return set()


def write_actions(sessions, folder, asked, get=download.download):
    """Keep what the exchange's lists since by_hand's list ends say in one file."""
    def one(day):
        path = fetch(f"{POWERNSE}corporate_actions/{day:%Y}/{day:%Y-%m-%d}.json", day, folder,
                     f"actions/{day:%Y-%m-%d}.json", asked, get)
        return set() if path is None else read_actions(path)

    newer = [day for day in sessions if day > pd.Timestamp(by_hand.ACTIONS_LISTED_UNTIL)]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        found = set().union(*pool.map(one, newer))
    table = pd.DataFrame(sorted(found, key=lambda pair: pair[::-1]), columns=["symbol", "date"])
    nifty_500.save(table, os.path.join(folder, "actions.csv"))
    return len(table)


def run(folder=FOLDER, get=download.download):
    asked = Asked(os.path.join(folder, "asked.json"))
    yahoo_path = tables.path(yahoo_india.SOURCE)
    found = neighbours(nse_archive.refresh_panel())
    stored = nifty_500.load()
    dates = set() if stored is None else set(stored["timestamp"].dt.tz_localize(None))
    filled = fill_companies(candidates(found, dates), folder, asked, get)
    sessions = sorted({*found["day"], *filled, *(d for d in dates if d >= found["day"].min())})
    print(f"  {len(filled)} more sessions of company prices from other copies")

    if stored is None or not os.path.exists(yahoo_path):
        return
    prices = tables.load(yahoo_india.SOURCE).dropna(subset=["close"])
    have = {series: set(prices.loc[prices["series"] == series, "date"]) for series in yahoo_india.TICKERS}
    wanted = missing_closes(sessions, {NIFTY500: dates, **have})
    if wanted:
        closes = index_closes(wanted, sessions, folder, asked, get)
        print(f"  {add_closes(closes, nifty_500.FILE, yahoo_path)} index closes added")
    # Last, because its file tells update.py that a first run was finished.
    print(f"  {write_actions(sessions, folder, asked, get)} newer corporate actions")


if __name__ == "__main__":
    run()
