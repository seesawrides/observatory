#!/usr/bin/env python3
"""
Updates the data, builds the observatory and opens it.

    python3 run_observatory.py

It needs Python 3.12 or newer, git and a connection. The start files beside it
do the same with a click.

The first run also installs the packages it uses into .venv, inside this folder,
and downloads the stock history since 2011. The galaxy opens before that
download. Later runs ask only for what is out of date.

    --offline      build from the data already here
    --refetch      ask every source now, and fetch the whole index history again
    --no-browser   build without opening the page
"""

import argparse
import hashlib
import os
import subprocess
import sys
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENVIRONMENT = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"
OLDEST_PYTHON = (3, 12)


def environment_python():
    windows = os.name == "nt"
    return ENVIRONMENT / ("Scripts" if windows else "bin") / ("python.exe" if windows else "python")


def has_pip(python):
    return python.exists() and subprocess.run([python, "-m", "pip", "--version"], capture_output=True).returncode == 0


def create_environment():
    try:
        venv.create(ENVIRONMENT, with_pip=True, clear=True)
    except (subprocess.CalledProcessError, OSError) as e:
        sys.exit(f"Python could not create its environment ({e}).\n"
                 "On Debian or Ubuntu, run this first: sudo apt install python3-venv")


def ensure_environment():
    """Continue in .venv, creating or updating it when requirements.txt has changed."""
    if sys.version_info < OLDEST_PYTHON:
        sys.exit("The observatory needs Python {}.{} or newer.\n"
                 "Install it from https://www.python.org/downloads/ and start this again.".format(*OLDEST_PYTHON))
    python = environment_python()
    wanted = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()
    stamp = ENVIRONMENT / "requirements.sha256"
    if not python.exists() or not stamp.exists() or stamp.read_text() != wanted:
        print("Setting up (first run, or the requirements changed)...", flush=True)
        if not has_pip(python):
            create_environment()
        installed = subprocess.run([python, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                                    "-r", REQUIREMENTS])
        if installed.returncode:
            sys.exit("The packages it needs could not be installed (see above).\n"
                     "Check the connection and start this again.")
        stamp.write_text(wanted)
    if Path(sys.prefix).resolve() != ENVIRONMENT.resolve():
        sys.exit(subprocess.run([python, __file__, *sys.argv[1:]]).returncode)


def ensure_git():
    """The stock history is a git repository. On a Mac, asking for the version offers to install git."""
    try:
        found = subprocess.run(["git", "--version"], capture_output=True).returncode == 0
    except OSError:
        found = False
    if not found:
        sys.exit("The observatory needs git to download the stock history.\n"
                 "Install it from https://git-scm.com/downloads and start this again.")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Update the data, build the observatory and open it.")
    parser.add_argument("--offline", action="store_true", help="build from the data already here")
    parser.add_argument("--refetch", action="store_true", help="ask every source now, and for the whole index history")
    parser.add_argument("--no-browser", action="store_true", help="build without opening the page")
    args = parser.parse_args(argv)
    if not args.offline:
        ensure_git()
    ensure_environment()
    return run(args)


def run(args):
    from observatory import companies, page, update
    from observatory.sources import nifty_500

    def build_and_show(show):
        page.build()
        opened = show and not args.no_browser and webbrowser.open(Path(page.OUTPUT).as_uri())
        if show and not opened:
            print(f"Open this file in a browser: {page.OUTPUT}")

    waiting = not args.offline and not os.path.exists(companies.COMPANIES)
    if waiting:     # first run: the index is enough to open the galaxy
        update.fetch([update.INDEX], force=True, refetch=args.refetch)
    elif not args.offline:
        update.fetch(refetch=args.refetch)
    if nifty_500.load() is None:
        print("There is no index data yet, and it could not be fetched. Check the connection and run this again.")
        return 1

    if waiting:
        build_and_show(show=True)
        print("\nThe galaxy is ready. Now downloading the stock history (once only; this takes several minutes).\n"
              "When it is done, reload the page to see the stocks of each day.\n", flush=True)
        update.fetch([s for s in update.SOURCES if s != update.INDEX], force=True)
    update.build()
    build_and_show(show=not waiting)
    if waiting:
        print("\nThe stocks are in. Reload the page." if os.path.exists(companies.COMPANIES) else
              "\nThe stock history could not be prepared (see the summary above). Run this again to retry.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
