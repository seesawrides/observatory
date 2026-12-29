"""
Consumer price inflation and real GDP growth from the Ministry of Statistics
(MoSPI).

Access: MoSPI's portal asks automated clients to use its MCP server
(https://esankhyiki.mospi.gov.in/llms.txt), and to keep the source, unit and
reference period with the figures. No key or account. No separate data licence
was found.

Series carry their base year in the name and are stored apart (slow_series.py
joins them). Dates are the start of the period measured, not the day of release.
A base that is no longer published is fetched only if it is not stored yet.

Run: .venv/bin/python -m observatory.sources.mospi
"""

import json
import os
import time
import urllib.error
import urllib.request

import pandas as pd

from observatory.sources import tables
from observatory.sources.download import TIMEOUT, USER_AGENT, Blocked, open_url, refused, wait_turn

SOURCE = "mospi"
URL = "https://mcp.mospi.gov.in/"
PAGE_SIZE = 100          # larger pages are answered with HTTP 400
TRIES, PAUSE = 4, 3      # the server at times answers a good query with HTTP 400, and the next time in full
MAX_PAGES = 60           # the largest query needs 26; more means a filter is missing
# Later estimates replace earlier ones for the same year.
ESTIMATES = ["First Advance Estimates", "Second Advance Estimates", "Provisional Estimates",
             "First Revised Estimates", "Second Revised Estimates", "Third Revised Estimates",
             "Final Estimates", "Additional Revision"]
MONTHS = {name: i for i, name in enumerate(
    "January February March April May June July August September October November December".split(), 1)}
QUARTER_MONTH = {"Q1": 4, "Q2": 7, "Q3": 10, "Q4": 1}        # April-March financial year
# Datasets of a base that has ended: label -> (a series of it, its last period).
CLOSED = {"cpi 2012": ("cpi_2012base", "2025-12-01"),
          "gdp 2011-12": ("gdp_growth_quarterly_2011_12base_current_pct_real", "2025-07-01")}


class Session:
    """The smallest MCP client that can call a tool."""

    def __init__(self, opener=open_url):
        self.opener, self.session_id, self.calls = opener, None, 0

    def _post(self, message):
        headers = {"User-Agent": USER_AGENT, "Content-Type": "application/json",
                   "Accept": "application/json, text/event-stream"}
        if self.session_id:
            headers["Mcp-Session-Id"] = self.session_id
        wait_turn(URL)
        try:
            request = urllib.request.Request(URL, json.dumps(message).encode(), headers)
            with self.opener(request, timeout=TIMEOUT) as r:
                self.session_id = r.headers.get("Mcp-Session-Id") or self.session_id
                text = r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if blocked := refused(e, URL):
                raise blocked from e
            raise
        events = [line[5:] for line in text.splitlines() if line.startswith("data:")]
        text = events[-1] if events else text
        return json.loads(text) if text.strip() else {}

    def _send(self, method, params=None, notify=False):
        message = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            message["params"] = params
        if not notify:
            self.calls += 1
            message["id"] = self.calls
        return self._post(message)

    def _page(self, dataset, query):
        for attempt in range(1, TRIES + 1):
            reply = self._send("tools/call", {"name": "get_data",
                                              "arguments": {"dataset": dataset, "filters": query}})
            body = json.loads(reply["result"]["content"][0]["text"])
            if "data" in body:
                return body
            problem = str(body.get("error", body))
            if any(code in problem for code in ("401 Client", "403 Client", "429 Client")):
                raise Blocked(f"MoSPI refused the request: {problem[:120]}")
            if attempt == TRIES:
                raise ValueError(problem[:200])
            time.sleep(PAUSE * attempt)

    def data(self, dataset, filters):
        """Every record for one query, following the pages."""
        if self.session_id is None:
            self._send("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                      "clientInfo": {"name": "observatory", "version": "1.0"}})
            self._send("notifications/initialized", notify=True)
        records, page, total = [], 1, None
        while True:
            query = {**filters, "limit": str(PAGE_SIZE), "page": str(page)}
            body = self._page(dataset, query)
            records += body["data"]
            meta = body.get("meta_data") or {}
            pages, total = meta.get("totalPages", 1), meta.get("totalRecords", total)
            if pages > MAX_PAGES:
                raise ValueError(f"{pages} pages for {dataset} {filters}; narrow the query")
            if page >= pages:
                if total is not None and len(records) != total:
                    raise ValueError(f"got {len(records)} of {total} records for {dataset} {filters}")
                return records
            page += 1


def month_date(record):
    return pd.Timestamp(int(record["year"]), MONTHS[record["month"]], 1)


def fiscal_date(year, month):
    """year is '2025-26'; January to March fall in the second calendar year."""
    start = int(str(year)[:4])
    return pd.Timestamp(start + (month < 4), month, 1)


def number(value):
    return None if value in (None, "", "-") else str(value).replace(",", "")


def monthly(records, fields):
    """fields: {series name: key in the record}."""
    return [(month_date(r), series, number(r.get(key))) for r in records for series, key in fields.items()]


def latest_estimates(records):
    """One record per period: the one with the most final revision."""
    best = {}
    for r in records:
        revision = r.get("revision")
        rank = ESTIMATES.index(revision) if revision else -1     # ValueError on a new name
        key = (r["year"], r.get("quarter"))
        if key not in best or rank > best[key][0]:
            best[key] = (rank, r)
    return [r for _, r in best.values()]


def prefer_later(*tables_of_rows):
    """Rows from each table in turn; where two have a value, the later table wins."""
    best = {}
    for rows in tables_of_rows:
        for date, series, value in rows:
            if value is not None:
                best[date, series] = value
    return [(date, series, value) for (date, series), value in best.items()]


def real_growth(records, series):
    return [(fiscal_date(r["year"], QUARTER_MONTH[r["quarter"]]), series, number(r.get("constant_price")))
            for r in latest_estimates(records)]


def datasets(session):
    """{label: function returning rows}. Each is fetched and stored on its own."""
    out = {}
    for base, state, code in (("2012", "99", {"group_code": "0"}), ("2024", "1", {"division_code": "0"})):
        query = {"base_year": base, "state_code": state, "sector_code": "3", **code}
        fields = {f"cpi_{base}base": "index", f"cpi_inflation_{base}base_pct": "inflation"}
        # One dataset, so a failed "Current" can never leave "Back" in its place.
        out[f"cpi {base}"] = lambda q=query, f=fields: prefer_later(
            *(monthly(session.data("CPI", {**q, "series": s}), f) for s in ("Back", "Current")))
    for base in ("2011-12", "2022-23"):
        query = {"base_year": base, "series": "Current", "frequency_code": "Quarterly", "indicator_code": "22"}
        series = f"gdp_growth_quarterly_{base.replace('-', '_')}base_current_pct_real"
        out[f"gdp {base}"] = lambda q=query, s=series: real_growth(session.data("NAS", q), s)
    return out


def still_wanted(wanted):
    """Leave out a base that has ended and is already stored to its end."""
    if not os.path.exists(tables.path(SOURCE)):
        return wanted
    ends = tables.load(SOURCE).groupby("series")["date"].max()
    done = {label for label, (series, last) in CLOSED.items()
            if series in ends and ends[series] >= pd.Timestamp(last)}
    return {label: fetch for label, fetch in wanted.items() if label not in done}


def main():
    tables.update(SOURCE, still_wanted(datasets(Session())))


if __name__ == "__main__":
    main()
