"""Unit test for olist/abplan.py build(): the eligible-population SQL and the sizing arithmetic,
over a tiny synthetic analysis_orders (not real data).

The synthetic table is built so every number in ab_sizing.json can be checked by hand:
  * 2017 has 24 eligible orders (days_late >= 3), 12 of them 1-star, 12 answered before arrival;
  * 2017 also has non-eligible orders (days_late 0 and 2) that must not be counted;
  * 2016 and 2018 are partial years that must not drive the sizing.
"""
from __future__ import annotations

import json
import math

import duckdb
import pytest

from olist import abplan, power

N_ELIGIBLE_2017 = 24


@pytest.fixture
def synthetic_con():
    con = duckdb.connect()
    con.execute("create table analysis_orders (order_id varchar, purchase_month varchar, "
                "days_late integer, review_score integer, answer_ts timestamp, "
                "delivered_ts timestamp)")
    rows = []
    early = "2020-01-01 00:00:00"   # answered before arrival
    late = "2020-01-09 00:00:00"    # answered after arrival
    arrival = "2020-01-05 00:00:00"
    for i in range(N_ELIGIBLE_2017):
        # Half 1-star, half 5-star -> mean 3.0; half answered before arrival.
        rows.append((f"e{i}", f"2017-{i % 12 + 1:02d}", 3 + i, 1 if i % 2 == 0 else 5,
                     early if i % 2 == 0 else late, arrival))
    # Not eligible: delivered on the promised day and two days late.
    rows.append(("n1", "2017-01", 0, 5, late, arrival))
    rows.append(("n2", "2017-06", 2, 4, late, arrival))
    # Partial years.
    rows.append(("y16", "2016-10", 7, 1, early, arrival))
    rows.append(("y18", "2018-03", 9, 1, early, arrival))
    con.executemany("insert into analysis_orders values (?, ?, ?, ?, ?, ?)", rows)
    return con


def test_build_counts_only_eligible_orders_and_sizes_on_the_full_year(tmp_path, monkeypatch,
                                                                      synthetic_con):
    monkeypatch.setattr(abplan.paths, "RESULTS", tmp_path)
    r = abplan.build(con=synthetic_con)

    by_year = {row["purchase_year"]: row for row in r["by_year"]}
    assert by_year["2017"]["n_eligible"] == N_ELIGIBLE_2017
    assert by_year["2017"]["n_orders"] == N_ELIGIBLE_2017 + 2   # the two non-eligible rows
    assert by_year["2017"]["full_year"] is True
    assert by_year["2016"]["full_year"] is False and by_year["2018"]["full_year"] is False

    sz = r["sizing_year"]
    assert sz["year"] == "2017"
    assert sz["eligible_orders"] == N_ELIGIBLE_2017
    assert sz["eligible_orders_per_month"] == pytest.approx(2.0)
    assert sz["mean_score"] == pytest.approx(3.0)
    assert sz["one_star_share"] == pytest.approx(0.5)
    assert sz["answered_before_arrival_share"] == pytest.approx(0.5)
    # Scores are 12 ones and 12 fives: sample SD = 2 * sqrt(24 / 23).
    sd = sz["sd_score"]
    assert sd == pytest.approx(2 * math.sqrt(N_ELIGIBLE_2017 / (N_ELIGIBLE_2017 - 1)))

    # All months: the 2016 and 2018 rows are 1-star, so the pooled mean falls below 3.0.
    assert r["all_months"]["eligible_orders"] == N_ELIGIBLE_2017 + 2
    assert r["all_months"]["mean_score"] < 3.0

    mde = {row["months"]: row for row in r["mde_by_duration"]}
    assert mde[12]["eligible_orders"] == pytest.approx(N_ELIGIBLE_2017)
    assert mde[12]["n_per_arm"] == N_ELIGIBLE_2017 // 2
    assert mde[6]["n_per_arm"] == N_ELIGIBLE_2017 // 4
    assert mde[12]["mde_stars"] == pytest.approx(power.mde(N_ELIGIBLE_2017 // 2, sd))
    # A twelve-month run has twice the orders of a six-month run, so a smaller MDE.
    assert mde[12]["mde_stars"] < mde[6]["mde_stars"]

    eff = {row["effect_stars"]: row for row in r["n_per_arm_by_effect"]}
    assert set(eff) == set(abplan.EFFECT_SIZES_STARS)
    assert eff[0.2]["n_per_arm"] == power.n_per_arm(0.2, sd)
    assert eff[0.2]["n_total"] == 2 * eff[0.2]["n_per_arm"]
    # Duration = total orders needed / eligible orders per month.
    assert eff[0.2]["months_of_eligible_orders"] == pytest.approx(eff[0.2]["n_total"] / 2.0)
    assert eff[0.3]["n_per_arm"] < eff[0.2]["n_per_arm"]

    one_star = r["one_star_share_sizing"]
    assert one_star["p0"] == pytest.approx(0.5)
    rows = {row["effect"]: row for row in one_star["rows"]}
    assert len(rows) == len(abplan.ONE_STAR_ABS_DROPS) + len(abplan.ONE_STAR_REL_DROPS)
    abs3 = rows["-3 pp (absolute)"]
    assert abs3["p1"] == pytest.approx(0.47)
    assert abs3["n_per_arm"] == power.n_per_arm_prop(0.5, 0.47)
    rel10 = rows["-10 % (relative)"]
    assert rel10["p1"] == pytest.approx(0.45)
    assert rel10["n_per_arm"] == power.n_per_arm_prop(0.5, 0.45)
    # A bigger fall in the 1-star share needs fewer orders.
    assert rows["-5 pp (absolute)"]["n_per_arm"] < abs3["n_per_arm"]

    # The before-arrival contrast the hypothesis rests on. context is over every month, so the
    # two partial-year eligible rows (both answered early) count: 14 of 26.
    assert r["context"]["n_eligible"] == N_ELIGIBLE_2017 + 2
    assert r["context"]["before_arrival_eligible"] == pytest.approx(14 / 26)
    assert r["context"]["before_arrival_on_time"] == pytest.approx(0.0)

    assert "cannot be estimated" in r["guardrails"]["response_rate"].lower()
    assert any("Not run" in limit for limit in r["limits"])

    written = json.loads((tmp_path / "ab_sizing.json").read_text(encoding="utf-8"))
    assert written == r


def test_unreachable_one_star_target_is_flagged_not_computed(tmp_path, monkeypatch,
                                                             synthetic_con):
    """A baseline below the absolute drop would put p1 under zero: report it, do not size it."""
    monkeypatch.setattr(abplan.paths, "RESULTS", tmp_path)
    monkeypatch.setattr(abplan, "ONE_STAR_ABS_DROPS", (0.6,))
    monkeypatch.setattr(abplan, "ONE_STAR_REL_DROPS", ())
    r = abplan.build(con=synthetic_con)

    row = r["one_star_share_sizing"]["rows"][0]
    assert row["note"] == "not a reachable proportion"
    assert "n_per_arm" not in row
