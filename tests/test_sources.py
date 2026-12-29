"""The loaders: downloading, storing, and reading what each source sends. No network."""

import io
import json
import os
import threading
import time
import urllib.error
import zipfile

import numpy as np
import pandas as pd
import pytest

from observatory.sources import bis, company_names, download, ecb, federal_reserve, mospi, tables, yahoo_india


@pytest.fixture(autouse=True)
def no_waiting(tmp_path, monkeypatch):
    monkeypatch.setattr(download, "PAUSE", 0)
    monkeypatch.setattr(download, "PAUSES", {})
    monkeypatch.setattr(mospi, "PAUSE", 0)
    monkeypatch.setattr(tables, "EXTERNAL", str(tmp_path))


# ---- downloading ----

class FakeResponse(io.BytesIO):
    def __init__(self, body, status=200, headers=None):
        super().__init__(body)
        self.status = status
        self.headers = {"Content-Length": str(len(body)), **(headers or {})}


def test_a_truncated_download_continues(tmp_path):
    path = str(tmp_path / "raw" / "a.txt")

    def truncated(request, timeout):
        return FakeResponse(b"hel", headers={"ETag": '"v1"', "Content-Length": "5"})

    with pytest.raises(OSError):
        download.download("https://example.test/a", path, opener=truncated)
    assert not os.path.exists(path)

    def rest(request, timeout):
        assert request.get_header("Range") == "bytes=3-"
        assert request.get_header("If-range") == '"v1"'
        return FakeResponse(b"lo", status=206, headers={"ETag": '"v1"'})

    assert download.download("https://example.test/a", path, opener=rest) == path
    assert open(path, "rb").read() == b"hello"
    assert os.listdir(tmp_path / "raw") == ["a.txt"]


@pytest.mark.parametrize("code", [401, 403, 429])
def test_refusal_raises_blocked_once(tmp_path, code):
    calls = []

    def opener(request, timeout):
        calls.append(1)
        raise urllib.error.HTTPError(request.full_url, code, "no", {}, None)

    with pytest.raises(download.Blocked):
        download.download("https://example.test/a", str(tmp_path / "a.txt"), opener=opener)
    assert len(calls) == 1


def test_requests_to_one_host_keep_their_distance_from_several_threads(monkeypatch):
    monkeypatch.setattr(download, "PAUSES", {"h": 0.05})
    starts, lock = [], threading.Lock()

    def ask():
        download.wait_turn("https://h/x")
        with lock:
            starts.append(time.monotonic())

    threads = [threading.Thread(target=ask) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    starts.sort()
    assert all(b - a > 0.04 for a, b in zip(starts, starts[1:]))


# ---- storing ----

def test_a_shrinking_table_keeps_its_previous_copy():
    long = tables.long_table([(f"2020-01-0{day}", "a", day) for day in (1, 2, 3)])
    tables.save(long, "x")
    tables.save(long.iloc[:1], "x")
    assert len(tables.load("x")) == 1 and len(pd.read_csv(tables.path("x") + ".previous")) == 3


def test_one_failing_dataset_keeps_the_others_and_stored_rows(capsys):
    tables.update("t", {"a": lambda: [("2025-01-01", "a", 1)], "b": lambda: [("2025-01-01", "b", 2)]})

    def broken():
        raise ValueError("boom")

    tables.update("t", {"a": lambda: [("2025-02-01", "a", 3)], "b": broken})
    out = tables.load("t")
    assert sorted(zip(out["series"], out["value"])) == [("a", 1), ("a", 3), ("b", 2)]
    assert "not stored: b" in capsys.readouterr().out


def test_a_refusal_stops_but_keeps_what_was_fetched():
    def refused():
        raise download.Blocked("HTTP 429")

    later = []
    with pytest.raises(download.Blocked):
        tables.update("t", {"a": lambda: [("2025-01-01", "a", 1)], "b": refused, "c": lambda: later.append(1)})
    assert not later and list(tables.load("t")["series"]) == ["a"]


# ---- reading ----

def test_the_federal_reserve_file(tmp_path):
    xml = ('<m:Root xmlns:m="urn:m" xmlns:kf="urn:kf" xmlns:frb="urn:frb"><kf:Series SERIES_NAME="X_N.B">'
           '<frb:Obs OBS_STATUS="A" OBS_VALUE="1.5" TIME_PERIOD="2020-01-02"/>'
           '<frb:Obs OBS_STATUS="ND" OBS_VALUE="-9999" TIME_PERIOD="2020-01-03"/>'
           '</kf:Series></m:Root>')
    path = tmp_path / "r.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("R_data.xml", xml)

    df = federal_reserve.parse(path, {"X_N.B": "x"})
    assert df["value"].iloc[0] == 1.5 and np.isnan(df["value"].iloc[1])
    with pytest.raises(ValueError, match="series not found"):
        federal_reserve.parse(path, {"X_N.B": "x", "Y_N.B": "y"})


def test_the_bis_file(tmp_path):
    csv_text = ('FREQ:Frequency,REF_AREA:Reference area,TIME_PERIOD:Time period,OBS_VALUE:Value\n'
                'D: Daily,IN: India,2020-01-02,5.15\n'
                'D: Daily,BR: Brazil,2020-01-02,4.5\n'
                'M: Monthly,IN: India,2020-01,5.15\n'
                'D: Daily,IN: India,2020-01-03,NaN\n')
    path = tmp_path / "b.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("b.csv", csv_text)

    df = bis.parse(path)
    assert list(df["series"]) == [bis.SERIES] * 2
    assert df["value"].iloc[0] == 5.15 and np.isnan(df["value"].iloc[1])
    with pytest.raises(ValueError, match="series not found"):
        bis.parse(path, wanted={"FREQ": "D", "REF_AREA": "ZZ"})


def test_an_announced_rate_is_used_only_after_the_bis_stops():
    table = pd.DataFrame({"date": pd.to_datetime(["2026-10-19", "2026-12-04"]),
                          "series": "policy_rate_india", "value": [5.5, None]})
    decisions = [("2026-10-07", "5.5", "url"), ("2026-12-04", "6.0", "url")]
    out = bis.with_announced(table, decisions)
    assert out["value"].tolist() == [5.5, 6.0] and len(out) == 2
    caught_up = out.assign(value=[5.5, 6.25])
    assert bis.with_announced(caught_up, decisions) is caught_up


def test_rupees_per_dollar_from_rates_per_euro(tmp_path):
    path = tmp_path / "exr.csv"
    path.write_text("KEY,FREQ,CURRENCY,TIME_PERIOD,OBS_VALUE\nx,D,INR,2026-12-28,110\nx,D,USD,2026-12-28,1.1\n"
                    "x,D,USD,2026-12-29,1.2\n")
    rates = ecb.parse(path)
    assert rates.values.tolist() == [[pd.Timestamp("2026-12-28"), "inr_per_usd", 100.0]]


class Reply(io.BytesIO):
    headers = {"Mcp-Session-Id": "s1"}


def mcp_server(pages):
    """pages: the body of each get_data answer, in order."""
    bodies = iter(pages)

    def opener(request, timeout):
        message = json.loads(request.data)
        if message["method"] != "tools/call":
            return Reply(b"{}")
        result = {"result": {"content": [{"text": json.dumps(next(bodies))}]}}
        return Reply(b"event: message\ndata: " + json.dumps(result).encode() + b"\n\n")

    return opener


def test_mospi_follows_pages():
    pages = [{"data": [1], "meta_data": {"totalPages": 2}}, {"data": [2], "meta_data": {"totalPages": 2}}]
    assert mospi.Session(mcp_server(pages)).data("CPI", {}) == [1, 2]


@pytest.mark.parametrize("body, error", [
    ({"error": "400 Client Error"}, ValueError),
    ({"error": "429 Client Error: Too Many Requests"}, download.Blocked),
    ({"error": "Max retries exceeded: <connection at 0x7f4294>"}, ValueError),    # not a refusal
    ({"data": [], "meta_data": {"totalPages": 4000}}, ValueError),
])
def test_mospi_errors(body, error):
    with pytest.raises(error):
        mospi.Session(mcp_server([body] * mospi.TRIES)).data("WPI", {})


def test_mospi_is_asked_again_when_it_stumbles():
    pages = [{"error": "400 Client Error: Bad Request"}, {"data": [1], "meta_data": {}}]
    assert mospi.Session(mcp_server(pages)).data("NAS", {}) == [1]


def test_financial_year_dates_and_latest_estimate():
    assert mospi.fiscal_date("2025-26", 4) == pd.Timestamp("2025-04-01")
    assert mospi.fiscal_date("2025-26", 1) == pd.Timestamp("2026-01-01")
    records = [{"year": "2024-25", "quarter": "Q4", "revision": revision, "constant_price": value}
               for revision, value in [("Provisional Estimates", "2"), ("First Advance Estimates", "1")]]
    assert mospi.real_growth(records, "gdp") == [(pd.Timestamp("2025-01-01"), "gdp", "2")]


def test_current_release_wins_over_back_series():
    day, later = pd.Timestamp("2013-01-01"), pd.Timestamp("2013-02-01")
    back = [(day, "cpi", "105.1"), (day, "inflation", "10.5")]
    current = [(day, "cpi", "104.6"), (day, "inflation", None), (later, "cpi", "105.3")]
    assert sorted(mospi.prefer_later(back, current)) == [
        (day, "cpi", "104.6"), (day, "inflation", "10.5"), (later, "cpi", "105.3")]


def test_mospi_rejects_a_short_answer():
    pages = [{"data": [1], "meta_data": {"totalPages": 1, "totalRecords": 2}}]
    with pytest.raises(ValueError):
        mospi.Session(mcp_server(pages)).data("RBI", {})


def test_an_ended_base_is_not_asked_for_again():
    wanted = dict.fromkeys(["cpi 2012", "cpi 2024", "gdp 2011-12", "gdp 2022-23"])
    assert mospi.still_wanted(wanted) == wanted
    tables.save(tables.long_table([("2025-12-01", "cpi_2012base", 1),
                                   ("2025-04-01", "gdp_growth_quarterly_2011_12base_current_pct_real", 1)]), "mospi")
    assert list(mospi.still_wanted(wanted)) == ["cpi 2024", "gdp 2011-12", "gdp 2022-23"]


def test_a_recent_yahoo_fetch_must_agree_with_what_is_stored(monkeypatch):
    monkeypatch.setattr(yahoo_india, "TICKERS", {"a": ("A", "A"), "b": ("B", "B")})
    monkeypatch.setattr(yahoo_india, "MIN_ROWS", 3)
    days = pd.bdate_range("2020-01-01", periods=6)
    table = lambda dates, level: pd.DataFrame(
        {"date": dates, "open": level, "high": level, "low": level, "close": level, "volume": 0.0})
    yahoo_india.run(lambda ticker, start: table(days[:5], 100.0), pause=0)

    asked = []

    def later(ticker, start):
        asked.append(start)
        return table(days[2:], 100.0 if ticker == "A" else 250.0)     # B now serves something else

    yahoo_india.run(later, pause=0)
    out = tables.load(yahoo_india.SOURCE)
    assert asked == [days[4] - yahoo_india.OVERLAP] * 2
    assert len(out[out["series"] == "a"]) == 6
    assert list(out.loc[out["series"] == "b", "close"].unique()) == [100.0]


def test_company_names_from_both_pages():
    listed = company_names.parse_list("|-\n| {{NSE|AAA}} || [[Aaa Limited|Aaa]] <ref>x</ref>\n"
                                      "|-\n| {{NSE|M&amp;M}} || Mahindra &amp; Mahindra || more\n")
    assert listed == {"AAA": "Aaa", "M&M": "Mahindra & Mahindra"}
    index = company_names.parse_index("== Constituents ==\n{|\n|-\n|Aaa Industries\n|Metals\n|AAA\n|EQ\n|INE1\n|}")
    assert index == {"AAA": "Aaa Industries"}
    assert dict(company_names.table(listed, index).values) == {"AAA": "Aaa Industries", "M&M": "Mahindra & Mahindra"}
