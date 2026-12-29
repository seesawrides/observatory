"""What several parts need: where things lie, what a day is measured over, and safe writing."""

import os
from contextlib import contextmanager
from datetime import timedelta, timezone

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")               # downloaded or worked out; git ignores it
EXTERNAL = os.path.join(DATA, "external")
DERIVED = os.path.join(DATA, "derived")

# The first day shown: from here the companies, sector indices and India VIX are all available.
# Earlier history is still used, so a fall from the 2008 peak is measured in full.
FIRST_DAY = "2012-04-02"
WINDOW = 60             # sessions behind every "how closely it moved with"
FEWEST = 48             # of them needed to say so

INDIA = timezone(timedelta(hours=5, minutes=30))
SETTLED_HOUR = 16       # the exchange closes at 15:30; before this hour today's figures may be partial


def last_settled_day(now=None):
    """The newest date whose session is surely over."""
    now = now or pd.Timestamp.now(tz=INDIA)
    return pd.Timestamp(now.date()) - pd.Timedelta(days=int(now.hour < SETTLED_HOUR))


@contextmanager
def replacing(path, mode="w"):
    """Open a file for writing that takes its name only once it is whole."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    text = {} if "b" in mode else {"encoding": "utf-8", "newline": ""}
    with open(path + ".part", mode, **text) as f:
        yield f
    os.replace(path + ".part", path)
