"""Unit test for olist/headline.py build(): the table reads every number from the results files
and from its own SQL, and names the source of each one.

Synthetic data only (a tiny analysis_orders in an in-memory DuckDB, plus hand-written results
JSONs in tmp_path).
"""
from __future__ import annotations

import json

import duckdb
import pytest

from olist import headline

CARRIER_DEFAULT = 0.7230407523510972
MEAN_CARRIER, MEAN_SELLER = 2.2716236722306524, 2.2659875495189588
CROSS_40, BELOW_40 = 48, 121
ONE_STAR_D3 = 0.4254032258064516
BEFORE_ARRIVAL_LATE = 0.7009873060648801
PROMISED_JUMP_LO, PROMISED_JUMP_HI = 0.623696238161455, 2.6517089882280542
SP_PROMISED, SP_ACTUAL = 19.8, 8.69      # ratio 2.2785
LATE_SLOPE = -0.32                        # fitted exactly by the synthetic days 1..7


def _ci(est, lo, hi, se=0.05):
    return {"est": est, "se": se, "bias": 0.1, "lo": lo, "hi": hi, "n": 100}


def _write_results(d, **overrides):
    """The six results files g1() reads, with only the keys it reads."""
    files = {
        "timing.json": {
            "survey_rule": {"n": 10, "exact_share": 0.926, "within1_share": 0.9746},
            "review_timing": {"late_before_arrival_share": BEFORE_ARRIVAL_LATE,
                              "ontime_before_arrival_share": 0.002},
            "by_days_late": [
                {"days_late": 0, "n": 10, "mean_score": 4.034, "one_star_share": 0.085},
                {"days_late": 1, "n": 10, "mean_score": 3.732, "one_star_share": 0.130},
                {"days_late": 2, "n": 10, "mean_score": 3.179, "one_star_share": 0.274},
                {"days_late": 3, "n": 10, "mean_score": 2.683, "one_star_share": ONE_STAR_D3},
                {"days_late": 5, "n": 10, "mean_score": 2.189, "one_star_share": 0.553},
            ],
        },
        "fault.json": {
            "carrier_share": {"strict": 0.6185, "default": CARRIER_DEFAULT, "lenient": 0.7989},
            "mean_score_by_fault": {"default": {"carrier": {"n": 1, "mean_score": MEAN_CARRIER},
                                                "seller": {"n": 1, "mean_score": MEAN_SELLER}}},
            "crossings": {"below_40": BELOW_40, "below_38": 51,
                          "strict": {"cross_40": 44, "cross_38": 13},
                          "default": {"cross_40": CROSS_40, "cross_38": 15},
                          "lenient": {"cross_40": 53, "cross_38": 16}},
            "one_star_share_carrier_late": {"strict": {"share": 0.242},
                                            "default": {"share": 0.277},
                                            "lenient": {"share": 0.305}},
            "adj_minus_raw": {"default": {"median": 0.078, "p90": 0.207}},
        },
        "kink.json": {
            "M_rot": {"M": 0.04830501060489034},
            "grid": [{"h": h, "donut": donut, "M_multiplier": mult, "M": 0.048,
                      "kink": _ci(-0.4, -0.7, -0.1) if not donut else _ci(-0.36, -0.79, 0.07),
                      "jump": _ci(-0.15, -0.49, 0.18)}
                     for h in (3, 5, 7) for donut in (False, True) for mult in (0.5, 1.0, 2.0)],
            "jump": _ci(-0.1515, -0.4866, 0.1836),
            "placebo": {"rows": [{"fake_cutoff": c, "kink": _ci(-0.03, -0.22, 0.14)}
                                 for c in (-7, -5, -3)]},
            "headline": {"donut_includes_zero_at_rot_M": True,
                         "no_donut_excludes_zero_at_rot_M": True,
                         "donut_bias_h5": 0.3587376469567561},
        },
        "padding.json": {
            "overall": [{"k": k, "mean_pred_score": 4.1559 + 0.019 * k,
                         "mean_pred_score_cap7": 4.1621 + 0.018 * k,
                         "exp_days_late": 0.70 - 0.06 * k, "late_share": 0.066 - 0.008 * k}
                        for k in range(8)],
            "breakeven": {"k_from": 0, "k_to": 1, "rows": [
                {"customer_state": "AL", "high_late_month": False,
                 "stars_saved_per_order_cap7": 0.0369,
                 "by_assumption": [{"c": 0.005, "breakeven_pct_of_sales": 13.5},
                                   {"c": 0.01, "breakeven_pct_of_sales": 27.1}]},
                {"customer_state": "ES", "high_late_month": True,
                 "stars_saved_per_order_cap7": 0.049,
                 "by_assumption": [{"c": 0.005, "breakeven_pct_of_sales": 10.2},
                                   {"c": 0.01, "breakeven_pct_of_sales": 20.4}]},
                {"customer_state": "AC", "high_late_month": False, "n": 70,
                 "note": "too few orders"},
            ]},
        },
        "baselines.json": {
            "naive": {"on_time": {"mean_score": 4.2904}, "late": {"mean_score": 2.2705},
                      "gap": 2.0199},
            "ols_fe": {"late_days": {"coef": {"late_days": -0.0728},
                                     "se_hc1": {"late_days": 0.0044}}},
            "balance": {"covariates": {"promised_days": {
                "kink": _ci(-0.6849, -1.4956, 0.1257),
                "jump": _ci(1.6377, PROMISED_JUMP_LO, PROMISED_JUMP_HI)}}},
            "density": {"ratio_day1_over_day0": 0.641, "ratio_day0_over_day_minus1": 0.883},
            "piecewise": {"days_1_3": {"slope": -0.5262}, "days_4_6": {"slope": -0.3430},
                          "days_7_14": {"slope": -0.0316},
                          "days_neg10_0": {"slope": -0.0253}},
        },
        "hetero.json": {
            "sample": {"min_late_n": 200},
            "by_state": [{"group_value": "SP", "kink_h5": _ci(-0.4, -0.6, -0.2)},
                         {"group_value": "RJ", "kink_h5": _ci(-0.3, -0.6, 0.05)},
                         {"group_value": "AC", "n": 80, "n_late": 3,
                          "note": "too few late orders"}],
            "by_category": [{"group_value": "toys", "kink_h5": _ci(-0.2, -0.5, 0.1)}],
            "by_distance_band": [{"group_value": "0-250km", "kink_h5": _ci(-0.4, -0.7, -0.1)}],
        },
    }
    files.update(overrides)
    for name, payload in files.items():
        (d / name).write_text(json.dumps(payload), encoding="utf-8")
    return files


@pytest.fixture
def synthetic_con():
    """days 1..7 sit exactly on a line of slope -0.32; every state the report names exists."""
    con = duckdb.connect()
    con.execute("create table analysis_orders (days_late integer, review_score double, "
                "customer_state varchar, promised_days double, actual_days double)")
    rows = [(d, 4.0 + LATE_SLOPE * d, "XX", 10.0, 10.0 + d) for d in range(1, 8)]
    rows += [(d, 4.1, "XX", 10.0, 10.0 + d) for d in range(-10, 1)]
    # Outside both slope windows (days 1..7 and -10..0) so they cannot move either fitted slope.
    rows += [(12, 1.7, "SP", SP_PROMISED, SP_ACTUAL), (12, 1.7, "SP", SP_PROMISED, SP_ACTUAL)]
    rows += [(11, 1.9, st, 25.0, 20.0) for st in ("RJ", "AL", "MA", "SE", "CE")]
    con.executemany("insert into analysis_orders values (?, ?, ?, ?, ?)", rows)
    return con


def test_build_writes_both_files_and_sources_every_number(tmp_path, monkeypatch, synthetic_con):
    results = tmp_path / "results"
    results.mkdir()
    _write_results(results)
    monkeypatch.setattr(headline.paths, "RESULTS", results)
    monkeypatch.setattr(headline, "OUT_MD", results / "headline.md")
    monkeypatch.setattr(headline, "OUT_JSON", results / "headline.json")
    res = headline.build(con=synthetic_con)

    assert json.loads((results / "headline.json").read_text(encoding="utf-8")) == res
    md = (results / "headline.md").read_text(encoding="utf-8")
    assert md.startswith("# Headline numbers")

    for row in res["numbers"]:
        assert row["value"] and row["source"]
        assert row["value"] != "n/a"
    assert len(res["numbers"]) >= 25

    # The SQL half of the table: the slope over days +1..+7 and SP's promise vs actual.
    slope_row = next(r for r in res["numbers"] if "days +1..+7" in r["number"])
    assert "-0.3200" in slope_row["value"]
    sp_row = next(r for r in res["numbers"] if r["number"].endswith("SP"))
    assert "19.8 d vs actual 8.69 d (2.28x)" in sp_row["value"]
    assert "north-east" in " ".join(r["number"] for r in res["numbers"])

    # The padding sample choice is explained next to the number (contract D9).
    pad_row = next(r for r in res["numbers"] if "mean predicted score" in r["number"])
    assert "D9" in pad_row["note"]

    # The best break-even row is the smallest at c = 1 % (ES, high-lateness months).
    be_row = next(r for r in res["numbers"] if "break-even" in r["number"])
    assert be_row["value"].startswith("20.4 % of sales per star (ES, high-lateness")

    assert [q["id"] for q in res["outside_checks"]] == ["dictionary", "prior_work", "precedent"]
    assert "## 2. Outside checks" in md
