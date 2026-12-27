"""Unit test for sql/50_slope_inputs.sql's distance_band bucketing and column passthrough, run
through the actual SQL text (not a reimplementation) on a tiny synthetic analysis_orders table.
"""
from __future__ import annotations

import duckdb
import pytest

from olist import paths


def _con():
    con = duckdb.connect()
    con.execute(
        "create table analysis_orders (order_id varchar, days_late integer, review_score integer, "
        "customer_state varchar, main_category varchar, distance_km double)")
    con.execute((paths.SQL / "50_slope_inputs.sql").read_text(encoding="utf-8"))
    return con


@pytest.mark.parametrize("distance_km, band", [
    (None, None),
    (0.0, "<300"),
    (299.999, "<300"),
    (300.0, "300-800"),
    (799.999, "300-800"),
    (800.0, "800-1500"),
    (1499.999, "800-1500"),
    (1500.0, ">=1500"),
    (5000.0, ">=1500"),
])
def test_distance_band_bucketing(distance_km, band):
    con = _con()
    con.execute(
        "insert into analysis_orders values ('o1', 2, 3, 'SP', 'cat1', ?)", [distance_km])
    got = con.execute("select distance_band from slope_inputs where order_id = 'o1'").fetchone()[0]
    assert got == band


def test_columns_pass_through_unchanged():
    con = _con()
    con.execute(
        "insert into analysis_orders values ('o1', 4, 2, 'RJ', 'cat2', 123.0)")
    row = con.execute(
        "select order_id, days_late, review_score, customer_state, main_category, distance_band "
        "from slope_inputs where order_id = 'o1'").fetchone()
    assert row == ('o1', 4, 2, 'RJ', 'cat2', '<300')
