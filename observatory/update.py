"""
Fetch what is out of date, then rebuild what is worked out from it.

Each source runs in its own Python process with a time limit, all at once, so
one that fails, hangs or is blocked cannot stop the others. The one that fills
their gaps runs after them. A source that answered is not asked again for a
while. Nothing here raises.

Run: .venv/bin/python -m observatory.update    (asks every source now)
"""

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from typing import NamedTuple

import pandas as pd

from observatory.shared import EXTERNAL, ROOT, replacing
from observatory.sources import nifty_500, nse_archive, nse_gaps, tables

CHECKED = os.path.join(EXTERNAL, "checked.json")     # when each source last answered

# Lines a loader prints when it succeeded but something is off. The second group
# also means it should be asked again next time.
NOTABLE = ("WARNING",)
INCOMPLETE = ("not stored:", "store unchanged")
# A source with nothing stored yet gets longer; after that its own limit keeps a
# launch from waiting on a server that does not answer.
FIRST_FETCH = 600
FIRST_ARCHIVE = 3 * 3600


class Source(NamedTuple):
    name: str
    module: str
    proof: str          # what exists once a first fetch is complete
    seconds: int        # allowed after that
    hours: float        # an answer stays fresh
    first: int = FIRST_FETCH


INDEX = Source("NIFTY 500", "observatory.sources.nifty_500", nifty_500.FILE, 30, 0.5)
ARCHIVE = Source("Company prices", "observatory.sources.nse_archive",
                 os.path.join(nse_archive.ARCHIVE, ".git"), 100, 0.5, FIRST_ARCHIVE)
# Looks for what the first two lack, so it runs after the others.
GAPS = Source("Missing sessions", "observatory.sources.nse_gaps", nse_gaps.ACTIONS, 60, 0.5)
SOURCES = [
    INDEX,
    ARCHIVE,
    Source("India VIX and sectors", "observatory.sources.yahoo_india", tables.path("yahoo_india"), 45, 0.5),
    Source("Rupee", "observatory.sources.federal_reserve", tables.path("frb_h10"), 30, 20),
    Source("Rupee, newest days", "observatory.sources.ecb", tables.path("ecb"), 30, 6),
    Source("RBI policy rate", "observatory.sources.bis", tables.path("bis"), 45, 20),
    Source("Inflation and GDP", "observatory.sources.mospi", tables.path("mospi"), 60, 20),
    Source("Company names", "observatory.sources.company_names", tables.path("company_names"), 30, 7 * 24),
    GAPS,
]
# (name, module, seconds): run in this order, each reads what is on disk.
STEPS = [
    ("Companies", "observatory.companies", 900),
    ("Complete days", "observatory.complete_days", 120),
    ("Inflation and growth", "observatory.slow_series", 120),
]


def time_limit(source):
    """Seconds this source gets now."""
    return source.seconds if os.path.exists(source.proof) else source.first


def last_date(path):
    """The newest date in a stored table; '' for anything else, or a table with no rows."""
    if not path.endswith(".csv"):
        return ""
    try:
        table = pd.read_csv(path, usecols=lambda column: column in ("date", "timestamp"))
        return str(table.iloc[:, 0].max())[:10] if table.size else ""
    except (OSError, ValueError):
        return "none"


def run_module(module, seconds, *arguments, root=ROOT):
    """'ok' (with any warnings the module printed), or a one-line failure reason."""
    # No settings or packages from outside the project; UTF-8 on every system.
    command = [sys.executable, "-E", "-s", "-X", "utf8", "-m", module, *arguments]
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, encoding="utf-8", timeout=seconds)
    except subprocess.TimeoutExpired:
        return f"FAILED: no answer after {seconds}s"
    except OSError as e:
        return f"FAILED: {e}"
    if done.returncode:
        lines = done.stderr.strip().splitlines()
        return "FAILED: " + (lines[-1][:160] if lines else f"exit code {done.returncode}")
    notes = [line.strip() for line in done.stdout.splitlines() if any(k in line for k in NOTABLE + INCOMPLETE)]
    return "ok, with warnings: " + " | ".join(notes) if notes else "ok"


def answered_in_full(status):
    return status.startswith("ok") and not any(k in status for k in INCOMPLETE)


def read_checked(path=CHECKED):
    try:
        with open(path, encoding="utf-8") as f:
            return {name: datetime.fromisoformat(when) for name, when in json.load(f).items()}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def stale(sources, checked, now):
    return [s for s in sources if s.name not in checked
            or not timedelta(0) <= now - checked[s.name] < timedelta(hours=s.hours)]


def fetch(sources=SOURCES, force=False, refetch=False, root=ROOT, path=CHECKED):
    """
    Ask the out-of-date sources, all at once; all of them with force. With refetch, the index is
    asked for its whole history. Returns {name: status}.
    """
    now = datetime.now(timezone.utc)
    due = list(sources) if force or refetch else stale(sources, read_checked(path), now)
    if not due:
        print("The data was checked a short while ago.")
        return {}

    def ask(source):
        arguments = ["--refetch"] if refetch and source == INDEX else []
        status = run_module(source.module, time_limit(source), *arguments, root=root)
        print(f"  {source.name}: {'done' if status.startswith('ok') else 'failed'}", flush=True)
        return status

    print(f"Updating {len(due)} source(s)...", flush=True)
    others = [s for s in due if s != GAPS]
    with ThreadPoolExecutor(len(due)) as pool:
        results = {s.name: status for s, status in zip(others, pool.map(ask, others))}
    if GAPS in due:
        results[GAPS.name] = ask(GAPS)

    checked = read_checked(path) | {name: now for name, status in results.items() if answered_in_full(status)}
    with replacing(path) as f:
        json.dump({name: when.isoformat(timespec="seconds") for name, when in checked.items()}, f)
    print("\nSources (last date of data on disk):")
    for source in due:
        print(f"  {source.name:24} {last_date(source.proof):10}  {results[source.name]}")
    return results


def build(steps=STEPS, root=ROOT):
    """Rebuild what is worked out from the sources, one step after another."""
    for name, module, seconds in steps:
        status = run_module(module, seconds, root=root)
        if status != "ok":
            print(f"  {name}: {status}")


if __name__ == "__main__":
    fetch(force=True)
    build()
