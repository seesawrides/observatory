"""
NSE daily bhavcopy archive, from https://github.com/tilak999/NSE-Data-bank

A third-party copy of NSE's files with no licence file; see README.md.
The repository is treated as data only: nothing in it is ever run.

  update         clone only the files that are used, or fetch the newest commit
  refresh_panel  parse the files that are new or changed into a yearly cache
  load_days      every security on the chosen days, from that cache

Days this copy lacks are fetched from others by nse_gaps.py, and read here too.

Dates come from inside each file, not from its name: on many holidays the
previous day's file is saved again under the holiday's date.

Run: .venv/bin/python -m observatory.sources.nse_archive
"""

import glob
import os
import re
import shutil
import signal
import subprocess
from datetime import datetime

import pandas as pd

from observatory.shared import DERIVED, EXTERNAL, replacing

URL = "https://github.com/tilak999/NSE-Data-bank"
ARCHIVE = os.path.join(EXTERNAL, "nse")
CACHE = os.path.join(DERIVED, "nse_panel")
GIT_TIMEOUT = 3 * 3600 - 60   # the first download
FETCH_TIMEOUT = 45            # each step of a later update; two fit in the launcher's limit
FIRST_YEAR = 2011             # one year of run-up to the first day shown, April 2012

# folder -> (file name pattern, format of the date in the name). The old layout
# repeats days the main folder has; a few of its files a year are read because
# only they carry ISINs, which tell funds and renamed companies apart.
FOLDERS = {
    "data": (re.compile(r"sec_bhavdata_full_(\d{8})\.csv"), "%d%m%Y"),
    "historic_data": (re.compile(r"cm(0[1-7](?:JAN|APR|JUL|OCT)\d{4})bhav\.csv"), "%d%b%Y"),
}
# source column -> our column, for each of the two layouts
FULL = {"SYMBOL": "symbol", "SERIES": "series", "DATE1": "date", "PREV_CLOSE": "prev_close",
        "OPEN_PRICE": "open", "HIGH_PRICE": "high", "LOW_PRICE": "low", "CLOSE_PRICE": "close",
        "TTL_TRD_QNTY": "volume"}
OLD = {"SYMBOL": "symbol", "SERIES": "series", "TIMESTAMP": "date", "PREVCLOSE": "prev_close",
       "OPEN": "open", "HIGH": "high", "LOW": "low", "CLOSE": "close", "TOTTRDQTY": "volume",
       "ISIN": "isin"}
# NSE's present layout, in the files that fill the archive's holes.
UDIFF = {"TckrSymb": "symbol", "SctySrs": "series", "TradDt": "date", "PrvsClsgPric": "prev_close",
         "OpnPric": "open", "HghPric": "high", "LwPric": "low", "ClsPric": "close", "TtlTradgVol": "volume",
         "ISIN": "isin"}
GAP_FILE = re.compile(r"(\d{4}-\d\d-\d\d)\.csv(\.zip)?")
INDEX_COLUMNS = ["file", "folder", "named", "inside", "size", "mtime"]
NUMERIC = ["prev_close", "open", "high", "low", "close", "volume"]


def _git(args, cwd=None, timeout=GIT_TIMEOUT):
    """git with no hooks, no symlinks, no credentials and no prompts."""
    command = ["git", "-c", "core.hooksPath=" + os.devnull, "-c", "core.symlinks=false",
               "-c", "credential.helper=", "-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=60", *args]
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    # git starts helpers of its own, so a time limit has to stop the whole group.
    process = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, start_new_session=True)
    try:
        out, err = process.communicate(timeout=timeout)
    except BaseException:
        if hasattr(os, "killpg"):
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
        process.communicate()
        raise
    if process.returncode:
        raise RuntimeError(f"git {args[0]} failed: {err.strip()[-300:]}")
    return out.strip()


def wanted_patterns(today=None):
    """Sparse-checkout patterns, one group per year, so the download can resume."""
    last = (today or datetime.now()).year
    groups = []
    for year in range(FIRST_YEAR, last + 1):
        groups.append([f"/data/sec_bhavdata_full_????{year}.csv"]
                      + [f"/historic_data/cm0[1-7]{month}{year}bhav.csv" for month in ("JAN", "APR", "JUL", "OCT")])
    groups.append(["/data/sec_bhavdata_full_????20[2-9]?.csv"])    # so that years to come arrive too
    return groups


def _own_repository(path):
    """reset --hard must never reach the project repository around us."""
    try:
        top = _git(["rev-parse", "--show-toplevel"], cwd=path)
    except (OSError, RuntimeError):
        return False
    return os.path.realpath(top) == os.path.realpath(path)


def _clear_locks(path):
    """A git stopped part way leaves lock files that would fail every later run."""
    for lock in glob.glob(os.path.join(glob.escape(path), ".git", "**", "*.lock"), recursive=True):
        os.remove(lock)


def _resumable(partial):
    """Whether an earlier first download got far enough to be continued."""
    if not os.path.isdir(os.path.join(partial, ".git")) or not _own_repository(partial):
        return False
    try:
        _git(["rev-parse", "--verify", "--quiet", "HEAD^{tree}"], cwd=partial)
    except RuntimeError:        # stopped during the clone itself
        return False
    return True


def _download(path, url):
    """
    A first download of only the files that are read. It arrives a year at a
    time in <path>.part, which a later run picks up where this one stopped.
    """
    partial = path + ".part"
    if _resumable(partial):
        _clear_locks(partial)
    else:
        shutil.rmtree(partial, ignore_errors=True)
        _git(["clone", "--depth", "1", "--no-tags", "--quiet", "--filter=blob:none", "--no-checkout", url, partial])
    first, *others = groups = wanted_patterns()
    _git(["sparse-checkout", "set", "--no-cone", *first], cwd=partial)
    _git(["reset", "--hard", "--quiet", "HEAD"], cwd=partial)
    print(f"  downloaded part 1 of {len(groups)}", flush=True)
    for number, group in enumerate(others, 2):
        _git(["sparse-checkout", "add", *group], cwd=partial)
        print(f"  downloaded part {number} of {len(groups)}", flush=True)
    os.replace(partial, path)


def update(path=ARCHIVE, url=URL):
    """Download or update the archive. Returns the commit time of what is on disk."""
    if not os.path.isdir(os.path.join(path, ".git")):
        if os.path.isdir(path) and os.listdir(path):
            raise RuntimeError(f"{path} is not a git clone; not touching it.")
        if os.path.isdir(path):
            os.rmdir(path)
        _download(path, url)
    else:
        if not _own_repository(path):
            raise RuntimeError(f"{path} is not the top of its own repository; not touching it.")
        _clear_locks(path)
        _git(["fetch", "--depth", "1", "--no-tags", "--quiet", "origin"], cwd=path, timeout=FETCH_TIMEOUT)
        _git(["reset", "--hard", "--quiet", "FETCH_HEAD"], cwd=path, timeout=FETCH_TIMEOUT)
    return _git(["log", "-1", "--format=%cI"], cwd=path)


def parse_file(path, folder):
    """One daily file as a table. Returns None for an empty or non-CSV file."""
    try:
        table = pd.read_csv(path, skipinitialspace=True)
    except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError):
        return None
    table.columns = [str(c).strip() for c in table.columns]
    layouts = {"data": [FULL], "historic_data": [OLD]}.get(folder, [FULL, OLD, UDIFF])
    names = next((n for n in layouts if set(FULL.values()) <= {n.get(c) for c in table.columns}), None)
    if names is None or table.empty:
        return None
    table = table.rename(columns=names)[[v for k, v in names.items() if k in table.columns]]
    for column in ("symbol", "series"):
        table[column] = table[column].astype(str).str.strip()
    for column in NUMERIC:
        table[column] = pd.to_numeric(table[column], errors="coerce")
    stamp = str(table["date"].iloc[0]).strip()
    layout = "%Y-%m-%d" if stamp[:4].isdigit() else "%d-%b-%Y" if len(stamp) == 11 else "%d-%b-%y"
    table["date"] = pd.Timestamp(datetime.strptime(stamp.title(), layout))
    if "isin" not in table.columns:
        table["isin"] = None
    return table


def gaps_folder(path):
    """The files that fill the archive's holes lie beside it, where git does not reach."""
    return os.path.join(os.path.dirname(os.path.abspath(path)), "nse_gaps", "raw", "companies")


def list_files(path=ARCHIVE):
    """{relative path: (folder, date in the name, size, mtime)}."""
    found = {}
    for folder, (pattern, date_format) in FOLDERS.items():
        directory = os.path.join(path, folder)
        if not os.path.isdir(directory):
            continue
        for entry in os.scandir(directory):
            match = pattern.fullmatch(entry.name)
            if match and entry.is_file(follow_symlinks=False):
                named = pd.Timestamp(datetime.strptime(match[1].title(), date_format))
                if named.year < FIRST_YEAR:
                    continue
                stat = entry.stat()
                found[f"{folder}/{entry.name}"] = (folder, named, stat.st_size, stat.st_mtime_ns)
    if found and os.path.isdir(gaps_folder(path)):
        for entry in os.scandir(gaps_folder(path)):
            if match := GAP_FILE.fullmatch(entry.name):
                stat = entry.stat()
                found[f"gaps/{entry.name}"] = ("gaps", pd.Timestamp(match[1]), stat.st_size, stat.st_mtime_ns)
    return found


def choose_days(index):
    """
    One file per trading date. index rows: file, folder, named, inside.
    Prefer a file fetched because the archive's own was missing or broken, then
    the main folder, then a file whose name agrees with its content.
    """
    index = index.dropna(subset=["inside"])
    index = index[index["inside"] >= pd.Timestamp(FIRST_YEAR, 1, 1)]
    ranked = index.assign(
        other=lambda t: t["folder"].map({"gaps": 0, "data": 1}).fillna(2),
        misnamed=lambda t: t["named"] != t["inside"])
    ranked = ranked.sort_values(["inside", "other", "misnamed", "file"])
    return ranked.drop_duplicates("inside")


def refresh_panel(path=ARCHIVE, cache=CACHE):
    """
    Read new or changed files into the cache: one table per year, so that no
    step has to hold the whole archive in memory. Returns one line per file read.
    """
    files = list_files(path)
    if not files:
        raise FileNotFoundError(f"no bhavcopy files under {path}")
    index_file = os.path.join(cache, "index.pkl")
    if os.path.exists(index_file):
        index = pd.read_pickle(index_file)      # written by this function only
    else:
        index = pd.DataFrame(columns=INDEX_COLUMNS).astype({"named": "datetime64[us]"})
    known = {f: (s, m) for f, s, m in zip(index["file"], index["size"], index["mtime"])}
    stale = {f for f in known if f not in files or files[f][2:] != known[f]}
    fresh = {f for f in files if f not in known or f in stale}
    print(f"  archive: {len(files)} files, {len(fresh)} new or changed")

    years = {files[f][1].year for f in fresh} | set(index.loc[index["file"].isin(stale), "named"].dt.year)
    for year in sorted(years):
        lines, tables = [], []
        year_file = os.path.join(cache, f"{year}.pkl")
        in_year = index["named"].dt.year == year
        if index.loc[in_year, "inside"].notna().any():
            kept = pd.read_pickle(year_file)
            tables.append(kept[~kept["file"].isin(stale)])
        for name in sorted(f for f in fresh if files[f][1].year == year):
            folder, named, size, mtime = files[name]
            table = parse_file(os.path.join(gaps_folder(path), os.path.basename(name)) if folder == "gaps"
                               else os.path.join(path, name), folder)
            inside = table["date"].iloc[0] if table is not None else pd.NaT
            lines.append((name, folder, named, inside, size, mtime))
            if table is not None:
                tables.append(table.assign(file=name))
        index = index[~(index["file"].isin(stale) & in_year)]
        index = pd.concat([x for x in (index, pd.DataFrame(lines, columns=INDEX_COLUMNS)) if len(x)],
                          ignore_index=True)
        tables = [t for t in tables if len(t)]
        if tables:
            rows = pd.concat(tables, ignore_index=True)
            for column in ("symbol", "series", "isin", "file"):
                rows[column] = rows[column].astype("category")
            _write_pickle(rows, year_file)
        _write_pickle(index, index_file)
    return index


def _write_pickle(value, path):
    with replacing(path, "wb") as f:
        pd.to_pickle(value, f)


def load_days(days, cache=CACHE):
    """The rows of some lines of choose_days(index), read from the yearly cache."""
    tables = []
    for year in sorted(days["named"].dt.year.unique()):
        rows = pd.read_pickle(os.path.join(cache, f"{year}.pkl"))
        tables.append(rows[rows["file"].isin(days["file"])])
    return pd.concat(tables, ignore_index=True)


def main():
    print(f"  archive commit: {update()}")
    days = choose_days(refresh_panel())
    print(f"  {len(days)} trading days, {days['inside'].min():%Y-%m-%d} to {days['inside'].max():%Y-%m-%d}")


if __name__ == "__main__":
    main()
