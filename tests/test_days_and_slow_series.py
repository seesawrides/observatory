"""Which days are complete, and when each inflation and growth figure became known."""

import pandas as pd

from observatory import complete_days, slow_series
from observatory.sources import yahoo_india


def test_only_days_with_everything_are_complete():
    days = ["2012-03-30", "2012-04-02", "2012-04-03", "2012-04-04", "2012-04-05", "2012-04-09"]
    prices = pd.DataFrame(1.0, index=days, columns=list(yahoo_india.TICKERS))
    prices.loc["2012-04-03", "india_vix"] = None
    prices.loc["2012-04-04", "nifty_metal"] = None
    out = complete_days.judge(days[:-1], prices, [d for d in days if d != "2012-04-05"])
    assert out["complete"] == ["2012-04-02"]
    assert out["left_out"] == {"2012-04-03": "India VIX is missing",
                               "2012-04-04": "the Nifty Metal close is missing",
                               "2012-04-05": "the company prices are missing",
                               "2012-04-09": "the NIFTY 500 close is missing"}


def test_a_day_after_a_missing_sector_close_is_left_out():
    days = ["2012-04-02", "2012-04-03", "2012-04-04"]
    prices = pd.DataFrame(1.0, index=days, columns=list(yahoo_india.TICKERS))
    prices.loc["2012-04-03", "nifty_auto"] = None
    out = complete_days.judge(days, prices, days)
    assert out["complete"] == ["2012-04-02"]
    assert out["left_out"]["2012-04-04"] == "the Nifty Auto close for the day before is missing"
    prices.loc["2012-04-03", "nifty_auto"] = 1.0
    out = complete_days.judge([days[0], days[2]], prices, days)
    assert out["left_out"] == {"2012-04-03": "the NIFTY 500 close is missing",
                               "2012-04-04": "the NIFTY 500 close for the day before is missing"}


def test_slow_series_change_base_once_and_are_dated_by_when_known():
    month = lambda text: pd.Timestamp(text)
    rows = [(month("2024-12-01"), "cpi_2012base", 100.0), (month("2025-12-01"), "cpi_2012base", 105.0),
            (month("2025-11-01"), "cpi_inflation_2012base_pct", 4.0),
            (month("2025-12-01"), "cpi_inflation_2024base_pct", 99.0),
            (month("2026-01-01"), "cpi_inflation_2024base_pct", 2.7),
            (month("2025-07-01"), "gdp_growth_quarterly_2011_12base_current_pct_real", 8.2),
            (month("2025-10-01"), "gdp_growth_quarterly_2011_12base_current_pct_real", 99.0),
            (month("2025-07-01"), "gdp_growth_quarterly_2022_23base_current_pct_real", 99.0),
            (month("2025-10-01"), "gdp_growth_quarterly_2022_23base_current_pct_real", 7.7)]
    out = slow_series.slow_series(pd.DataFrame(rows, columns=["date", "series", "value"]))
    shown = out[["series", "value", "period", "period_end", "published", "worked_out", "base"]]
    assert shown.values.tolist() == [
        ["cpi_inflation_pct", 4.0, "2025-11-01", "2025-11-30", "2025-12-14", 0, "2012"],
        ["cpi_inflation_pct", 5.0, "2025-12-01", "2025-12-31", "", 1, "2012"],     # from the index
        ["cpi_inflation_pct", 2.7, "2026-01-01", "2026-01-31", "2026-02-14", 0, "2024"],
        ["gdp_growth_real_pct", 8.2, "2025-07-01", "2025-09-30", "2025-12-01", 0, "2011-12"],
        ["gdp_growth_real_pct", 7.7, "2025-10-01", "2025-12-31", "2026-03-01", 0, "2022-23"]]


def test_a_figure_from_before_its_series_existed_is_marked_restated():
    rows = [(pd.Timestamp("2012-04-01"), "cpi_inflation_2012base_pct", 9.8),
            (pd.Timestamp("2012-04-01"), "gdp_growth_quarterly_2011_12base_current_pct_real", 4.8)]
    out = slow_series.slow_series(pd.DataFrame(rows, columns=["date", "series", "value"]))
    assert out[["due", "published", "restated"]].values.tolist() == [
        ["2012-05-14", "2015-02-12", 1], ["2012-09-01", "2015-02-09", 1]]
