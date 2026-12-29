"""Every company of every day: what is left out, what is renamed, and what is kept. No network."""

import numpy as np
import pandas as pd
import pytest

from observatory import companies
from observatory.sources import nse_archive
from tests.test_nse_archive import write_day


def synthetic_rows(days=80, stocks=40, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2020-01-01", periods=days)
    close = np.full(stocks, 100.0)
    out = []
    for date in dates:
        prev = close.copy()
        close = prev * (1 + rng.normal(0, 0.01, stocks))
        out.append(pd.DataFrame({"date": date, "symbol": [f"S{i:02d}" for i in range(stocks)],
                                 "series": "EQ", "prev_close": prev, "open": prev, "close": close,
                                 "volume": 1000.0}))
    return pd.concat(out, ignore_index=True)


def base_for(rows, seed=5):
    dates = sorted(rows["date"].unique())
    return pd.Series(np.random.default_rng(seed).normal(0, 0.01, len(dates)), pd.DatetimeIndex(dates))


def by_day(found):
    return {date: dict(zip(symbols, zip(moves, bonds))) for date, symbols, moves, bonds in found}


def test_a_listed_corporate_action_is_left_out():
    rows = synthetic_rows()
    last = rows["date"].max()
    plain = by_day(companies.compute(rows, base_for(rows)))
    listed = by_day(companies.compute(rows, base_for(rows), actions=[("S00", f"{last:%Y-%m-%d}")]))
    assert "S00" in plain[last] and "S00" not in listed[last]
    assert plain[last].keys() - listed[last].keys() == {"S00"}
    del plain[last], listed[last]
    assert plain == listed


def test_a_split_is_left_out_and_later_data_cannot_change_the_past():
    rows = synthetic_rows()
    last, base = rows["date"].max(), base_for(rows)
    split = (rows["date"] == last) & (rows["symbol"] == "S00")
    rows.loc[split, ["open", "close"]] /= 10

    full = by_day(companies.compute(rows, base))
    assert "S00" not in full[last] and len(full[last]) == 39
    early = by_day(companies.compute(rows[rows["date"] < last - pd.Timedelta(days=7)], base))
    assert early and all(full[day] == found for day, found in early.items())


def test_blocks_give_the_same_numbers_as_one_pass(tmp_path, monkeypatch):
    rows = synthetic_rows(days=200)
    rows["close"] = rows["close"].round(2)
    archive, cache = tmp_path / "nse", str(tmp_path / "cache")
    for day, table in rows.groupby("date"):
        write_day(archive, day, day, table[["symbol", "prev_close", "open", "close", "volume"]].itertuples(index=False))
    index, load = nse_archive.refresh_panel(str(archive), cache), nse_archive.load_days
    monkeypatch.setattr(nse_archive, "load_days", lambda days: load(days, cache))
    monkeypatch.setattr(companies, "BLOCK", 10_000)
    whole, _ = companies.compute_archive(index, base_for(rows))
    monkeypatch.setattr(companies, "BLOCK", 23)
    blocks, _ = companies.compute_archive(index, base_for(rows))
    assert len(whole) == 200 - companies.WINDOW + 1 and by_day(blocks) == by_day(whole)


def test_a_day_with_a_broken_file_is_left_out():
    rows = synthetic_rows()
    day = sorted(rows["date"].unique())[70]
    found = by_day(companies.compute(rows[~((rows["date"] == day) & (rows["symbol"] > "S05"))], base_for(rows)))
    assert day not in found and len(found) == 80 - companies.WINDOW


def test_the_file_holds_every_company_from_the_first_day_shown(monkeypatch):
    monkeypatch.setattr(companies.names, "written", lambda symbols, changes: [s.title() for s in symbols])
    day = lambda date, symbols: (pd.Timestamp(date), np.array(symbols, dtype=object),
                                 np.full(len(symbols), 0.0123), np.full(len(symbols), 0.456))
    out = companies.company_arrays([day("2012-03-30", ["AAA"]), day("2012-04-02", ["NEW", "AAA"]),
                                    day("2012-04-03", ["ZZZ"])], [])
    assert list(out["dates"]) == ["2012-04-02", "2012-04-03"] and list(out["start"]) == [0, 2, 3]
    assert list(out["symbols"][out["company"]]) == ["NEW", "AAA", "ZZZ"]
    assert list(out["names"]) == ["Aaa", "New", "Zzz"]
    assert list(out["move"]) == [123] * 3 and list(out["bond"]) == [46] * 3


def test_suspect_jumps():
    prev = np.array([100.0, 100.0, 100.0, 100.0])
    open_ = np.array([50.0, 80.0, 99.0, 78.0])
    close = np.array([51.0, 81.0, 104.0, 79.0])
    assert list(companies.suspect_jumps(prev, open_, close)) == [True, True, False, True]
    # The last one is an ordinary fall when the whole market is down 12%.
    assert not companies.suspect_jumps(prev, open_, close, market_close=0.88, market_open=0.9)[3]


def test_a_crash_in_trading_is_kept_and_a_jump_at_the_open_is_not():
    prev = np.array([100.0, 100.0, 100.0])
    open_ = np.array([92.0, 84.0, 120.0])      # an ordinary open, two jumps
    close = np.array([44.0, 70.0, 130.0])
    assert list(companies.suspect_jumps(prev, open_, close)) == [False, True, True]


def test_a_renamed_fund_is_still_a_fund():
    changes = [(pd.Timestamp("2015-01-01"), "OLDFUND", "MIDFUND"), (pd.Timestamp("2026-01-01"), "MIDFUND", "NEWFUND"),
               (pd.Timestamp("2020-01-01"), "OLDCO", "NEWCO")]
    assert companies.renamed_funds({"OLDFUND"}, changes) == {"OLDFUND", "MIDFUND", "NEWFUND"}


def test_renames_are_read_from_prices_and_isins():
    d = list(pd.bdate_range("2020-01-01", periods=30))

    def ends(rows):
        return pd.DataFrame(rows, columns=["symbol", "date", "prev_close", "close"])

    first = ends([("OLD", d[0], 9, 10), ("NEW", d[11], 50.0, 51), ("LATE", d[29], 70.0, 71),
                  ("A", d[0], 1, 1), ("B", d[0], 1, 1), ("C", d[6], 33.0, 34)])
    last = ends([("OLD", d[10], 49, 50.0), ("GONE", d[2], 69, 70.0), ("A", d[5], 32, 33.0),
                 ("B", d[5], 32, 33.0), ("NEW", d[29], 1, 1)])
    # LATE starts too long after GONE; A and B are equally good predecessors of C.
    changes = companies.derive_renames(first, last, d)
    assert changes == [(d[11], "OLD", "NEW")]

    isins = pd.DataFrame({"symbol": ["OLD", "NEW", "GONE", "LATE"], "isin": ["INE1", "INE1", "INE2", "INE2"],
                          "date": [d[1], d[12], d[1], d[29]]})
    assert companies.isin_renames(isins, first, changes) == [(d[29], "GONE", "LATE")]

    rows = pd.DataFrame({"date": [d[0], d[20]], "symbol": ["OLD", "OLD"]})
    assert list(companies.apply_renames(rows, changes)) == ["NEW", "OLD"]     # a reused name stays


def test_funds():
    isins = [("XFUND", "INF0001"), ("COMPANY", "INE0001")]
    symbols = ["XFUND", "COMPANY", "NEWETF", "NEWCO", "TATAGOLD"]
    assert companies.fund_symbols(symbols, isins) == {"XFUND", "NEWETF", "TATAGOLD"}


def test_closeness_to_the_index_matches_corrcoef():
    rng = np.random.default_rng(2)
    base = rng.normal(size=60)
    block = rng.normal(size=(60, 3)) + base[:, None]
    block[:5, 1] = np.nan
    block[:30, 2] = np.nan                       # too short a history
    out = companies.with_index(block, base)
    assert out[0] == pytest.approx(np.corrcoef(block[:, 0], base)[0, 1])
    assert out[1] == pytest.approx(np.corrcoef(block[5:, 1], base[5:])[0, 1])
    assert np.isnan(out[2])
