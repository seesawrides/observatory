"""
Every company of every day, from the exchange's daily price files.

Writes data/derived/companies.npz:

  dates           'YYYY-MM-DD', one per measured day from the first day shown
  start           len(dates) + 1 offsets into the three arrays below
  company         index into symbols and names
  move            that day's return, in steps of 0.01%
  bond            correlation with the NIFTY 500 over the last 60 sessions, x100
  symbols, names  one per company, after renames

Returns are close / previous close from the same row, so missing days do not
create false returns. NSE's previous close is NOT adjusted for splits, bonus
issues or demergers, so those days are left out: large ones are recognised by
their opening price (see suspect_jumps), the others are listed in
by_hand/corporate_actions.csv and the exchange's newer lists.

The universe on each day is the most traded stocks over the 60 sessions before
it, so it never uses the future and keeps stocks that were later delisted.

Which symbols are funds and which companies changed symbol are both worked out
from the archive itself (see company_facts), with short lists in by_hand/ for
what it cannot show, so every machine gets the same.

Run: .venv/bin/python -m observatory.companies
"""

import hashlib
import os
import re

import numpy as np
import pandas as pd

from observatory import by_hand, names
from observatory.shared import DERIVED, FEWEST, FIRST_DAY, WINDOW, replacing
from observatory.sources import nifty_500, nse_archive, nse_gaps, tables

COMPANIES = os.path.join(DERIVED, "companies.npz")
STAMP = os.path.join(DERIVED, "companies.stamp")

RENAME_GAP = 10             # sessions between an old symbol's last day and the new one's first
SERIES = ("EQ", "BE")       # ordinary shares; BE is the trade-to-trade segment
UNIVERSE_SIZE = 500
MIN_TRADED = 40             # sessions out of WINDOW needed to join the universe
MIN_STOCKS = 30             # fewer than this is not a day of the market
# No value of a day depends on sessions further away than these.
LOOK_BACK, LOOK_AHEAD = 80, 10
BLOCK = 250                 # sessions computed at a time, to keep memory low
MAX_STALE = 5               # sessions since the stock last traded
# Most NSE stocks cannot move more than 20% in a day.
MOVE_LIMIT = 0.205
GAP_DOWN_LIMIT = 0.815      # open / previous close: catches 1:4 bonuses and larger
# A move beyond MOVE_LIMIT is a discontinuity only if the open was this far from
# the previous close too. Otherwise it happened in trading, and is real.
OPEN_JUMP = 0.13
THIN_DAY = 0.9              # a file with fewer rows than this share of normal is broken
# Funds trade in series EQ too. Used only for symbols with no known ISIN.
FUND_NAME = re.compile(r"(BEES$|ETF|IETF|^LIQUID|BETA$)")


def suspect_jumps(prev_close, open_, close, market_close=1.0, market_open=1.0):
    """
    True where a price change looks like a split, bonus or other discontinuity:
    an open far below the previous close, or a move beyond the daily limit that
    the open had already jumped towards.

    Both are measured against the market that day (the median close/previous
    close and open/previous close of all stocks), so that real falls in a crash
    are not thrown out. A large move that built up during trading is kept: stocks
    with futures have no 20% limit. Bonus issues smaller than 1:4 cannot be told
    apart from ordinary moves.
    """
    move = close / prev_close / market_close - 1
    opening = open_ / prev_close / market_open
    return (opening < GAP_DOWN_LIMIT) | ((np.abs(move) > MOVE_LIMIT) & (np.abs(opening - 1) > OPEN_JUMP))


def derive_renames(first, last, sessions, gap=RENAME_GAP):
    """
    [(date, old, new)] for symbols that stop and start again under another name.

    first and last hold each symbol's first and last row (symbol, date,
    prev_close, close). A new symbol that opens with exactly the previous close
    an old one left, within `gap` sessions, is the same company. Two equally
    near candidates are left alone.
    """
    position = {day: i for i, day in enumerate(sessions)}
    ended = {}
    for row in last[last["date"] < sessions[-1]].itertuples():
        ended.setdefault(round(row.close, 2), []).append((position[row.date], row.symbol))
    changes = []
    for row in first[first["date"] > sessions[0]].itertuples():
        near = sorted((position[row.date] - i, old) for i, old in ended.get(round(row.prev_close, 2), [])
                      if 0 < position[row.date] - i <= gap and old != row.symbol)
        if near and (len(near) == 1 or near[0][0] != near[1][0]):
            changes.append((row.date, near[0][1], row.symbol))
    return sorted(changes)


def isin_renames(isins, first, known=()):
    """Renames shown by one ISIN appearing under two symbols. isins: symbol, isin, date."""
    started = dict(zip(first["symbol"], first["date"]))
    seen = {(old, new) for _, old, new in known}
    changes = []
    for _, group in isins.sort_values("date").groupby("isin"):
        symbols = list(dict.fromkeys(group["symbol"]))
        for old, new in zip(symbols, symbols[1:]):
            if new in started and (old, new) not in seen:
                changes.append((started[new], old, new))
    return sorted(changes)


def apply_renames(rows, changes):
    """Give each row the symbol its company trades under today."""
    symbol = rows["symbol"].astype(str).to_numpy(dtype=object, copy=True)
    dates = rows["date"].to_numpy()
    where = dict(pd.Series(symbol).groupby(symbol).indices)
    for when, old, new in changes:
        if old not in where:
            continue
        positions = where[old]
        before = dates[positions] < np.datetime64(when)
        moved, where[old] = positions[before], positions[~before]
        symbol[moved] = new
        where[new] = np.concatenate([where.get(new, moved[:0]), moved])
    return symbol


def fund_symbols(symbols, isins):
    """Symbols that are mutual funds or ETFs: ISIN starting INF, else by name."""
    known = {}
    for symbol, isin in isins:
        known.setdefault(str(symbol), set()).add(str(isin)[:3])
    funds = {s for s, prefixes in known.items() if "INF" in prefixes}
    funds |= {s for s in symbols if s not in known and FUND_NAME.search(s)}
    return funds | (set(symbols) & {symbol for symbol, in by_hand.rows("funds")})


def company_facts(index):
    """(renames, funds), read from the cached archive a year at a time."""
    days = nse_archive.choose_days(index)
    firsts, lasts, isins = [], [], []
    old_layout = index[index["folder"].isin(("historic_data", "gaps"))].dropna(subset=["inside"])
    for year in sorted(days["named"].dt.year.unique()):
        rows = nse_archive.load_days(days[days["named"].dt.year == year])
        rows = rows[rows["series"].astype(str).isin(SERIES)].astype({"symbol": str})
        rows = rows[["date", "symbol", "prev_close", "close"]].sort_values("date", kind="stable")
        firsts.append(rows.drop_duplicates("symbol", keep="first"))
        lasts.append(rows.drop_duplicates("symbol", keep="last"))
    for year in sorted(old_layout["named"].dt.year.unique()):
        rows = nse_archive.load_days(old_layout[old_layout["named"].dt.year == year])
        rows = rows[rows["series"].astype(str).isin(SERIES)].dropna(subset=["isin"])
        isins.append(rows[["symbol", "isin", "date"]].astype({"symbol": str, "isin": str}))
    first = pd.concat(firsts).drop_duplicates("symbol", keep="first")
    last = pd.concat(lasts).drop_duplicates("symbol", keep="last")
    isins = pd.concat(isins) if isins else pd.DataFrame(columns=["symbol", "isin", "date"])
    changes = derive_renames(first, last, sorted(days["inside"]))
    changes += isin_renames(isins, first, changes)
    found = {(old, new) for _, old, new in changes}
    listed = [(pd.Timestamp(day), old, new) for day, old, new in by_hand.rows("renames")]
    changes = sorted(changes + [c for c in listed if c[1:] not in found])
    funds = fund_symbols(first["symbol"], isins[["symbol", "isin"]].itertuples(index=False, name=None))
    return changes, renamed_funds(funds, changes)


def renamed_funds(funds, changes):
    """A fund is still a fund under its next symbol. changes: oldest first."""
    funds = set(funds)
    for _, old, new in changes:
        if old in funds:
            funds.add(new)
    return funds


def with_index(block, base):
    """Pairwise-complete correlation of each column of block with base; NaN if too short."""
    both = ~np.isnan(block) & ~np.isnan(base)[:, None]
    count = both.sum(axis=0)
    x, y = np.where(both, block, 0), np.where(both, base[:, None], 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        x = np.where(both, x - x.sum(axis=0) / count, 0)
        y = np.where(both, y - y.sum(axis=0) / count, 0)
        out = (x * y).sum(axis=0) / np.sqrt((x ** 2).sum(axis=0) * (y ** 2).sum(axis=0))
    return np.where(count >= FEWEST, out, np.nan)


def compute(rows, index_returns, changes=(), funds=frozenset(), actions=()):
    """
    [(date, symbols, moves, correlations with the index)] from bhavcopy rows, one for each day
    that can be measured. `index_returns` are the NIFTY 500's, by date.
    """
    rows = rows[rows["series"].astype(str).isin(SERIES)]
    table = pd.DataFrame({
        "date": rows["date"].to_numpy(),
        "symbol": apply_renames(rows, changes),
        "prev_close": rows["prev_close"].to_numpy(),
        "open": rows["open"].to_numpy(),
        "close": rows["close"].to_numpy(),
        "turnover": (rows["close"] * rows["volume"]).to_numpy(),
    })
    table = table[~table["symbol"].isin(funds) & (table["prev_close"] > 0) & (table["close"] > 0)]
    table = table.sort_values(["date", "symbol", "turnover"]).drop_duplicates(["date", "symbol"], keep="last")

    per_day = table.groupby("date").size()
    normal = per_day.rolling(21, center=True, min_periods=1).median()
    whole = (per_day >= THIN_DAY * normal).to_numpy()

    wide = table.pivot(index="date", columns="symbol")
    dates, symbols = wide.index, wide["close"].columns
    close, prev_close, open_ = (wide[k].to_numpy(float) for k in ("close", "prev_close", "open"))

    traded = ~np.isnan(close)
    recently = (pd.DataFrame(traded).astype(float).rolling(MAX_STALE, min_periods=1).max()
                .shift(1).to_numpy() == 1)
    returns = close / prev_close - 1
    market_close = np.nanmedian(close / prev_close, axis=1, keepdims=True)
    market_open = np.nanmedian(open_ / prev_close, axis=1, keepdims=True)
    suspect = suspect_jumps(prev_close, open_, close, market_close, market_open)
    for symbol, day in actions:
        day = pd.Timestamp(day)
        for when, old, new in changes:
            if symbol == old and day < when:
                symbol = new
        at = dates.searchsorted(day)        # one dated on a holiday shows in the next session
        if symbol in symbols and at < len(dates) and (at or dates[0] == day):
            suspect[at, symbols.get_loc(symbol)] = True
    returns[~recently | suspect] = np.nan
    returns[~whole] = np.nan

    liquidity = wide["turnover"].rolling(WINDOW, min_periods=MIN_TRADED).median().shift(1)
    member = liquidity.rank(axis=1, ascending=False, method="first").to_numpy() <= UNIVERSE_SIZE
    symbols = symbols.to_numpy(dtype=object)
    base = index_returns.reindex(dates).to_numpy(float)
    found = []
    for i in range(WINDOW - 1, len(dates)):
        block = returns[i - WINDOW + 1:i + 1][:, member[i]]
        if not whole[i] or (~np.isnan(block[-1])).sum() < MIN_STOCKS:
            continue
        bond = with_index(block, base[i - WINDOW + 1:i + 1])
        placed = ((~np.isnan(block)).sum(axis=0) >= FEWEST) & ~np.isnan(block[-1]) & ~np.isnan(bond)
        found.append((dates[i], symbols[member[i]][placed], block[-1][placed], bond[placed]))
    return found


def corporate_actions(newer=nse_gaps.ACTIONS):
    """{(symbol, date)}: the list kept by hand, and what nse_gaps.py found since it ends."""
    listed = set(by_hand.rows("corporate_actions"))
    if os.path.exists(newer):
        table = pd.read_csv(newer, dtype=str, keep_default_na=False)
        listed |= set(zip(table["symbol"], table["date"]))
    return listed


def index_returns():
    """The NIFTY 500's daily returns by date."""
    raw = nifty_500.load()
    if raw is None:
        raise RuntimeError("there is no index data yet")
    close = pd.Series(raw["close"].to_numpy(), index=raw["timestamp"].dt.tz_localize(None))
    return close.pct_change(fill_method=None)


def compute_archive(index, base):
    """compute() over the whole archive, a block of sessions at a time. Returns (days, renames)."""
    days = nse_archive.choose_days(index).reset_index(drop=True)
    changes, funds = company_facts(index)
    actions = corporate_actions()
    found = []
    for start in range(0, len(days), BLOCK):
        padded = days.iloc[max(0, start - LOOK_BACK):start + BLOCK + LOOK_AHEAD]
        wanted = set(days["inside"].iloc[start:start + BLOCK])
        found += [day for day in compute(nse_archive.load_days(padded), base, changes, funds, actions)
                  if day[0] in wanted]
    return found, changes


def company_arrays(found, changes):
    """What compute() found, as the arrays of companies.npz."""
    found = [day for day in found if day[0] >= pd.Timestamp(FIRST_DAY)]
    if not found:
        raise RuntimeError(f"no company data from {FIRST_DAY}")
    symbols = sorted({str(s) for day in found for s in day[1]})
    number = {s: i for i, s in enumerate(symbols)}
    return {
        "dates": np.array([f"{day[0]:%Y-%m-%d}" for day in found]),
        "start": np.cumsum([0] + [len(day[1]) for day in found], dtype=np.int32),
        "company": np.array([number[s] for day in found for s in day[1]], dtype=np.uint16),
        "move": np.clip(np.round(np.concatenate([day[2] for day in found]) * 10_000), -32768, 32767)
                  .astype(np.int16),
        "bond": np.round(np.concatenate([day[3] for day in found]) * 100).astype(np.int8),
        "symbols": np.array(symbols),
        "names": np.array(names.written(symbols, changes)),
    }


def inputs_stamp(index):
    """Changes when anything the companies are worked out from changes."""
    digest = hashlib.sha256()
    lists = [by_hand.path(name) for name in ("company_names", "corporate_actions", "funds", "renames")]
    for path in (os.path.abspath(__file__), names.__file__, *lists, nifty_500.FILE,
                 tables.path("company_names"), nse_gaps.ACTIONS):
        if os.path.exists(path):
            with open(path, "rb") as f:
                digest.update(f.read())
    files = index.sort_values("file")[["file", "size"]]
    digest.update(files.to_csv(index=False).encode())
    return digest.hexdigest()


def load(path=COMPANIES):
    """The arrays of companies.npz, or None before the first build."""
    if not os.path.exists(path):
        return None
    with np.load(path, allow_pickle=False) as z:
        return {key: z[key] for key in z.files}


def main():
    """Write the file, unless nothing it is worked out from has changed."""
    index = nse_archive.refresh_panel()
    wanted = inputs_stamp(index)
    if os.path.exists(COMPANIES) and os.path.exists(STAMP):
        with open(STAMP, encoding="utf-8") as f:
            if f.read() == wanted:
                print("  companies: already up to date")
                return
    arrays = company_arrays(*compute_archive(index, index_returns()))
    with replacing(COMPANIES, "wb") as f:
        np.savez_compressed(f, **arrays)
    with replacing(STAMP) as f:
        f.write(wanted)
    print(f"  companies: {len(arrays['symbols'])} on {len(arrays['dates'])} days, "
          f"{arrays['dates'][0]} to {arrays['dates'][-1]}")


if __name__ == "__main__":
    main()
