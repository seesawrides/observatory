"""
European Central Bank reference rates: the rupee's rate against the dollar for
the newest days, which the Federal Reserve publishes only once a week.

The ECB gives rupees and dollars per euro each working day; one divided by the
other is rupees per dollar. That division is this project's, not the ECB's. Over
2012 to 2026 it was within 0.1% of the Federal Reserve's rate on most days, and
the Federal Reserve's own figure is used wherever there is one.

Terms (https://www.ecb.europa.eu/services/using-our-site/disclaimer/): free use,
if the ECB is cited and any calculation is stated.

Run: .venv/bin/python -m observatory.sources.ecb
"""

import pandas as pd

from observatory.sources import tables
from observatory.sources.download import download

SOURCE = "ecb"
URL = ("https://data-api.ecb.europa.eu/service/data/EXR/D.INR+USD.EUR.SP00.A"
       "?startPeriod=2026-01-01&format=csvdata&detail=dataonly")


def parse(path):
    """Long table (date, series, value) of rupees per dollar."""
    table = pd.read_csv(path, parse_dates=["TIME_PERIOD"])
    euro = table.pivot(index="TIME_PERIOD", columns="CURRENCY", values="OBS_VALUE")
    rate = (euro["INR"] / euro["USD"]).dropna().round(4)
    return pd.DataFrame({"date": rate.index, "series": "inr_per_usd", "value": rate.to_numpy()})


def main():
    tables.save(parse(download(URL, tables.raw(SOURCE, "exr.csv"))), SOURCE)


if __name__ == "__main__":
    main()
