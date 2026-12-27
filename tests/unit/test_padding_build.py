"""Unit test for olist/padding.py build(): results/padding.json gets the right shape and
numbers, computed by SQL over a tiny synthetic padding_whatif + analysis_orders (not real data).
"""
from __future__ import annotations

import json

import duckdb
import pytest

from olist import padding

BIG, SMALL = "BIG", "SM"


@pytest.fixture
def synthetic_con():
    con = duckdb.connect()
    con.execute("create table padding_whatif (k integer, customer_state varchar, "
                "high_late_month boolean, n integer, mean_pred_score double, "
                "mean_pred_score_cap7 double, exp_days_late double, late_share double)")
    rows = []
    # BIG has >= MIN_STATE_N orders at k = 0; scores rise by a fixed amount each extra day.
    for k in range(8):
        rows.append((k, BIG, False, 1000, 3.0 + 0.1 * k, 3.0 + 0.1 * k, 1.0 - 0.1 * k,
                     0.5 - 0.05 * k))
    # SMALL has too few orders at k = 0.
    for k in range(8):
        rows.append((k, SMALL, False, 10, 3.5 + 0.2 * k, 3.5 + 0.2 * k, 0.4 - 0.05 * k,
                      0.3 - 0.03 * k))
    con.executemany(
        "insert into padding_whatif values (?, ?, ?, ?, ?, ?, ?, ?)", rows)

    con.execute("create table analysis_orders (order_id varchar, days_late integer, "
                "review_score integer)")
    con.executemany(
        "insert into analysis_orders values (?, ?, ?)",
        [("o1", -5, 4), ("o2", -2, 5), ("o3", 0, 3), ("o4", 20, 1)],  # last one outside the window
    )
    return con


def test_build_shape_and_values(tmp_path, monkeypatch, synthetic_con):
    monkeypatch.setattr(padding.paths, "RESULTS", tmp_path)
    monkeypatch.setattr(padding, "MIN_STATE_N", 300)
    r = padding.build(con=synthetic_con)

    overall = {row["k"]: row for row in r["overall"]}
    assert overall[0]["mean_pred_score"] == pytest.approx((1000 * 3.0 + 10 * 3.5) / 1010)
    assert overall[0]["late_share"] == pytest.approx((1000 * 0.5 + 10 * 0.3) / 1010)
    assert overall[3]["mean_pred_score"] == pytest.approx((1000 * 3.3 + 10 * 4.1) / 1010)

    by_state = {(row["customer_state"], row["high_late_month"]): row for row in r["by_state"]}
    big = by_state[(BIG, False)]
    assert big["n"] == 1000
    assert big["late_share_k0"] == pytest.approx(0.5)
    assert "note" not in big
    assert len(big["stars_saved_per_1000"]) == 4
    assert big["stars_saved_per_1000"][0] == {"k": 0, "to_k": 1, "cap7": pytest.approx(100.0),
                                               "uncapped": pytest.approx(100.0)}

    small = by_state[(SMALL, False)]
    assert small == {"customer_state": SMALL, "high_late_month": False, "n": 10,
                      "note": "too few orders"}

    be_rows = {(row["customer_state"], row["high_late_month"]): row for row in r["breakeven"]["rows"]}
    be_big = be_rows[(BIG, False)]
    assert be_big["stars_saved_per_order_cap7"] == pytest.approx(0.1)
    by_c = {row["c"]: row["breakeven_pct_of_sales"] for row in be_big["by_assumption"]}
    assert by_c[0.01] == pytest.approx(10.0)
    assert "worth more than 10.00 % of sales" in \
        [row["sentence"] for row in be_big["by_assumption"] if row["c"] == 0.01][0]
    assert be_rows[(SMALL, False)] == {"customer_state": SMALL, "high_late_month": False,
                                        "n": 10, "note": "too few orders"}

    assert r["assumption_band"]["values"] == [0.005, 0.01, 0.0145, 0.02]
    assert "illustrative" in r["assumption_band"]["label"]

    # slope over days_late in [-10, 0]: o1, o2, o3 only (o4's days_late = 20 is outside the window)
    assert r["left_side"]["slope_stars_per_day"] == pytest.approx(-3 / 19)

    written = json.loads((tmp_path / "padding.json").read_text(encoding="utf-8"))
    assert written == r


def test_zero_stars_saved_has_no_breakeven(tmp_path, monkeypatch):
    con = duckdb.connect()
    con.execute("create table padding_whatif (k integer, customer_state varchar, "
                "high_late_month boolean, n integer, mean_pred_score double, "
                "mean_pred_score_cap7 double, exp_days_late double, late_share double)")
    con.executemany(
        "insert into padding_whatif values (?, ?, ?, ?, ?, ?, ?, ?)",
        [(k, "FLAT", False, 500, 3.0, 3.0, 1.0, 0.5) for k in range(8)],
    )
    con.execute("create table analysis_orders (order_id varchar, days_late integer, "
                "review_score integer)")
    con.execute("insert into analysis_orders values ('o1', 0, 4)")

    monkeypatch.setattr(padding.paths, "RESULTS", tmp_path)
    monkeypatch.setattr(padding, "MIN_STATE_N", 300)
    r = padding.build(con=con)

    row = r["breakeven"]["rows"][0]
    assert row["stars_saved_per_order_cap7"] == pytest.approx(0.0)
    for a in row["by_assumption"]:
        assert a["breakeven_pct_of_sales"] is None
        assert "no star value makes an extra day pay" in a["sentence"]
