"""
Builds observatory.html: one file holding the page in web/ and the data it shows.

Nothing is fetched when the page runs, so it opens by double-click.
"""

import base64
import json
import os
import re

import numpy as np

from observatory import day_systems, market
from observatory.shared import FIRST_DAY, ROOT, replacing
from observatory.sources import nifty_500

WEB = os.path.join(ROOT, "web")
OUTPUT = os.path.join(ROOT, "observatory.html")
FONT = "fonts/RedHatDisplay.woff2"


def _number(value, digits):
    return None if np.isnan(value) else round(float(value), digits)


def day_rows(days):
    """[date, log volatility, log depth below peak, log return]"""
    return [[f"{day.date:%Y-%m-%d}", _number(day.log_volatility, 3), _number(day.depth, 3),
             _number(day.log_return, 4)] for day in days.itertuples()]


def assemble(days, systems, crowd="", web=WEB):
    """
    web/index.html with its styles, scripts and data written into it. `systems` is
    what lies inside the days, and `crowd` their companies, which the page keeps as
    text and decodes one day at a time.
    """
    def read(name):
        with open(os.path.join(web, name), encoding="utf-8") as f:
            return f.read()

    data = json.dumps({"days": days, "systems": systems},
                      separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    html = read("index.html")
    html = re.sub(r'(<script type="application/json" id="data">).*?(</script>)',
                  lambda m: m[1] + data + m[2], html)
    html = html.replace('id="crowd">', 'id="crowd">' + crowd, 1)
    with open(os.path.join(web, FONT), "rb") as f:
        font = "data:font/woff2;base64," + base64.b64encode(f.read()).decode()
    html = re.sub(r'<link rel="stylesheet" href="([\w./-]+)">',
                  lambda m: f"<style>\n{read(m[1]).replace(FONT, font)}</style>", html)
    return re.sub(r'<script src="([\w./-]+)"></script>', lambda m: f"<script>\n{read(m[1])}</script>", html)


def build(output=OUTPUT):
    """Write the page from what is on disk."""
    raw = nifty_500.load()
    days = [day for day in day_rows(market.measure(raw)) if day[0] >= FIRST_DAY]
    systems, crowd, shown = day_systems.build(raw, [day[0] for day in days])
    shown = set(shown)
    with replacing(output) as f:
        f.write(assemble([day for day in days if day[0] in shown], systems, crowd))
    print(f"Page: {len(shown):,} days, {os.path.getsize(output) / 1e6:.1f} MB")
