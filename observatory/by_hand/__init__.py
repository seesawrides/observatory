"""
Lists kept by hand, for what no source says. Every copy of the project gets the same ones.

  company_names.csv      how the page writes companies that Wikipedia's lists lack, or write oddly.
                         Checked in December 2026 against the names in the exchange's own files. The
                         name is the one a company goes by today or, if it is gone, the last it had.
                         A company in neither list is shown by its symbol: a code is better than a
                         wrong name.
  corporate_actions.csv  days on which a price changed because of what the company did with its
                         shares (bonus, rights issue, demerger), too small for
                         companies.suspect_jumps or opening like an ordinary day. From the
                         exchange's daily lists, for every company and day shown up to
                         ACTIONS_LISTED_UNTIL. sources/nse_gaps.py fetches the later ones.
  renames.csv            changed symbols that prices do not show, because the shares stopped trading
                         for longer than companies.RENAME_GAP, or days were missing between the two
                         sides. From the exchange's list of symbol changes.
  funds.csv              funds listed after the last file with ISINs (mid-2021), whose symbols do
                         not say so and that have been among the most traded.
  rbi_decisions.csv      interest rate decisions newer than the BIS file, from the RBI's press
                         releases. Each is used only until the BIS has it.
"""

import csv
import os

FOLDER = os.path.dirname(os.path.abspath(__file__))
ACTIONS_LISTED_UNTIL = "2026-12-24"


def path(name):
    return os.path.join(FOLDER, f"{name}.csv")


def rows(name):
    """The rows of one list, as tuples, without its header."""
    with open(path(name), encoding="utf-8", newline="") as f:
        return [tuple(row) for row in csv.reader(f)][1:]
