"""
The stored NIFTY 500 history, and what is measured from it.

No network: every test uses a fake fetcher over a synthetic series and a
temporary folder. A guard fixture makes any call to the real fetcher fail.
"""

import sys

import numpy as np
import pandas as pd
import pytest

from observatory import market
from observatory.sources import nifty_500

REAL_FETCH = nifty_500.fetch


# ---- helpers ----

def synthetic_raw(n=700, seed=7, start="2010-01-01"):
    """A deterministic daily OHLCV series on business days."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start, periods=n, tz="UTC")
    vol = 0.01 * np.exp(np.cumsum(rng.normal(0, 0.05, n)) * 0.1)
    rets = rng.standard_t(4, n) * vol / np.sqrt(2)
    close = 1000 * np.exp(np.cumsum(rets))
    open_ = close * np.exp(rng.normal(0, 0.003, n))
    high = np.maximum(open_, close) * np.exp(np.abs(rng.normal(0, 0.004, n)))
    low = np.minimum(open_, close) * np.exp(-np.abs(rng.normal(0, 0.004, n)))
    volume = rng.lognormal(np.log(1e6), 0.3, n)
    return pd.DataFrame({"timestamp": dates, "open": open_, "high": high,
                         "low": low, "close": close, "volume": volume})


class FakeFetcher:
    """Serves rows of `full` up to `available_until`, from `start` onward."""

    def __init__(self, full, source=nifty_500.PRIMARY_TICKER):
        self.source = source
        self.full = full.copy()
        self.available_until = full["timestamp"].max()
        self.calls = []

    def __call__(self, start=None):
        self.calls.append(start)
        df = self.full[self.full["timestamp"] <= self.available_until]
        if start is not None:
            df = df[df["timestamp"] >= pd.Timestamp(start)]
        return df.reset_index(drop=True).assign(source=self.source)


def assert_same(a, b):
    pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-12, atol=0)


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("tests must not call the real fetcher")
    monkeypatch.setattr(nifty_500, "fetch", refuse)
    monkeypatch.setitem(sys.modules, "yfinance", None)  # any real import fails


@pytest.fixture
def store(tmp_path):
    return str(tmp_path / "data" / "raw_ohlcv.csv")


def run_update(fetcher, store, **options):
    nifty_500.update(store, fetcher=fetcher, **options)
    # Use what is on disk, not what was returned.
    return market.measure(nifty_500.load(store))


def test_network_guard_blocks_default_fetcher(store):
    with pytest.raises(AssertionError, match="must not call the real fetcher"):
        nifty_500.update(store)
    # Even the original fetcher, captured before patching, cannot reach Yahoo.
    with pytest.raises(ImportError):
        REAL_FETCH()


# ---- incremental update == full rebuild ----

def test_incremental_equals_full_rebuild(store):
    full = synthetic_raw()
    fetcher = FakeFetcher(full)

    fetcher.available_until = full["timestamp"].iloc[399]
    first = run_update(fetcher, store)
    assert first["date"].max() == full["timestamp"].iloc[399]

    fetcher.available_until = full["timestamp"].iloc[-1]
    updated = run_update(fetcher, store)

    assert fetcher.calls[0] is None                                    # first run: full history
    assert fetcher.calls[1] == full["timestamp"].iloc[399] - pd.Timedelta(days=5)
    assert_same(updated, market.measure(full))


# ---- repeated updates never trim history ----

def test_repeated_updates_only_grow(store):
    full = synthetic_raw()
    fetcher = FakeFetcher(full)
    cuts = [300, 330, 360, 420, 500, len(full) - 1]

    first_dates, raw_counts, state_counts = [], [], []
    for cut in cuts:  # one initial build + 5 updates
        fetcher.available_until = full["timestamp"].iloc[cut]
        state = run_update(fetcher, store)
        raw = nifty_500.load(store)
        first_dates.append((raw["timestamp"].min(), state["date"].min()))
        raw_counts.append(len(raw))
        state_counts.append(len(state))

    assert len(set(first_dates)) == 1
    assert raw_counts == [c + 1 for c in cuts]
    assert all(b > a for a, b in zip(raw_counts, raw_counts[1:]))
    assert all(b > a for a, b in zip(state_counts, state_counts[1:]))
    assert_same(state, market.measure(full))


def test_update_with_no_new_rows_changes_nothing(store):
    full = synthetic_raw(n=300)
    fetcher = FakeFetcher(full)
    a = run_update(fetcher, store)
    b = run_update(fetcher, store)
    assert_same(a, b)


def test_failed_fetch_leaves_store_untouched(store):
    full = synthetic_raw(n=300)
    run_update(FakeFetcher(full), store)
    before = open(store).read()
    state = run_update(lambda start=None: None, store)
    assert open(store).read() == before
    assert len(state) == len(market.measure(full))


def test_revision_takes_newest_value(store):
    full = synthetic_raw(n=300)
    fetcher = FakeFetcher(full)
    fetcher.available_until = full["timestamp"].iloc[249]
    run_update(fetcher, store)

    revised = full.copy()
    revised.loc[248, "close"] *= 1.01          # inside the 5-day re-fetch window
    fetcher.full = revised
    fetcher.available_until = revised["timestamp"].iloc[-1]
    state = run_update(fetcher, store)

    raw = nifty_500.load(store)
    assert raw.loc[248, "close"] == pytest.approx(revised.loc[248, "close"])
    assert_same(state, market.measure(revised))


def test_merge_never_deletes_rows():
    full = synthetic_raw(n=200).assign(source=nifty_500.PRIMARY_TICKER)
    partial = full.iloc[150:160]
    merged, added, _ = nifty_500.merge(full, partial)
    assert len(merged) == len(full) and added == 0


# ---- source ticker and the fallback guard ----

PRIMARY, FALLBACK = nifty_500.PRIMARY_TICKER, nifty_500.FALLBACK_TICKER


def scaled(full, factor):
    out = full.copy()
    for col in ("open", "high", "low", "close"):
        out[col] = out[col] * factor
    return out


def build_primary_store(store, full, upto):
    fetcher = FakeFetcher(full)
    fetcher.available_until = full["timestamp"].iloc[upto]
    run_update(fetcher, store)
    return nifty_500.load(store)


def test_matching_fallback_adds_new_dates_only(store):
    full = synthetic_raw(n=300)
    before = build_primary_store(store, full, upto=249)
    assert set(before["source"]) == {PRIMARY}

    run_update(FakeFetcher(scaled(full, 1.003), source=FALLBACK), store)
    after = nifty_500.load(store)   # label survives a reload

    assert len(after) == 300
    pd.testing.assert_frame_equal(after.iloc[:250], before)  # primary rows untouched
    assert set(after["source"].iloc[250:]) == {FALLBACK}


@pytest.mark.parametrize("factor", [1.01, 0.99])
def test_mismatched_fallback_is_refused(store, factor):
    full = synthetic_raw(n=300)
    build_primary_store(store, full, upto=249)
    raw_bytes = open(store, "rb").read()

    run_update(FakeFetcher(scaled(full, factor), source=FALLBACK), store)

    assert open(store, "rb").read() == raw_bytes


def test_fallback_without_overlap_is_refused():
    full = synthetic_raw(n=300).assign(source=PRIMARY)
    later = full.iloc[250:].assign(source=FALLBACK)
    with pytest.raises(nifty_500.SourceMismatchError, match="no date overlaps"):
        nifty_500.merge(full.iloc[:250], later)


def test_unlabelled_rows_are_refused():
    full = synthetic_raw(n=300)
    with pytest.raises(nifty_500.SourceMismatchError):
        nifty_500.merge(full.iloc[:250].assign(source=PRIMARY), full.iloc[240:])


def test_later_fallback_still_checked_against_primary(store):
    """After a fallback stretch, the re-fetch window still reaches primary rows."""
    full = synthetic_raw(n=320)
    build_primary_store(store, full, upto=249)
    fallback = FakeFetcher(full, source=FALLBACK)
    fallback.available_until = full["timestamp"].iloc[279]
    run_update(fallback, store)
    fallback.available_until = full["timestamp"].iloc[-1]
    run_update(fallback, store)

    assert fallback.calls[-1] == full["timestamp"].iloc[249] - pd.Timedelta(days=5)
    assert len(nifty_500.load(store)) == 320


def test_refetch_takes_the_whole_history_but_still_refuses_a_mismatch(store):
    full = synthetic_raw(n=300)
    build_primary_store(store, full, upto=299)

    fetcher = FakeFetcher(full)
    run_update(fetcher, store, refetch=True)
    assert fetcher.calls == [None]

    raw_bytes = open(store, "rb").read()
    run_update(FakeFetcher(scaled(full, 1.02), source=FALLBACK), store, refetch=True)
    assert open(store, "rb").read() == raw_bytes


def test_primary_replaces_fallback_rows(store):
    full = synthetic_raw(n=300)
    build_primary_store(store, full, upto=249)
    run_update(FakeFetcher(scaled(full, 1.002), source=FALLBACK), store)
    run_update(FakeFetcher(full), store)

    after = nifty_500.load(store)
    assert set(after["source"]) == {PRIMARY}
    assert np.allclose(after["close"], full["close"])


def test_the_index_update_fails_when_yahoo_gives_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(nifty_500, "fetch", lambda start=None: None)
    monkeypatch.setattr(nifty_500, "update", lambda fetcher, refetch: fetcher())
    with pytest.raises(SystemExit):
        nifty_500.main([])


# ---- what is measured ----

def test_a_later_day_never_changes_an_earlier_one():
    full = synthetic_raw()
    base = market.measure(full)
    rng = np.random.default_rng(99)
    garbage = pd.DataFrame({
        "timestamp": pd.bdate_range(full["timestamp"].max() + pd.Timedelta(days=1), periods=60, tz="UTC"),
        "close": rng.uniform(1, 1e6, 60)})
    extended = market.measure(pd.concat([full, garbage], ignore_index=True))
    assert len(extended) == len(base) + 60
    assert_same(extended.iloc[:len(base)], base)


def test_what_a_day_is_measured_by():
    full = synthetic_raw(n=100)
    days = market.measure(full)
    assert days["date"].iloc[0] == full["timestamp"].iloc[market.WARM_UP]
    close, returns = full["close"], np.log(full["close"]).diff()
    weights = market.DECAY ** np.arange(99)[::-1]
    last = days.iloc[-1]
    assert last["log_return"] == pytest.approx(returns.iloc[-1])
    assert last["depth"] == pytest.approx(np.log(close.iloc[-1] / close.max())) and (days["depth"] <= 0).all()
    assert np.exp(last["log_volatility"]) ** 2 == pytest.approx(np.average(returns.iloc[1:] ** 2, weights=weights))
