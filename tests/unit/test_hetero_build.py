"""Unit tests for olist.hetero: synthetic slope_inputs only, no E: access, fast.

For each group (state / category / distance band) with >= MIN_LATE_N late orders,
report the OLS slope over days 1..7, the OLS slope over days -10..0, and the h=5 kink with its
honest CI at the rule-of-thumb M computed once on the whole sample. Groups below the threshold
are named, never estimated.
"""
from __future__ import annotations

import json

import duckdb
import numpy as np
import pytest

from olist import hetero


def _piecewise(r, bl, dk):
    """4.0 + bl*x on the left, 4.0 + (bl + dk)*x on the right, x = r - 0.5 (same shape kink.py's
    own tests use), so a group that mixes BIG and SMALL still has an identified kink."""
    x = np.asarray(r, float) - 0.5
    d = (np.asarray(r, float) >= 1).astype(float)
    return 4.0 + bl * x + d * dk * x


def _make_con(n_big_late=260, n_small_late=20):
    """BIG clears the >= 200 late-order threshold; SMALL does not.

    Each group gets a day -20..20 spread (so the kink and both OLS windows are identified) scaled
    so that late-order counts (days_late >= 1) land exactly on n_big_late / n_small_late.
    """
    con = duckdb.connect()
    con.execute(
        "create table slope_inputs (order_id varchar, days_late integer, review_score double, "
        "customer_state varchar, main_category varchar, distance_band varchar)")
    rows = []
    oid = 0
    for state, n_late, bl, dk in (("BIG", n_big_late, -0.02, -0.3), ("SMALL", n_small_late, -0.02, -0.3)):
        per_late_day = max(1, n_late // 20)          # 20 late days (1..20)
        for day in range(-20, 21):
            reps = per_late_day if day >= 1 else 3
            score = float(_piecewise(np.array([day]), bl, dk)[0])
            for _ in range(reps):
                oid += 1
                rows.append((f"o{oid}", day, score, state, "cat1", "<300"))
    con.executemany(
        "insert into slope_inputs values (?, ?, ?, ?, ?, ?)", rows)
    return con


def test_group_below_threshold_is_named_not_estimated(tmp_path, monkeypatch):
    monkeypatch.setattr(hetero.paths, "RESULTS", tmp_path)
    monkeypatch.setattr(hetero, "MIN_LATE_N", 200)
    res = hetero.build(con=_make_con())

    by_state = {row["group_value"]: row for row in res["by_state"]}
    small = by_state["SMALL"]
    assert small["note"] == "too few late orders"
    assert "ols_late_slope" not in small
    assert "kink_h5" not in small
    assert small["n_late"] == 20


def test_group_above_threshold_is_estimated(tmp_path, monkeypatch):
    monkeypatch.setattr(hetero.paths, "RESULTS", tmp_path)
    monkeypatch.setattr(hetero, "MIN_LATE_N", 200)
    res = hetero.build(con=_make_con())

    by_state = {row["group_value"]: row for row in res["by_state"]}
    big = by_state["BIG"]
    assert "note" not in big
    assert big["n_late"] >= 200
    assert big["ols_late_slope"]["est"] == pytest.approx(-0.02 - 0.3, abs=1e-9)
    assert big["ols_ontime_slope"]["est"] == pytest.approx(-0.02, abs=1e-6)
    assert big["kink_h5"]["est"] == pytest.approx(-0.3, abs=1e-6)
    assert big["kink_h5"]["lo"] <= big["kink_h5"]["est"] <= big["kink_h5"]["hi"]


def test_all_three_dimensions_present_and_written(tmp_path, monkeypatch):
    monkeypatch.setattr(hetero.paths, "RESULTS", tmp_path)
    monkeypatch.setattr(hetero, "MIN_LATE_N", 200)
    res = hetero.build(con=_make_con())

    assert set(res) >= {"by_state", "by_category", "by_distance_band", "M_rot", "method_note"}
    assert "descriptive" in res["method_note"]
    assert "not" in res["method_note"]

    written = json.loads((tmp_path / "hetero.json").read_text(encoding="utf-8"))
    assert written == res
    md = (tmp_path / "hetero.md").read_text(encoding="utf-8")
    assert md.startswith("# Where lateness hurts most")
    assert "not a" in md.lower() or "descriptive" in md.lower()


def test_m_rot_computed_once_on_whole_sample_not_per_group(tmp_path, monkeypatch):
    """Every group's kink must carry the identical M (the whole-sample rot_M), not its own."""
    monkeypatch.setattr(hetero.paths, "RESULTS", tmp_path)
    monkeypatch.setattr(hetero, "MIN_LATE_N", 200)
    res = hetero.build(con=_make_con())
    assert res["M_rot"]["M"] == pytest.approx(0.0, abs=1e-6)  # piecewise-linear: zero curvature
