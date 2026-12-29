"""The one command: its environment and what it says on a first run. No network."""

import subprocess
import sys

import pytest

import run_observatory
from observatory import companies, page, update
from observatory.sources import nifty_500


def test_a_half_made_environment_is_made_again(tmp_path, monkeypatch):
    python = tmp_path / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.symlink_to(sys.executable)
    requirements = tmp_path / "requirements.txt"
    requirements.write_text("")
    calls = []
    monkeypatch.setattr(run_observatory, "ENVIRONMENT", tmp_path / ".venv")
    monkeypatch.setattr(run_observatory, "REQUIREMENTS", requirements)
    monkeypatch.setattr(run_observatory, "environment_python", lambda: python)
    monkeypatch.setattr(run_observatory, "has_pip", lambda python: False)
    monkeypatch.setattr(run_observatory.venv, "create", lambda *a, **k: calls.append(k))
    monkeypatch.setattr(run_observatory.subprocess, "run",
                        lambda command, **k: subprocess.CompletedProcess(command, 0))
    with pytest.raises(SystemExit):
        run_observatory.ensure_environment()
    assert calls == [{"with_pip": True, "clear": True}]


def launch(tmp_path, monkeypatch, arrives=True, present=False):
    inside, steps = tmp_path / "companies.npz", []
    if present:
        inside.write_text("")
    monkeypatch.setattr(run_observatory, "ensure_git", lambda: steps.append("git"))
    monkeypatch.setattr(run_observatory, "ensure_environment", lambda: None)
    monkeypatch.setattr(companies, "COMPANIES", str(inside))
    monkeypatch.setattr(nifty_500, "load", lambda: "something")
    monkeypatch.setattr(page, "build", lambda: steps.append("build"))
    monkeypatch.setattr(run_observatory.webbrowser, "open", lambda url: steps.append("open") or True)

    def fetch(sources=update.SOURCES, force=False, refetch=False):
        steps.append(f"fetch {len(sources)}" + (" now" if force else "") + (" whole" if refetch else ""))

    def rebuild():
        steps.append("rebuild")
        if arrives:
            inside.write_text("")
    monkeypatch.setattr(update, "fetch", fetch)
    monkeypatch.setattr(update, "build", rebuild)
    return steps


@pytest.mark.parametrize("arrives", [True, False])
def test_first_run_opens_early_and_reports_the_stocks_honestly(tmp_path, monkeypatch, capsys, arrives):
    steps = launch(tmp_path, monkeypatch, arrives)
    assert run_observatory.main([]) == 0
    others = len(update.SOURCES) - 1
    assert steps == ["git", "fetch 1 now", "build", "open", f"fetch {others} now", "rebuild", "build"]
    said = capsys.readouterr().out
    assert ("The stocks are in" in said) == arrives and ("Run this again" in said) != arrives


@pytest.mark.parametrize("arguments, expected", [
    ([], ["git", f"fetch {len(update.SOURCES)}", "rebuild", "build", "open"]),
    (["--offline"], ["rebuild", "build", "open"]),
    (["--refetch", "--no-browser"], ["git", f"fetch {len(update.SOURCES)} whole", "rebuild", "build"]),
])
def test_later_runs_update_before_opening(tmp_path, monkeypatch, arguments, expected):
    steps = launch(tmp_path, monkeypatch, present=True)
    assert run_observatory.main(arguments) == 0
    assert steps == expected


@pytest.mark.parametrize("answer", [FileNotFoundError(), 1])
def test_without_git_it_says_where_to_get_it(monkeypatch, answer):
    def run(command, **_):
        if isinstance(answer, Exception):
            raise answer
        return subprocess.CompletedProcess(command, answer)
    monkeypatch.setattr(run_observatory.subprocess, "run", run)
    with pytest.raises(SystemExit, match="https://git-scm.com/downloads"):
        run_observatory.ensure_git()
