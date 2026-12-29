"""Filling missing sessions from other copies of the exchange's files. No network."""

import io
import json
import os
import urllib.error
import zipfile

import pandas as pd
import pytest

from observatory import by_hand, companies
from observatory.sources import nifty_500, nse_archive, nse_gaps

D = pd.Timestamp


def web(answers, asked_for=None):
    """A download() that writes answers[url], or says there is no such file."""
    def download(url, path):
        if asked_for is not None:
            asked_for.append(url)
        if url not in answers:
            raise urllib.error.HTTPError(url, 404, "Not Found", None, None)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        body = answers[url]
        with open(path, "wb") as f:
            f.write(body if isinstance(body, bytes) else body.encode())
        return path
    return download


def udiff(day, count=3):
    lines = ["TradDt,SctySrs,TckrSymb,ISIN,OpnPric,HghPric,LwPric,ClsPric,LastPric,PrvsClsgPric,TtlTradgVol,TtlTrfVal,"
             "TtlNbOfTxsExctd,FinInstrmNm"]
    lines += [f"{day:%Y-%m-%d},EQ,C{i},INE{i:09d},10,12,9,11,11,10,100,1100,5,Company {i}" for i in range(count)]
    return "\n".join(lines) + "\n"


def test_a_file_in_the_newer_layout_is_read(tmp_path):
    path = tmp_path / "2025-05-06.csv"
    path.write_text(udiff(D("2025-05-06")))
    table = nse_archive.parse_file(str(path), "gaps")
    assert (table["date"] == D("2025-05-06")).all()
    row = table.iloc[0]
    assert (row["symbol"], row["prev_close"], row["open"], row["close"], row["volume"]) == ("C0", 10, 10, 11, 100)


def test_mismatched_closes_point_to_the_missing_dates():
    days = pd.to_datetime(["2020-01-30", "2020-01-31", "2020-02-03", "2020-02-04"])
    found = pd.DataFrame({"day": days, "before": [pd.NaT, *days[:-1]], "agree": [None, 0.99, 0.02, 0.99],
                          "rows": [1500, 1500, 1500, 300]})
    wanted = nse_gaps.candidates(found, {D("2020-01-31"), D("2020-02-05")})
    # Between the mismatched pair, a broken file, and a session only the index had.
    assert wanted == [D("2020-02-01"), D("2020-02-02"), D("2020-02-04"), D("2020-02-05")]


def test_the_next_copy_is_asked_when_one_has_another_days_file(tmp_path, monkeypatch):
    monkeypatch.setattr(nse_gaps, "MIN_SHARES", 2)
    day = D("2025-05-06")
    (first, _), (second, _), (third, extension) = nse_gaps.company_urls(day)
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as z:
        z.writestr("bhav.csv", udiff(day))
    calls = []
    download = web({second: udiff(D("2025-05-05")), third: packed.getvalue()}, calls)
    asked = nse_gaps.Asked(str(tmp_path / "asked.json"), now=pd.Timestamp("2026-12-29", tz="UTC").to_pydatetime())

    absent = D("2025-05-07")
    assert nse_gaps.fill_companies([day, absent], str(tmp_path), asked, download) == [day]
    assert [p.name for p in (tmp_path / "raw/companies").iterdir()] == ["2025-05-06" + extension]
    calls.clear()
    again = nse_gaps.Asked(str(tmp_path / "asked.json"), now=asked.now)
    nse_gaps.fill_companies([absent], str(tmp_path), again, download)
    assert not calls            # known to be absent


def test_a_recent_day_is_asked_for_again_later(tmp_path):
    now = pd.Timestamp("2026-12-29 12:00", tz="UTC").to_pydatetime()
    asked = nse_gaps.Asked(str(tmp_path / "asked.json"), now=now)
    asked.note("u")
    assert asked.skip("u", D("2026-12-28"))
    later = nse_gaps.Asked(str(tmp_path / "asked.json"), now=now + pd.Timedelta(hours=13))
    assert not later.skip("u", D("2026-12-28"))
    assert later.skip("u", D("2025-01-01"))


def index_file(day, close, change, stamp="%d-%m-%Y"):
    return (f"Index Name,Index Date,Closing Index Value,Points Change\n"
            f"Nifty 500,{day.strftime(stamp)},{close},{change}\nIndia VIX,{day.strftime(stamp)},15,1\n"
            f"Nifty Unknown,{day.strftime(stamp)},-,-\n")


def test_an_index_close_comes_from_its_own_file_or_the_next_ones_change(tmp_path):
    sessions = [D("2020-01-31"), D("2020-02-01"), D("2020-02-03"), D("2020-02-04")]
    url = lambda day: f"{nse_gaps.POWERNSE}index_closes/{day:%Y}/{day:%Y-%m-%d}.csv"
    answers = {url(sessions[0]): index_file(sessions[0], 9800, -50),
               url(sessions[2]): index_file(sessions[2], 9600, 60.5)}
    asked = nse_gaps.Asked(str(tmp_path / "asked.json"))
    rows = nse_gaps.index_closes([sessions[1]], sessions, str(tmp_path), asked, web(answers))
    got = {(day, series): close for day, series, close in rows.itertuples(index=False)}
    assert got[sessions[1], "nifty_500"] == 9539.5 and got[sessions[1], "india_vix"] == 14
    assert got[sessions[0], "nifty_500"] == 9800        # the day before, to compare levels

    # A copy of another day is thrown away, not believed.
    wrong = {url(sessions[3]): index_file(sessions[2], 9600, 60.5)}
    assert nse_gaps.index_closes([sessions[3]], sessions[2:], str(tmp_path), asked,
                                 web(wrong))["date"].tolist() == [sessions[2]] * 2


def test_a_month_first_date_is_understood(tmp_path):
    path = tmp_path / "x.csv"
    path.write_text(index_file(D("2023-04-06"), 100, 1, "%m-%d-%Y"))
    assert nse_gaps.read_closes(str(path), D("2023-04-06"))["nifty_500"] == (100, 99)


def test_a_stored_close_is_never_replaced(tmp_path):
    raw, yahoo = str(tmp_path / "raw.csv"), tmp_path / "y" / "yahoo.csv"
    yahoo.parent.mkdir()
    rows = pd.DataFrame({"timestamp": pd.to_datetime(["2020-01-31"]), "close": [9800.0],
                         "source": nifty_500.PRIMARY_TICKER})
    merged, _, _ = nifty_500.merge(None, rows)
    nifty_500.save(merged, raw)
    days = pd.bdate_range("2020-01-01", "2020-01-31")
    pd.DataFrame({"date": days, "series": "india_vix", "close": 14.0}).to_csv(yahoo, index=False)
    found = pd.DataFrame([(D("2020-01-31"), "nifty_500", 9801.0), (D("2020-02-01"), "nifty_500", 9539.5),
                          (D("2020-01-31"), "india_vix", 14.0), (D("2020-02-01"), "india_vix", 15.0)],
                         columns=["date", "series", "close"])

    assert nse_gaps.add_closes(found, raw, str(yahoo)) == 2
    assert nifty_500.load(raw)["close"].tolist() == [9800, 9539.5]
    assert pd.read_csv(yahoo)["close"].tail(2).tolist() == [14, 15]
    assert nse_gaps.add_closes(found, raw, str(yahoo)) == 0


def test_newer_corporate_actions_are_kept_and_left_out(tmp_path):
    day = D("2026-12-28")
    lists = [{"symbol": "OLD", "exDate": "28-Dec-2026", "subject": "Bonus 1:10"},
             {"symbol": "C", "exDate": "28-Dec-2026", "subject": "Interim Dividend - Rs 5 Per Share"}]
    url = f"{nse_gaps.POWERNSE}corporate_actions/2026/2026-12-28.json"
    asked = nse_gaps.Asked(str(tmp_path / "asked.json"))
    sessions = [D(by_hand.ACTIONS_LISTED_UNTIL), day, D("2026-12-29")]
    assert nse_gaps.write_actions(sessions, str(tmp_path), asked, web({url: json.dumps(lists)})) == 1
    ours = set(by_hand.rows("corporate_actions"))
    assert companies.corporate_actions(str(tmp_path / "actions.csv")) == ours | {("OLD", "2026-12-28")}
    assert companies.corporate_actions(str(tmp_path / "none.csv")) == ours


def test_a_broken_list_of_actions_is_fetched_again(tmp_path):
    path = tmp_path / "x.json"
    path.write_text("<html>")
    assert nse_gaps.read_actions(str(path)) == set() and not path.exists()


@pytest.mark.parametrize("subject, changes", [
    ("De-Merger", True), ("Scheme Of Arrangment", True), ("Capital Reduction", True),
    ("Face Value Split (Sub-Div)", True), ("Rights 2:5 @ Premium Rs 75", True), ("Interim Dividend - Rs 5 Per Share", False),
    ("Annual General Meeting", False)])
def test_which_actions_change_a_price(subject, changes):
    assert bool(nse_gaps.CHANGES_PRICE.search(subject)) == changes
