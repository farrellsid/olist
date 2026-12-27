"""Unit test for olist/timing.py build(): writes results/timing.json with the right shape and
numbers, computed by SQL over a tiny synthetic connection (not real data)."""
from __future__ import annotations

import json

import duckdb
import pytest

from olist import timing


@pytest.fixture
def synthetic_con():
    con = duckdb.connect()
    con.execute("create table analysis_orders (order_id varchar, days_late integer, "
                "is_late boolean, delivered_ts timestamp, sent_date date, answer_ts timestamp, "
                "review_score integer)")
    con.executemany(
        "insert into analysis_orders values (?, ?, ?, ?, ?, ?, ?)",
        [
            # on time, answered after delivery
            ("o1", 0, False, "2018-01-05 10:00:00", "2018-01-06", "2018-01-07 09:00:00", 5),
            # late by 2 days, answered before delivery arrives
            ("o2", 2, True, "2018-01-10 10:00:00", "2018-01-08", "2018-01-09 09:00:00", 1),
            # late by 2 days, answered after delivery
            ("o3", 2, True, "2018-01-10 10:00:00", "2018-01-11", "2018-01-12 09:00:00", 2),
        ],
    )
    con.execute("create table survey_rule (order_id varchar, days_late integer, "
                "rule_date date, sent_date date, diff_days integer)")
    con.executemany(
        "insert into survey_rule values (?, ?, ?, ?, ?)",
        [("o1", 0, "2018-01-06", "2018-01-06", 0),
         ("o2", 2, "2018-01-10", "2018-01-08", -2),
         ("o3", 2, "2018-01-10", "2018-01-11", 1)],
    )
    con.execute("create table review_timing (order_id varchar, days_late integer, "
                "is_late boolean, answered_before_arrival boolean)")
    con.executemany(
        "insert into review_timing values (?, ?, ?, ?)",
        [("o1", 0, False, False),
         ("o2", 2, True, True),
         ("o3", 2, True, False)],
    )
    return con


def test_build_shape_and_values(tmp_path, monkeypatch, synthetic_con):
    monkeypatch.setattr(timing.paths, "RESULTS", tmp_path)
    result = timing.build(con=synthetic_con)

    assert result["survey_rule"]["n"] == 3
    assert result["survey_rule"]["exact_share"] == pytest.approx(1 / 3)
    assert result["survey_rule"]["within1_share"] == pytest.approx(2 / 3)

    assert result["review_timing"]["late_before_arrival_share"] == pytest.approx(0.5)
    assert result["review_timing"]["ontime_before_arrival_share"] == pytest.approx(0.0)

    by_d = {row["days_late"]: row for row in result["by_days_late"]}
    assert by_d[0]["n"] == 1
    assert by_d[0]["mean_score"] == pytest.approx(5.0)
    assert by_d[0]["sent_before_delivery_share"] == pytest.approx(0.0)
    assert by_d[0]["answered_before_arrival_share"] == pytest.approx(0.0)
    assert by_d[2]["n"] == 2
    assert by_d[2]["mean_score"] == pytest.approx(1.5)
    assert by_d[2]["one_star_share"] == pytest.approx(0.5)
    assert by_d[2]["sent_before_delivery_share"] == pytest.approx(0.5)
    assert by_d[2]["answered_before_arrival_share"] == pytest.approx(0.5)

    written = json.loads((tmp_path / "timing.json").read_text(encoding="utf-8"))
    assert written == result
