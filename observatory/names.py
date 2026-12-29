"""How a company's name is written on the page."""

import os
import re

import pandas as pd

from observatory import by_hand
from observatory.sources import tables

# "Limited", also as the exchange cuts it off.
LIMITED = {"LTD", "LTD-", "LIMITED", "LIMITE", "LIMIT", "LIM", "LI", "L", "LT"}
SMALL = {"AND", "OF", "THE", "FOR", "IN"}


def plain_name(name, symbol):
    """A company's name as people write it: no "Ltd", and capitals only where they belong."""
    words = [w for w in re.sub(r"\s+", " ", name).strip().split(" ") if w]
    while len(words) > 1 and words[-1].upper().strip(".,") in LIMITED:
        words.pop()
    if words:
        words[-1] = {"Co.": "Company", "Corp.": "Corporation"}.get(words[-1], words[-1])
    if not words:
        return symbol
    if " ".join(words) != " ".join(words).upper():
        return " ".join(words)

    def write(word, first):
        bare = re.sub(r"[^A-Z]", "", word)
        if bare in SMALL and not first:
            return word.lower()
        # Initials stay capitals: no vowels, or the way its symbol is written.
        if len(bare) == 2 or len(bare) <= 4 and (symbol == bare or not re.search(r"[AEIOUY]", bare)):
            return word
        if "'" in word:
            return word.capitalize()
        return re.sub(r"[A-Z]+", lambda m: m[0] if m.start() else m[0].capitalize(), word)
    return " ".join(write(w, i == 0) for i, w in enumerate(words))


def written(symbols, changes, listed=None):
    """
    The name of each symbol: the one kept by hand, else the one Wikipedia gives, each looked up
    under its earlier symbols too, else the symbol itself. `listed` is Wikipedia's table.
    """
    path = tables.path("company_names")
    if listed is None and os.path.exists(path):
        listed = pd.read_csv(path, keep_default_na=False)
    given = {} if listed is None else dict(zip(listed["symbol"], listed["name"]))
    ours = dict(by_hand.rows("company_names"))
    earlier = {}
    for _, old, new in changes:                  # oldest first, so chains build up
        earlier.setdefault(new, []).extend([old, *earlier.get(old, [])])

    def name(symbol):
        for s in (symbol, *earlier.get(symbol, [])):
            if s in ours:
                return ours[s]
            if given.get(s):
                return plain_name(given[s], symbol)
        return symbol
    return [name(symbol) for symbol in symbols]
