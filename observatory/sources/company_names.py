"""
Company names by NSE symbol, from two Wikipedia pages: the list of companies
listed on the National Stock Exchange, and the NIFTY 500's constituents.

Licence: Wikipedia's text is CC BY-SA 4.0; credit Wikipedia. Read through the
public API, two requests. Wikimedia asks automated clients to give a contact
address, which this project does not send.

Run: .venv/bin/python -m observatory.sources.company_names
"""

import html
import json
import re

import pandas as pd

from observatory.sources import tables
from observatory.sources.download import download

SOURCE = "company_names"
URL = ("https://en.wikipedia.org/w/api.php?action=parse&page={page}&prop=wikitext"
       "&format=json&formatversion=2&redirects=1")
LIST = "List_of_companies_listed_on_the_National_Stock_Exchange_of_India"
INDEX = "NIFTY_500"
LISTED = re.compile(r"\{\{\s*NSE\s*\|\s*([^}|]+?)\s*\}\}\s*\|\|([^\n]*)", re.IGNORECASE)
MINIMUM = 1000      # far fewer names means a page changed shape


def clean(text):
    """A table cell as plain text."""
    text = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>|<!--.*?-->", "", text, flags=re.DOTALL)
    text = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", text)
    text = re.sub(r"\{\{[^}]*\}\}|'{2,}", "", text)
    return " ".join(html.unescape(text).split())


def parse_list(text):
    return {html.unescape(m[1]).upper(): clean(m[2].split("||")[0]) for m in LISTED.finditer(text)}


def parse_index(text):
    """Rows of the constituents table: name, industry, symbol, series, ISIN."""
    names = {}
    for row in text[text.find("== Constituents =="):].split("\n|-"):
        cells = [cell.strip() for cell in row.split("\n|") if cell.strip()]
        if len(cells) >= 5 and cells[4].startswith("IN"):
            names[cells[2].upper()] = clean(cells[0])
    return names


def table(listed, index):
    """The index page is kept up to date more closely, so its names win."""
    names = {**listed, **index}
    return pd.DataFrame(sorted((s, n) for s, n in names.items() if n), columns=["symbol", "name"])


def main():
    pages = {}
    for page in (LIST, INDEX):
        with open(download(URL.format(page=page), tables.raw(SOURCE, f"{page}.json")), encoding="utf-8") as f:
            pages[page] = json.load(f)["parse"]["wikitext"]
    names = table(parse_list(pages[LIST]), parse_index(pages[INDEX]))
    if len(names) < MINIMUM:
        raise RuntimeError(f"only {len(names)} names found; keeping what is stored")
    tables.save(names, SOURCE)


if __name__ == "__main__":
    main()
