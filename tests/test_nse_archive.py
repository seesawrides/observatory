"""The archive of daily price files: what is downloaded, read and kept. No network."""

import os
import subprocess

import pandas as pd
import pytest

from observatory.sources import nse_archive

FULL_HEADER = ("SYMBOL, SERIES, DATE1, PREV_CLOSE, OPEN_PRICE, HIGH_PRICE, LOW_PRICE, LAST_PRICE, "
               "CLOSE_PRICE, AVG_PRICE, TTL_TRD_QNTY, TURNOVER_LACS, NO_OF_TRADES, DELIV_QTY, DELIV_PER\n")


def bhav(day, rows):
    stamp = day.strftime("%d-%b-%Y")
    return FULL_HEADER + "".join(
        f"{s}, EQ, {stamp}, {p}, {o}, {c}, {c}, {c}, {c}, 0, {v}, 0, 0, -, -\n" for s, p, o, c, v in rows)


def write_day(archive, named, inside, rows):
    folder = archive / "data"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"sec_bhavdata_full_{named:%d%m%Y}.csv").write_text(bhav(inside, rows))


def panel(archive, cache):
    index = nse_archive.refresh_panel(str(archive), str(cache))
    return nse_archive.load_days(nse_archive.choose_days(index), str(cache))


def test_holiday_copies_are_dropped_and_cache_reads_only_new_files(tmp_path, capsys):
    d1, holiday, d2 = pd.Timestamp("2020-01-01"), pd.Timestamp("2020-01-02"), pd.Timestamp("2021-01-04")
    write_day(tmp_path, d1, d1, [("AAA", 10, 10, 11, 5)])
    write_day(tmp_path, holiday, d1, [("AAA", 10, 10, 11, 5)])   # copy under the holiday's name
    cache = tmp_path / "cache"

    rows = panel(tmp_path, cache)
    assert len(rows) == 1 and rows["file"].iloc[0].endswith("01012020.csv")

    write_day(tmp_path, d2, d2, [("AAA", 11, 11, 12, 5)])
    assert list(panel(tmp_path, cache)["date"]) == [d1, d2]
    assert "1 new or changed" in capsys.readouterr().out.splitlines()[-1]


def test_changed_and_removed_files_replace_what_was_cached(tmp_path):
    d1, d2 = pd.Timestamp("2020-01-01"), pd.Timestamp("2020-01-02")
    write_day(tmp_path, d1, d1, [("AAA", 10, 10, 11, 5)])
    write_day(tmp_path, d2, d2, [("AAA", 11, 11, 12, 5)])
    panel(tmp_path, tmp_path / "cache")
    write_day(tmp_path, d1, d1, [("AAA", 10, 10, 11, 5), ("BBB", 20, 20, 21.5, 5)])
    os.remove(tmp_path / "data" / f"sec_bhavdata_full_{d2:%d%m%Y}.csv")
    rows = panel(tmp_path, tmp_path / "cache")
    assert list(rows["symbol"]) == ["AAA", "BBB"] and set(rows["date"]) == {d1}


def test_archive_update_never_resets_a_repository_it_did_not_clone(tmp_path):
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    inner = tmp_path / "nse"
    (inner / ".git").mkdir(parents=True)          # broken clone: git would walk up
    with pytest.raises(RuntimeError):
        nse_archive.update(str(inner), url="unused")


def test_an_interrupted_first_download_starts_again(tmp_path):
    source = tmp_path / "source"
    write_day(source, pd.Timestamp("2020-01-01"), pd.Timestamp("2020-01-01"), [("AAA", 10, 10, 11, 5)])
    git = ["git", "-C", str(source), "-c", "user.name=t", "-c", "user.email=t@example.com"]
    for command in (["init", "--quiet"], ["add", "."], ["commit", "--quiet", "-m", "x"]):
        subprocess.run(git + command, check=True)
    (tmp_path / "nse.part" / ".git").mkdir(parents=True)
    for _ in range(2):          # clone, then update
        assert nse_archive.update(str(tmp_path / "nse"), url=source.as_uri())
    assert len(nse_archive.list_files(str(tmp_path / "nse"))) == 1 and not (tmp_path / "nse.part").exists()
