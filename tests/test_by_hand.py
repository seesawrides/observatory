"""The lists kept by hand, and the names they lead to."""

import csv

import pandas as pd
import pytest

from observatory import by_hand, names


@pytest.mark.parametrize("name, columns", [
    ("company_names", 2), ("corporate_actions", 2), ("funds", 1), ("rbi_decisions", 3), ("renames", 3)])
def test_every_list_is_whole_and_repeats_nothing(name, columns):
    rows = by_hand.rows(name)
    assert rows and all(len(row) == columns and all(row) for row in rows)
    assert len(set(rows)) == len(rows)
    with open(by_hand.path(name), encoding="utf-8") as f:
        dates = [i for i, column in enumerate(next(csv.reader(f))) if column == "date"]
    assert all(f"{pd.Timestamp(row[i]):%Y-%m-%d}" == row[i] for row in rows for i in dates)


def test_the_actions_end_where_the_fetched_lists_begin():
    assert max(day for _, day in by_hand.rows("corporate_actions")) <= by_hand.ACTIONS_LISTED_UNTIL


@pytest.mark.parametrize("given, symbol, written", [
    ("TATA MOTORS LTD", "TATAMOTORS", "Tata Motors"), ("Aaa Industries Limited", "AAA", "Aaa Industries"),
    ("STATE BANK OF INDIA", "SBIN", "State Bank of India"), ("ABB INDIA LIMITED", "ABB", "ABB India"),
    ("REDDY'S LAB LTD.", "DRREDDY", "Reddy's Lab"), ("Some Co.", "SOME", "Some Company"), ("  ", "XYZ", "XYZ")])
def test_names_are_written_as_people_write_them(given, symbol, written):
    assert names.plain_name(given, symbol) == written


def test_a_name_is_found_by_hand_then_listed_then_under_an_old_symbol(monkeypatch):
    monkeypatch.setattr(by_hand, "rows", lambda name: [("AAA", "Ours")])
    listed = pd.DataFrame({"symbol": ["AAA", "OLD", "BBB"], "name": ["Theirs Ltd", "Old Name Ltd", "Bbb Ltd"]})
    changes = [(pd.Timestamp("2012-05-01"), "OLD", "MID"), (pd.Timestamp("2013-05-01"), "MID", "NEW")]
    assert names.written(["AAA", "BBB", "NEW", "ZZZ"], changes, listed) == ["Ours", "Bbb", "Old Name", "ZZZ"]
