"""
Which days were recorded in full. Only those are shown.

Writes data/derived/days.json, {"complete": [dates], "left_out": {date: why}} from the first day.
A day is complete when the NIFTY 500, India VIX, all nine sectors and the company prices were
recorded. The rupee and the RBI rate arrive days late and are not asked for.

Run: .venv/bin/python -m observatory.complete_days
"""

import json
import os

from observatory import companies
from observatory.shared import DERIVED, FIRST_DAY, replacing
from observatory.sources import nifty_500, tables, yahoo_india

DAYS = os.path.join(DERIVED, "days.json")


def judge(index, prices, priced, first=FIRST_DAY):
    """
    index: dates with a NIFTY 500 close. prices: close by date (rows) and series.
    priced: dates with company prices. A day either of the first or last has
    is judged.
    """
    index, priced = set(index), set(priced)
    have = {series: set(prices[series].dropna().index) for series in yahoo_india.TICKERS if series in prices}
    # A day the sector indices traded was a session, whatever else is missing.
    counts = prices.reindex(columns=list(yahoo_india.SECTORS)).notna().sum(axis=1)
    sessions = sorted(index | priced | set(counts[counts >= 4].index))
    before = dict(zip(sessions[1:], sessions))
    complete, left_out = [], {}
    for day in (d for d in sessions if d >= first):
        absent = [s for s in yahoo_india.SECTORS if day not in have.get(s, ())]
        # A sector's move is measured from its last close, which must be the day before.
        gap = [s for s in yahoo_india.SECTORS if day in before and before[day] not in have.get(s, ())]
        if day not in index:
            why = "the NIFTY 500 close is missing"
        elif day not in have.get("india_vix", ()):
            why = "India VIX is missing"
        elif day not in priced:
            why = "the company prices are missing"
        elif len(absent) == 1:
            why = f"the {yahoo_india.TICKERS[absent[0]][1]} close is missing"
        elif absent:
            why = f"{len(absent)} sector closes are missing"
        elif day in before and before[day] not in index:
            why = "the NIFTY 500 close for the day before is missing"
        elif len(gap) == 1:
            why = f"the {yahoo_india.TICKERS[gap[0]][1]} close for the day before is missing"
        elif gap:
            why = f"{len(gap)} sector closes for the day before are missing"
        else:
            complete.append(day)
            continue
        left_out[day] = why
    return {"complete": complete, "left_out": left_out}


def main():
    prices = tables.load("yahoo_india").assign(date=lambda t: t["date"].dt.strftime("%Y-%m-%d"))
    prices = prices.pivot(index="date", columns="series", values="close")
    index = [f"{day:%Y-%m-%d}" for day in nifty_500.load()["timestamp"]]
    days = judge(index, prices, companies.load()["dates"].tolist())
    with replacing(DAYS) as f:
        json.dump(days, f, separators=(",", ":"))
    print(f"  {len(days['complete'])} complete days, {len(days['left_out'])} left out")


if __name__ == "__main__":
    main()
