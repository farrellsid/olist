"""Unit test for D4's survey-send rule reconstruction, run through the actual
sql/20_survey_rule.sql text (not a reimplementation) on a tiny synthetic analysis_orders table.

rule_date = least(date(delivered) + 1, est_date + 2): whichever trigger fires first wins."""
from __future__ import annotations

import duckdb

from olist import paths

SQL = (paths.SQL / "20_survey_rule.sql").read_text(encoding="utf-8")


def _build(rows):
    con = duckdb.connect()
    con.execute("create table analysis_orders (order_id varchar, days_late integer, "
                "delivered_ts timestamp, est_date date, sent_date date)")
    con.executemany("insert into analysis_orders values (?, ?, ?, ?, ?)", rows)
    con.execute(SQL)
    return con


def test_ontime_delivery_uses_delivered_plus_one():
    # delivered+1 = 01-06, est+2 = 01-12: delivered+1 fires first
    con = _build([("o1", 0, "2018-01-05", "2018-01-10", "2018-01-06")])
    row = con.execute("select rule_date, diff_days from survey_rule where order_id = 'o1'").fetchone()
    assert str(row[0]) == "2018-01-06"
    assert row[1] == 0


def test_very_late_delivery_uses_promise_plus_two_backstop():
    # delivered+1 = 01-21 (11 days late), est+2 = 01-12: the backstop fires first
    con = _build([("o1", 11, "2018-01-20", "2018-01-10", "2018-01-12")])
    row = con.execute("select rule_date, diff_days from survey_rule where order_id = 'o1'").fetchone()
    assert str(row[0]) == "2018-01-12"
    assert row[1] == 0


def test_diff_days_is_signed_distance_from_rule_to_actual_send():
    # rule_date (delivered+1) = 01-06; actual sent 2 days later
    con = _build([("o1", 0, "2018-01-05", "2018-01-20", "2018-01-08")])
    row = con.execute("select rule_date, diff_days from survey_rule where order_id = 'o1'").fetchone()
    assert str(row[0]) == "2018-01-06"
    assert row[1] == 2
