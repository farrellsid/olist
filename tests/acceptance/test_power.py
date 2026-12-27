"""Power for the survey-timing A/B proposal (olist.power).

Interface:
  n_per_arm(delta, sd, alpha=0.05, power=0.80) -> int
     two-sided two-sample z test on means, equal arms: ceil(2 (z_{1-a/2} + z_{power})^2 sd^2 / delta^2)
  mde(n_per_arm, sd, alpha=0.05, power=0.80) -> float   (the inverse, unrounded)
  n_per_arm_prop(p0, p1, alpha=0.05, power=0.80) -> int
     ceil((z_a sqrt(2 pbar qbar) + z_b sqrt(p0 q0 + p1 q1))^2 / (p1 - p0)^2), pbar = (p0 + p1) / 2
Hand values: z_.975 = 1.959964, z_.80 = 0.841621.
  n_per_arm(0.2, 1.5) = ceil(2 * 2.801585^2 * 2.25 / 0.04) = ceil(882.999) = 883.
"""
import math

import pytest

power = pytest.importorskip("olist.power")

Z = 1.959963984540054 + 0.8416212335729143


def test_n_per_arm():
    exp = math.ceil(2 * Z**2 * 1.5**2 / 0.2**2)
    assert power.n_per_arm(0.2, 1.5) == exp == 883
    assert power.n_per_arm(0.5, 1.5) == math.ceil(2 * Z**2 * 2.25 / 0.25) == 142


def test_mde_inverse():
    assert power.mde(883, 1.5) == pytest.approx(1.5 * Z * math.sqrt(2 / 883), rel=1e-9)
    assert power.mde(883, 1.5) <= 0.2


def test_prop():
    p0, p1 = 0.40, 0.45
    pbar = (p0 + p1) / 2
    exp = math.ceil((1.959963984540054 * math.sqrt(2 * pbar * (1 - pbar))
                     + 0.8416212335729143 * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) ** 2 / (p1 - p0) ** 2)
    assert power.n_per_arm_prop(p0, p1) == exp
