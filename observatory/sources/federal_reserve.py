"""
Federal Reserve H.10: the rupee's daily rate against the dollar, published once a week.

The Board publishes the release as one SDMX zip with the full history. Its disclaimer
(https://www.federalreserve.gov/disclaimer.htm): information is "in the public domain and may be
copied and distributed", with a request to cite the Board.

Run: .venv/bin/python -m observatory.sources.federal_reserve
"""

import xml.etree.ElementTree as ET
import zipfile

from observatory.sources import tables
from observatory.sources.download import download

SOURCE = "frb_h10"
URL = "https://www.federalreserve.gov/datadownload/Output.aspx?rel=H10&filetype=zip"
SERIES = {"RXI_N.B.IN": "inr_per_usd"}      # the Board's name -> ours
MOST_BYTES = 500_000_000                    # unpacked
MISSING = -9999.0


def parse(path, wanted):
    """The long table of the wanted series, {the Board's name: ours}. Missing observations are NaN."""
    rows = []
    with zipfile.ZipFile(path) as z:
        member = next(i for i in z.infolist() if i.filename.endswith("_data.xml"))
        if member.file_size > MOST_BYTES:
            raise ValueError(f"{member.filename} is unexpectedly large: {member.file_size} bytes")
        with z.open(member) as f:
            for _, element in ET.iterparse(f, events=("end",)):
                if element.tag.rsplit("}", 1)[-1] != "Series":
                    continue
                if name := wanted.get(element.get("SERIES_NAME")):
                    for observed in element:
                        if observed.tag.rsplit("}", 1)[-1] == "Obs":
                            value = float(observed.get("OBS_VALUE"))
                            rows.append((observed.get("TIME_PERIOD"), name, None if value == MISSING else value))
                element.clear()
    return tables.need(tables.long_table(rows), wanted.values(), path)


def main():
    tables.save(parse(download(URL, tables.raw(SOURCE, "h10.zip")), SERIES), SOURCE)


if __name__ == "__main__":
    main()
