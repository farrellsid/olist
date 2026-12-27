"""Unit tests for olist.baselines: synthetic analysis_orders only, no E: access, fast.

Naive gap, OLS with distance/state/category FE (is_late vs the late_days dose), the
kink estimator applied to covariates as a balance check, the density break and piecewise slopes.
"""
from __future__ import annotations

import json

import duckdb
import pytest

from olist import baselines

SCHEMA = """
    create table analysis_orders (
        order_id varchar, days_late integer, review_score double, is_late boolean,
        distance_km double, freight_total double, price_total double, promised_days double,
        customer_state varchar, main_category varchar
    )
"""


def _con():
    con = duckdb.connect()
    con.execute(SCHEMA)
    return con


def _insert(con, rows):
    con.executemany(
        "insert into analysis_orders values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)


def test_naive_gap():
    con = _con()
    rows = (
        [(f"ot{i}", 0, 4.0, False, 100.0, 10.0, 50.0, 20.0, "SP", "cat1") for i in range(3)]
        + [("ot3", -1, 5.0, False, 100.0, 10.0, 50.0, 20.0, "SP", "cat1")]
        + [(f"la{i}", 2, 2.0, True, 100.0, 10.0, 50.0, 20.0, "SP", "cat1") for i in range(2)]
    )
    _insert(con, rows)
    res = baselines._naive(con)
    assert res["on_time"]["mean_score"] == pytest.approx(4.25)
    assert res["on_time"]["n"] == 4
    assert res["late"]["mean_score"] == pytest.approx(2.0)
    assert res["late"]["n"] == 2
    assert res["gap"] == pytest.approx(2.25)


def test_piecewise_slopes():
    con = _con()

    def score(day):
        if -10 <= day <= 0:
            return 10.0 - 0.07 * day
        if 1 <= day <= 3:
            return 5.0 - 0.4 * day
        if 4 <= day <= 6:
            return 3.0 - 0.1 * day
        if 7 <= day <= 14:
            return 2.0 - 0.02 * day
        raise AssertionError(f"day {day} outside test ranges")

    rows = []
    for day in list(range(-10, 1)) + list(range(1, 15)):
        rows.append((f"d{day}", day, score(day), day >= 1, 100.0, 10.0, 50.0, 20.0, "SP", "cat1"))
    _insert(con, rows)

    res = baselines._piecewise(con)
    assert res["days_1_3"]["slope"] == pytest.approx(-0.4, abs=1e-9)
    assert res["days_1_3"]["n"] == 3
    assert res["days_4_6"]["slope"] == pytest.approx(-0.1, abs=1e-9)
    assert res["days_4_6"]["n"] == 3
    assert res["days_7_14"]["slope"] == pytest.approx(-0.02, abs=1e-9)
    assert res["days_7_14"]["n"] == 8
    assert res["days_neg10_0"]["slope"] == pytest.approx(-0.07, abs=1e-9)
    assert res["days_neg10_0"]["n"] == 11


def test_density_counts_and_ratios():
    con = _con()
    counts = {-7: 5, -6: 5, -5: 5, -4: 5, -3: 5, -2: 5, -1: 20, 0: 40, 1: 8, 2: 5, 3: 5, 4: 5,
              5: 5, 6: 5, 7: 5}
    rows = []
    for day, n in counts.items():
        for i in range(n):
            rows.append((f"d{day}_{i}", day, 4.0, day >= 1, 100.0, 10.0, 50.0, 20.0, "SP", "cat1"))
    _insert(con, rows)

    res = baselines._density(con)
    counts_map = {row["days_late"]: row["n"] for row in res["counts"]}
    assert counts_map == counts
    assert res["ratio_day1_over_day0"] == pytest.approx(8 / 40)
    assert res["ratio_day0_over_day_minus1"] == pytest.approx(40 / 20)
    assert "hypothes" in res["note"].lower()


def test_ols_fe_recovers_known_coefficients_and_drops_nulls():
    con = _con()
    rows = []
    distances = [50.0, 200.0, 500.0]
    days = [-2, 0, 1, 3]
    for state in ("RJ", "SP"):
        for cat in ("cat1", "cat2"):
            for dist in distances:
                for day in days:
                    late_days = max(day, 0.0)
                    score = (5.0 - 0.3 * late_days - 0.002 * dist
                             + (0.0 if state == "SP" else 0.25)
                             + (0.0 if cat == "cat1" else -0.15))
                    oid = f"o{state}{cat}{dist}{day}"
                    rows.append((oid, day, score, day >= 1, dist, 10.0, 50.0, 20.0, state, cat))
    # two rows a NULL regressor must drop
    rows.append(("bad_dist", 0, 4.0, False, None, 10.0, 50.0, 20.0, "SP", "cat1"))
    rows.append(("bad_cat", 0, 4.0, False, 50.0, 10.0, 50.0, 20.0, "SP", None))
    _insert(con, rows)

    res = baselines._ols_fe(con)
    late = res["late_days"]
    assert late["n"] == 48
    assert late["n_dropped"] == 2
    assert late["n_state_fe"] == 2
    assert late["n_category_fe"] == 2
    assert late["coef"]["intercept"] == pytest.approx(5.25, abs=1e-6)
    assert late["coef"]["late_days"] == pytest.approx(-0.3, abs=1e-6)
    assert late["coef"]["distance_km"] == pytest.approx(-0.002, abs=1e-6)
    assert late["coef"]["distance_km_sq"] == pytest.approx(0.0, abs=1e-6)
    assert late["r2"] > 0.999

    is_late = res["is_late"]
    assert is_late["n"] == 48
    # the generative model is a continuous dose, not a step: the binary regressor fits worse.
    assert is_late["r2"] < late["r2"]


def test_balance_reports_every_covariate_and_detects_a_real_break():
    con = _con()
    cats = ["cat1", "cat2", "cat3", "cat4", "cat5", "cat6"]
    rows = []
    for i, day in enumerate(range(-14, 15)):
        state = "SP" if day <= 0 else "RJ"
        cat = cats[i % 6]
        rows.append((f"d{day}", day, 4.0, day >= 1, 300.0, 20.0, 100.0, 15.0, state, cat))
    _insert(con, rows)

    res = baselines._balance(con)
    assert res["window"]
    assert len(res["top5_categories"]) == 5
    assert "cat6" not in res["top5_categories"]

    cov = res["covariates"]
    for name in ("distance_km", "freight_total", "price_total", "promised_days", "sp_share"):
        assert name in cov
        assert "kink" in cov[name] and "jump" in cov[name]
    for cat in res["top5_categories"]:
        assert f"category_share_{cat}" in cov

    # distance_km is constant: no break.
    assert cov["distance_km"]["jump"]["est"] == pytest.approx(0.0, abs=1e-9)
    # customer_state flips cleanly at the cutoff: a real composition break in sp_share.
    assert cov["sp_share"]["jump"]["est"] == pytest.approx(-1.0, abs=1e-6)


def test_build_writes_json_and_md_with_required_keys(tmp_path, monkeypatch):
    con = _con()
    cats = ["cat1", "cat2", "cat3", "cat4", "cat5", "cat6"]
    rows = []
    for i, day in enumerate(range(-14, 15)):
        state = "SP" if day % 2 == 0 else "RJ"
        cat = cats[i % 6]
        dist = 100.0 + 10.0 * (i % 3)
        score = 4.0 - 0.1 * max(day, 0)
        rows.append((f"d{day}", day, score, day >= 1, dist, 20.0, 100.0, 15.0, state, cat))
    _insert(con, rows)

    monkeypatch.setattr(baselines.paths, "RESULTS", tmp_path)
    res = baselines.build(con=con)

    assert set(res) >= {"naive", "ols_fe", "balance", "density", "piecewise"}
    assert set(res["ols_fe"]) >= {"is_late", "late_days"}

    written = json.loads((tmp_path / "baselines.json").read_text(encoding="utf-8"))
    assert written == res
    md = (tmp_path / "baselines.md").read_text(encoding="utf-8")
    assert md.startswith("# Baselines")
