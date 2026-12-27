"""Unit tests for olist.kink: synthetic data only, no E: access, fast.

The acceptance file (tests/acceptance/test_kink.py) pins the toy and real-data numbers.
These cover the edges it does not: empty or degenerate sides, exact recovery of an arbitrary
piecewise-linear function by the weighted fit, the rule-of-thumb M on a known quadratic, the
shape of the critical value, and build()'s output shape on a synthetic analysis_orders.
"""
from __future__ import annotations

import json

import numpy as np
import pytest

from olist import kink as K


def _piecewise(r, a, bl, jump, dk):
    """a + bl*x on the left, (a + jump) + (bl + dk)*x on the right, x = r - 0.5."""
    x = np.asarray(r, float) - K.CUTOFF
    d = (np.asarray(r, float) >= 1).astype(float)
    return a + bl * x + d * (jump + dk * x)


# --- edges ------------------------------------------------------------------------------------

def test_no_data_on_the_right_raises_plain_valueerror():
    r = np.array([-3.0, -2.0, -1.0, 0.0])
    with pytest.raises(ValueError) as e:
        K.kink(r, np.zeros(4), 3)
    msg = str(e.value)
    assert "right" in msg and "both sides" in msg
    assert "Traceback" not in msg


def test_no_data_on_the_left_raises_plain_valueerror():
    r = np.array([1.0, 2.0, 3.0, 4.0])
    with pytest.raises(ValueError) as e:
        K.kink(r, np.zeros(4), 3)
    assert "left" in str(e.value) and "both sides" in str(e.value)


def test_donut_can_empty_a_side():
    """h = 1 with the donut leaves nothing at all: the message names the donut window."""
    r = np.repeat([-1.0, 0.0, 1.0, 2.0], 5)
    with pytest.raises(ValueError) as e:
        K.kink(r, np.zeros(r.size), 1, donut=True)
    assert "donut window" in str(e.value)


def test_one_distinct_day_per_side_is_not_identified():
    r = np.repeat([0.0, 1.0], 20)
    with pytest.raises(ValueError) as e:
        K.kink(r, np.linspace(1, 5, 40), 1)
    assert "one distinct day" in str(e.value)


def test_bad_arguments():
    r = np.repeat(np.arange(-4.0, 6.0), 2)
    y = _piecewise(r, 4.0, -0.02, 0.0, -0.3)
    with pytest.raises(ValueError):
        K.kink(r, y, 0)
    with pytest.raises(ValueError):
        K.kink(r, y, 5, M=-1.0)
    with pytest.raises(ValueError):
        K.kink(r[:-1], y, 5)
    with pytest.raises(ValueError):
        K.cv_honest(np.inf)


def test_non_finite_rows_are_dropped_not_propagated():
    r = np.repeat(np.arange(-4.0, 6.0), 3)
    y = _piecewise(r, 4.0, -0.02, 0.0, -0.3)
    r2, y2 = np.append(r, [np.nan, 2.0]), np.append(y, [3.0, np.nan])
    out = K.kink(r2, y2, 5, M=0.1)
    assert out["kink"]["n"] == K.kink(r, y, 5, M=0.1)["kink"]["n"]
    assert out["kink"]["est"] == pytest.approx(-0.3, abs=1e-12)


# --- exactness --------------------------------------------------------------------------------

# h = 2 with the donut would leave one day per side, which is not identified (covered above).
WINDOWS = [(h, donut) for h in (2, 3, 5, 7) for donut in (False, True) if not (donut and h < 3)]


@pytest.mark.parametrize("h, donut", WINDOWS)
@pytest.mark.parametrize("a, bl, jump, dk", [
    (4.0, -0.02, 0.0, -0.3),
    (1.0, 0.0, 0.0, 0.0),
    (3.14, 0.5, -1.25, 2.0),
    (-2.0, -1.0, 0.75, -0.125),
])
def test_weights_reproduce_any_piecewise_linear_function_exactly(h, donut, a, bl, jump, dk):
    """The triangular-weighted fit is exact on its own model, at every h, donut or not."""
    r = np.repeat(np.arange(-10.0, 12.0), 2)
    out = K.kink(r, _piecewise(r, a, bl, jump, dk), h, donut=donut, M=0.1)
    assert out["jump"]["est"] == pytest.approx(jump, abs=1e-9)
    assert out["kink"]["est"] == pytest.approx(dk, abs=1e-9)
    assert out["slope_left"]["est"] == pytest.approx(bl, abs=1e-9)
    assert out["slope_right"]["est"] == pytest.approx(bl + dk, abs=1e-9)
    # No residual: the standard error is zero and the interval is exactly the bias bound.
    for name in ("jump", "kink", "slope_right"):
        q = out[name]
        assert q["se"] == pytest.approx(0.0, abs=1e-12)
        assert q["hi"] - q["est"] == pytest.approx(q["bias"], abs=1e-12)
    assert out["slope_left"]["bias"] == 0.0
    assert out["slope_left"]["lo"] == pytest.approx(bl, abs=1e-9)


def test_support_and_donut_row_counts():
    r = np.repeat(np.arange(-10.0, 12.0), 4)
    y = _piecewise(r, 4.0, -0.02, 0.0, -0.3)
    assert K.kink(r, y, 5, M=0.1)["kink"]["n"] == 10 * 4          # r in -4..5
    assert K.kink(r, y, 5, donut=True, M=0.1)["kink"]["n"] == 8 * 4
    assert K.kink(r, y, 7, M=0.1)["kink"]["n"] == 14 * 4          # r in -6..7


def test_M_only_widens_the_interval_and_never_moves_the_estimate():
    rng = np.random.default_rng(7)
    r = np.repeat(np.arange(-8.0, 10.0), 40)
    y = _piecewise(r, 4.0, -0.02, 0.0, -0.3) + rng.normal(0, 0.5, r.size)
    base = K.kink(r, y, 5, M=0.0)["kink"]
    wide = K.kink(r, y, 5, M=0.2)["kink"]
    assert wide["est"] == pytest.approx(base["est"], abs=1e-12)
    assert wide["se"] == pytest.approx(base["se"], abs=1e-12)
    assert wide["bias"] > base["bias"] == 0.0
    assert wide["hi"] - wide["lo"] > base["hi"] - base["lo"]


# --- cv_honest and rot_M ------------------------------------------------------------------------

def test_cv_honest_is_symmetric_increasing_and_asymptotically_t_plus_z():
    assert K.cv_honest(2.0) == pytest.approx(K.cv_honest(-2.0), abs=1e-12)
    vals = [K.cv_honest(t) for t in (0.0, 0.5, 1.0, 2.0, 5.0, 20.0, 60.0)]
    assert all(b > a for a, b in zip(vals, vals[1:]))
    assert K.cv_honest(0.0, alpha=0.10) < K.cv_honest(0.0, alpha=0.05)
    # Far out the interval is one-sided: cv -> |t| + z(0.95) = |t| + 1.644854, not + 1.96.
    assert K.cv_honest(60.0) == pytest.approx(60.0 + 1.644854, abs=1e-6)
    assert K.cv_honest(1e18) == pytest.approx(1e18 + 1.644854, rel=1e-12)


def test_cv_honest_has_no_seam_at_the_asymptotic_switch():
    """The scipy branch and the closed form must agree where the code swaps between them."""
    below = K.cv_honest(K._CV_ASYMPTOTE_T - 1e-9)
    above = K.cv_honest(K._CV_ASYMPTOTE_T + 1e-9)
    assert below == pytest.approx(above, abs=1e-8)


def test_rot_M_recovers_a_known_quadratic_per_side():
    r = np.repeat(np.arange(-14.0, 15.0), 3)
    x = r - K.CUTOFF
    y = np.where(r >= 1, 1.0 - 0.5 * x + 0.03 * x * x, 4.0 - 0.01 * x + 0.001 * x * x)
    m, sides = K.rot_M(r, y)
    assert sides[0] == pytest.approx(0.002, abs=1e-9)
    assert sides[1] == pytest.approx(0.060, abs=1e-9)
    assert m == pytest.approx(0.060, abs=1e-9)


def test_rot_M_needs_three_distinct_days_a_side():
    r = np.repeat([-1.0, 0.0, 1.0, 2.0, 3.0], 4)
    with pytest.raises(ValueError) as e:
        K.rot_M(r, np.zeros(r.size))
    assert "3 distinct days on the left side" in str(e.value)


# --- build() ------------------------------------------------------------------------------------

def _synthetic_con():
    duckdb = pytest.importorskip("duckdb")
    rng = np.random.default_rng(11)
    r = np.repeat(np.arange(-20.0, 21.0), 60)
    y = np.clip(np.round(_piecewise(r, 4.2, -0.02, 0.0, -0.3) + rng.normal(0, 0.8, r.size)), 1, 5)
    con = duckdb.connect()
    con.execute("create table analysis_orders (days_late bigint, review_score bigint)")
    con.executemany("insert into analysis_orders values (?, ?)",
                    [(int(a), int(b)) for a, b in zip(r, y)])
    return con


def test_build_writes_the_contracted_shape(tmp_path, monkeypatch):
    from olist import paths
    monkeypatch.setattr(paths, "RESULTS", tmp_path)
    res = K.build(con=_synthetic_con())

    written = json.loads((tmp_path / "kink.json").read_text(encoding="utf-8"))
    assert written == json.loads(json.dumps(res))
    assert (tmp_path / "kink.md").read_text(encoding="utf-8").startswith("# The kink at the promise date")

    assert set(res) >= {"M_rot", "grid", "placebo", "jump"}
    assert {"M", "left", "right"} <= set(res["M_rot"])
    assert len(res["grid"]) == len(K.H_GRID) * 2 * len(K.M_MULTIPLIERS)
    for row in res["grid"]:
        assert row["M"] == pytest.approx(row["M_multiplier"] * res["M_rot"]["M"])
        for name in ("jump", "kink", "slope_left", "slope_right"):
            assert set(row[name]) == {"est", "se", "bias", "lo", "hi", "n"}
            assert row[name]["lo"] <= row[name]["est"] <= row[name]["hi"]
    assert {(row["h"], row["donut"]) for row in res["grid"]} == {
        (h, d) for h in K.H_GRID for d in (False, True)}
    assert res["jump"]["h"] == K.JUMP_H
    assert [row["fake_cutoff"] for row in res["placebo"]["rows"]] == list(K.PLACEBO_CUTOFFS)


def test_placebo_windows_stay_on_the_on_time_side(tmp_path, monkeypatch):
    """A fake cutoff of k must put the whole window at or below day 0 (no real-cutoff leakage)."""
    from olist import paths
    monkeypatch.setattr(paths, "RESULTS", tmp_path)
    res = K.build(con=_synthetic_con())
    for row in res["placebo"]["rows"]:
        assert row["days_left"] == [row["fake_cutoff"] - K.PLACEBO_H + 1, row["fake_cutoff"]]
        assert row["days_right"] == [row["fake_cutoff"] + 1, row["fake_cutoff"] + K.PLACEBO_H]
        assert max(row["days_right"]) <= 0
        assert row["sensitivity_M_left"]["M"] == pytest.approx(res["M_rot"]["left"])
