"""The kink estimator with honest CIs (contract D11).

Interface (olist.kink):
  cv_honest(t, alpha=0.05) -> float: c with P(|N(t,1)| <= c) = 1 - alpha.
  rot_M(r, y) -> (M, [M_left, M_right]): rule-of-thumb second-derivative bound (D11).
  kink(r, y, h, donut=False, M=0.0) -> dict with keys "jump", "kink", "slope_left", "slope_right".
     jump/kink/slope_left: {"est", "se", "bias", "lo", "hi", "n"}; slope_right: {"est", ...}.
Toy values were hand-set (exact piecewise-linear data plus a +-0.1 pattern) and checked against
an independent scratch implementation; real-data values are on contract D3's 95,824 orders.
"""
import numpy as np
import pytest

kinkmod = pytest.importorskip("olist.kink")


def test_cv_honest():
    assert kinkmod.cv_honest(0.0) == pytest.approx(1.959964, abs=1e-5)
    assert kinkmod.cv_honest(1.0) == pytest.approx(2.646146, abs=1e-5)
    assert kinkmod.cv_honest(3.0) == pytest.approx(4.644854, abs=1e-5)
    assert kinkmod.cv_honest(-3.0) == pytest.approx(4.644854, abs=1e-5)


def toy():
    r = np.repeat(np.arange(-6, 8), 3).astype(float)
    y = np.where(r >= 1, 4.0 - 0.3 * (r - 0.5), 4.0 - 0.02 * (r - 0.5)) + np.tile([-0.1, 0.0, 0.1], 14)
    return r, y


def test_toy_exact_recovery():
    r, y = toy()
    o = kinkmod.kink(r, y, 5, M=0.1)
    assert o["kink"]["est"] == pytest.approx(-0.28, abs=1e-9)
    assert o["jump"]["est"] == pytest.approx(0.0, abs=1e-9)
    assert o["slope_left"]["est"] == pytest.approx(-0.02, abs=1e-9)
    assert o["slope_right"]["est"] == pytest.approx(-0.30, abs=1e-9)
    assert o["kink"]["n"] == 30
    assert o["kink"]["se"] == pytest.approx(0.025686, abs=1e-5)
    assert o["kink"]["bias"] == pytest.approx(0.452059, abs=1e-5)
    assert o["kink"]["lo"] == pytest.approx(-0.774308, abs=1e-5)
    assert o["kink"]["hi"] == pytest.approx(0.214308, abs=1e-5)
    assert o["jump"]["bias"] == pytest.approx(0.4875, abs=1e-5)
    assert o["slope_left"]["bias"] == 0.0


def test_toy_donut_drops_days_0_and_1():
    r, y = toy()
    assert kinkmod.kink(r, y, 5, donut=True)["kink"]["n"] == 24


@pytest.fixture(scope="module")
def ry(con):
    pytest.importorskip("olist.db")
    from tests.acceptance._db import need_sql
    need_sql("analysis_orders")
    return np.array(con.execute("select days_late, review_score from analysis_orders").fetchall(), float).T


def test_rot_M(ry):
    M, sides = kinkmod.rot_M(*ry)
    assert M == pytest.approx(0.048305, abs=1e-5)
    assert sides[0] == pytest.approx(0.002366, abs=1e-5)


@pytest.mark.parametrize("h, donut, est, lo, hi, n", [
    (3, False, -0.4672, -0.7027, -0.2316, 6122),
    (5, False, -0.4115, -0.6711, -0.1520, 10610),
    (7, False, -0.3533, -0.6818, -0.0248, 17299),
    (3, True, -0.5302, -1.1234, 0.0630, 4022),
    (5, True, -0.3588, -0.7869, 0.0693, 8510),
    (7, True, -0.2953, -0.7642, 0.1735, 15199),
])
def test_real_kink(ry, h, donut, est, lo, hi, n):
    M, _ = kinkmod.rot_M(*ry)
    k = kinkmod.kink(*ry, h, donut=donut, M=M)["kink"]
    assert k["n"] == n
    assert k["est"] == pytest.approx(est, abs=2e-4)
    assert k["lo"] == pytest.approx(lo, abs=2e-4)
    assert k["hi"] == pytest.approx(hi, abs=2e-4)


def test_real_jump_near_zero(ry):
    M, _ = kinkmod.rot_M(*ry)
    j = kinkmod.kink(*ry, 5, M=M)["jump"]
    assert j["lo"] < 0 < j["hi"]
