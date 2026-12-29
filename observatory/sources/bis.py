"""
Bank for International Settlements: the RBI's policy rate, daily.

Terms (https://data.bis.org/help/legal): "The use of the statistics is
unrestricted, provided that" the BIS is cited, among other conditions.

The BIS can be two months behind. Decisions the RBI has announced since are
listed in by_hand/rbi_decisions.csv, and each is used only until the BIS
reaches it.

Run: .venv/bin/python -m observatory.sources.bis
"""

import csv
import io
import zipfile

import pandas as pd

from observatory import by_hand
from observatory.sources import tables
from observatory.sources.download import download

SOURCE = "bis"
URL = "https://data.bis.org/static/bulk/WS_CBPOL_csv_flat.zip"
SERIES = "policy_rate_india"
WANTED = {"FREQ": "D", "REF_AREA": "IN"}        # matched on the code before the colon


def parse(path, series=SERIES, wanted=WANTED):
    """Stream the large flat CSV inside the zip and keep the wanted rows."""
    with zipfile.ZipFile(path) as z, z.open(z.namelist()[0]) as f:
        reader = csv.reader(io.TextIOWrapper(f, "utf-8-sig"))
        column = {name.split(":")[0]: i for i, name in enumerate(next(reader))}
        rows = [(row[column["TIME_PERIOD"]], series, row[column["OBS_VALUE"]]) for row in reader
                if all(row[column[name]].split(":")[0] == code for name, code in wanted.items())]
    return tables.need(tables.long_table(rows), [series], path)


def with_announced(table, decisions):
    """The table plus each decision, (day, rate), dated after its last value."""
    last = table.loc[table["value"].notna(), "date"].max()
    newer = [(day, SERIES, float(rate)) for day, rate, *_ in decisions if pd.Timestamp(day) > last]
    return tables.merge(table, tables.long_table(newer)) if newer else table


def main():
    table = parse(download(URL, tables.raw(SOURCE, "WS_CBPOL_csv_flat.zip")))
    tables.save(with_announced(table, by_hand.rows("rbi_decisions")), SOURCE)


if __name__ == "__main__":
    main()
