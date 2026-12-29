"""
Consumer price inflation and real GDP growth, both year on year, with when each figure came out.

Writes data/derived/slow.csv, one row per month or quarter:

  series, value       cpi_inflation_pct or gdp_growth_real_pct, in per cent
  period, period_end  the first and last day the figure measures
  due                 about when a figure for that period normally came out
  published           about when this figure itself came out; blank if the office
                      never published it as a rate (worked_out)
  restated            1 if it came out later than due: the series it belongs to did
                      not exist yet, so nobody saw this figure at the time
  worked_out          1 if worked out here from the office's price index
  base                the base year of the series it is read from

The statistics office gives no release dates with its data, so `due` and `published` are estimates,
on the late side. The value is the latest the office holds, which may differ from the first one
printed. Both series changed base year: each is read from the old base up to the change and from the
new one after it, with no smoothing.

Run: .venv/bin/python -m observatory.slow_series
"""

import os

import pandas as pd

from observatory.shared import DERIVED, replacing
from observatory.sources import tables

FIGURES = os.path.join(DERIVED, "slow.csv")
CPI_NEW_BASE = pd.Timestamp("2026-01-01")   # first month read from the 2024 base
GDP_NEW_BASE = pd.Timestamp("2025-10-01")   # first quarter read from the 2022-23 base
# When each old series first appeared. Figures for earlier periods came out then.
CPI_FIRST_OUT = pd.Timestamp("2015-02-12")   # base 2012
GDP_FIRST_OUT = pd.Timestamp("2015-02-09")   # base 2011-12, quarterly
COLUMNS = ["series", "value", "period", "period_end", "due", "published", "restated", "worked_out", "base"]


def inflation(stats):
    """Year-on-year consumer price inflation by month: value, worked_out, base."""
    empty = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    index = stats.get("cpi_2012base", empty)
    given = stats.get("cpi_inflation_2012base_pct", empty).dropna()
    # The office left some months' rate blank; its own index gives them.
    worked_out = ((index / index.shift(12, freq="MS") - 1) * 100).round(2).dropna()
    old = given.combine_first(worked_out)
    new = stats.get("cpi_inflation_2024base_pct", empty).dropna()
    old = pd.DataFrame({"value": old, "worked_out": ~old.index.isin(given.index), "base": "2012"})
    new = pd.DataFrame({"value": new, "worked_out": False, "base": "2024"})
    return pd.concat([old[old.index < CPI_NEW_BASE], new[new.index >= CPI_NEW_BASE]]).sort_index()


def growth(stats):
    """Year-on-year real GDP growth by quarter: value, worked_out, base."""
    empty = pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    old = stats.get("gdp_growth_quarterly_2011_12base_current_pct_real", empty).dropna()
    new = stats.get("gdp_growth_quarterly_2022_23base_current_pct_real", empty).dropna()
    old = pd.DataFrame({"value": old, "worked_out": False, "base": "2011-12"})
    new = pd.DataFrame({"value": new, "worked_out": False, "base": "2022-23"})
    return pd.concat([old[old.index < GDP_NEW_BASE], new[new.index >= GDP_NEW_BASE]]).sort_index()


def slow_series(table):
    """table: MoSPI's long table (date, series, value)."""
    stats = {name: rows.set_index("date")["value"].sort_index() for name, rows in table.groupby("series")}
    out = []
    # Prices for a month are published about the 12th of the next; GDP for a
    # quarter about two months after it ends.
    for name, rows, length, wait, first_out in (
            ("cpi_inflation_pct", inflation(stats), 1, pd.DateOffset(months=1, days=13), CPI_FIRST_OUT),
            ("gdp_growth_real_pct", growth(stats), 3, pd.DateOffset(months=5), GDP_FIRST_OUT)):
        for period, row in rows.iterrows():
            due = period + wait
            published = max(due, first_out)
            out.append((name, round(float(row["value"]), 2), f"{period:%Y-%m-%d}",
                        f"{period + pd.DateOffset(months=length, days=-1):%Y-%m-%d}", f"{due:%Y-%m-%d}",
                        "" if row["worked_out"] else f"{published:%Y-%m-%d}",
                        int(published > due), int(row["worked_out"]), row["base"]))
    return pd.DataFrame(out, columns=COLUMNS)


def main():
    slow = slow_series(tables.load("mospi"))
    with replacing(FIGURES) as f:
        slow.to_csv(f, index=False)
    for name, rows in slow.groupby("series"):
        print(f"  {name}: {rows['period'].min()} to {rows['period'].max()}")


if __name__ == "__main__":
    main()
