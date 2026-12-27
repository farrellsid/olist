"""Unit tests for olist/power.py beyond the acceptance test: the round trip between
n_per_arm and mde, the monotonicity a reader will assume when reading the sizing table, and the
input guards. No data, no connection.
"""
from __future__ import annotations

import math

import pytest

from olist import power

Z = 1.959963984540054 + 0.8416212335729143


def test_z_pair_matches_the_hand_values():
    z_a, z_b = power._z_pair(0.05, 0.80)
    assert z_a == pytest.approx(1.959964, abs=5e-7)
    assert z_b == pytest.approx(0.841621, abs=5e-7)
    assert z_a + z_b == pytest.approx(Z, rel=1e-12)


def test_mde_is_the_inverse_of_n_per_arm():
    # n_per_arm rounds up, so the MDE at that n is at or just below the target effect, and
    # feeding the MDE back in returns the same n. The +1 slack is the ceiling: mde(n) can land a
    # hair under the exact effect that n solves, which rounds up to n + 1.
    for delta in (0.1, 0.2, 0.3, 0.5, 1.0):
        for sd in (0.9, 1.4669, 1.5):
            n = power.n_per_arm(delta, sd)
            d_back = power.mde(n, sd)
            assert d_back <= delta
            assert power.n_per_arm(d_back, sd) <= n + 1


def test_n_per_arm_scales_with_the_square_of_sd_over_delta():
    # Doubling the effect quarters the sample; doubling the SD quadruples it. Compared before
    # the ceiling, because rounding up breaks an exact integer ratio.
    def raw(delta, sd):
        return 2 * Z**2 * sd**2 / delta**2

    assert power.n_per_arm(0.2, 1.5) == math.ceil(raw(0.2, 1.5)) == 883
    assert power.n_per_arm(0.4, 1.5) == math.ceil(raw(0.2, 1.5) / 4)
    assert power.n_per_arm(0.2, 3.0) == math.ceil(4 * raw(0.2, 1.5))


def test_n_per_arm_is_sign_blind_and_monotone():
    assert power.n_per_arm(-0.2, 1.5) == power.n_per_arm(0.2, 1.5)
    ns = [power.n_per_arm(d, 1.4669) for d in (0.5, 0.4, 0.3, 0.2, 0.1)]
    assert ns == sorted(ns)


def test_more_power_or_smaller_alpha_needs_more_orders():
    base = power.n_per_arm(0.2, 1.5)
    assert power.n_per_arm(0.2, 1.5, power=0.90) > base
    assert power.n_per_arm(0.2, 1.5, alpha=0.01) > base
    assert power.mde(883, 1.5, power=0.90) > power.mde(883, 1.5)


def test_prop_is_symmetric_in_direction():
    # A 5 pp rise and a 5 pp fall from the same baseline need the same sample.
    assert power.n_per_arm_prop(0.60, 0.65) == power.n_per_arm_prop(0.65, 0.60)


def test_prop_needs_most_orders_near_a_half():
    # Variance is largest at p = 0.5, so the same absolute effect costs more there.
    near_half = power.n_per_arm_prop(0.50, 0.53)
    off_centre = power.n_per_arm_prop(0.85, 0.88)
    assert near_half > off_centre


def test_bad_inputs_raise_value_error():
    with pytest.raises(ValueError):
        power.n_per_arm(0.0, 1.5)
    with pytest.raises(ValueError):
        power.n_per_arm(0.2, 0.0)
    with pytest.raises(ValueError):
        power.n_per_arm(0.2, 1.5, alpha=0.0)
    with pytest.raises(ValueError):
        power.n_per_arm(0.2, 1.5, power=1.0)
    with pytest.raises(ValueError):
        power.mde(0, 1.5)
    with pytest.raises(ValueError):
        power.n_per_arm_prop(0.5, 0.5)
    with pytest.raises(ValueError):
        power.n_per_arm_prop(0.5, 1.2)
