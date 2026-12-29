"""The updater: sources run apart, fail apart, and are asked again only when due. No network."""

import importlib.util
import threading
import time

import pytest

from observatory import update
from observatory.sources import nse_archive, nse_gaps

Source = update.Source


def test_one_failing_and_one_hanging_source_do_not_stop_the_run(tmp_path):
    (tmp_path / "bad.py").write_text("raise SystemExit('boom')\n")
    (tmp_path / "hang.py").write_text("import time\ntime.sleep(30)\n")
    (tmp_path / "good.py").write_text("print('fine')\n")
    sources = [Source("bad", "bad", "", 10, 1, 10), Source("hang", "hang", "", 1, 1, 1),
               Source("good", "good", "", 10, 1, 10)]

    def ask(**options):
        return update.fetch(sources, root=str(tmp_path), path=str(tmp_path / "checked.json"), **options)

    status = ask()
    assert status["bad"].startswith("FAILED") and "boom" in status["bad"]
    assert "no answer" in status["hang"]
    assert status["good"] == "ok"
    assert sorted(ask()) == ["bad", "hang"]        # the one that answered is left alone
    assert sorted(ask(force=True)) == ["bad", "good", "hang"]


def test_warnings_from_a_successful_source_are_reported(tmp_path):
    (tmp_path / "warn.py").write_text("print('WARNING: x shrank')\nprint('  not stored: y')\n")
    status = update.run_module("warn", 10, root=str(tmp_path))
    assert status == "ok, with warnings: WARNING: x shrank | not stored: y"
    assert not update.answered_in_full(status)
    assert update.answered_in_full("ok, with warnings: WARNING: x shrank")


def test_a_source_with_nothing_stored_gets_longer(tmp_path):
    stored = tmp_path / "x.csv"
    source = Source("x", "x", str(stored), 30, 1)
    assert update.time_limit(source) == update.FIRST_FETCH
    stored.write_text("a\n1\n")
    assert update.time_limit(source) == 30 and update.last_date(str(stored)) == ""


def test_the_newest_date_of_a_table(tmp_path):
    table = tmp_path / "x.csv"
    table.write_text("symbol,date\n")
    assert update.last_date(str(table)) == ""
    table.write_text("symbol,date\nX,2026-12-24\nY,2026-12-01\n")
    assert update.last_date(str(table)) == "2026-12-24"


def test_an_interrupted_first_look_for_gaps_keeps_its_long_limit():
    assert update.GAPS.proof == nse_gaps.ACTIONS       # the last file it writes


def test_the_archive_steps_fit_in_their_limit():
    assert 2 * nse_archive.FETCH_TIMEOUT < update.ARCHIVE.seconds


def test_every_listed_module_exists():
    for module in [s.module for s in update.SOURCES] + [module for _, module, _ in update.STEPS]:
        assert importlib.util.find_spec(module), module


def test_missing_sessions_are_looked_for_after_everything_else(tmp_path, monkeypatch):
    done, lock = [], threading.Lock()

    def run_module(module, *_, **__):
        time.sleep(0 if module == update.GAPS.module else 0.05)
        with lock:
            done.append(module)
        return "ok"

    monkeypatch.setattr(update, "run_module", run_module)
    update.fetch(force=True, path=str(tmp_path / "checked.json"))
    assert len(done) == len(update.SOURCES) and done[-1] == update.GAPS.module


@pytest.mark.parametrize("refetch, expected", [(True, ("--refetch",)), (False, ())])
def test_only_the_index_is_told_to_fetch_everything_again(tmp_path, monkeypatch, refetch, expected):
    told = {}

    def run_module(module, seconds, *arguments, root):
        told[module] = arguments
        return "ok"

    monkeypatch.setattr(update, "run_module", run_module)
    update.fetch(refetch=refetch, path=str(tmp_path / "checked.json"))
    assert told.pop(update.INDEX.module) == expected and not any(told.values())
