"""Sample size and minimum detectable effect for the survey-timing A/B proposal.

The interface is fixed by tests/acceptance/test_power.py's docstring. Three functions, no
state, no data access: the sizing numbers that use them live in olist.abplan, which reads the
eligible population, its mean score and its SD out of DuckDB.

Everything here is the textbook two-sample design calculation (normal approximation, equal
arms, two-sided test):

  * means        n per arm = ceil(2 (z_{1-a/2} + z_{power})^2 sd^2 / delta^2)
  * the inverse  mde = sd (z_{1-a/2} + z_{power}) sqrt(2 / n)
  * proportions  n per arm = ceil((z_{1-a/2} sqrt(2 pbar qbar)
                                   + z_{power} sqrt(p0 q0 + p1 q1))^2 / (p1 - p0)^2)

Hand values at the defaults: z_.975 = 1.959964, z_.80 = 0.841621, and
n_per_arm(0.2, 1.5) = ceil(2 * 2.801585^2 * 2.25 / 0.04) = ceil(882.999) = 883.

A review score is an integer 1-5, not a normal draw, so the mean-difference calculation is an
approximation: with n in the hundreds per arm the central limit theorem carries the mean, which
is why the SD comes from the actual eligible population rather than from an assumed shape. The
1-star-share version (a proportion) is exact in the same asymptotic sense and is the secondary
metric for that reason.
"""
from __future__ import annotations

import math

from scipy import stats


def _z_pair(alpha: float, power: float) -> tuple[float, float]:
    """(z_{1-alpha/2}, z_{power}). Two-sided test, one-sided power."""
    if not 0.0 < alpha < 1.0:
        raise ValueError(f"alpha must be in (0, 1), got {alpha}")
    if not 0.0 < power < 1.0:
        raise ValueError(f"power must be in (0, 1), got {power}")
    return float(stats.norm.ppf(1.0 - alpha / 2.0)), float(stats.norm.ppf(power))


def n_per_arm(delta: float, sd: float, alpha: float = 0.05, power: float = 0.80) -> int:
    """Orders per arm needed to detect a difference in means of `delta` with SD `sd`.

    Equal arms, so the experiment needs 2 * n_per_arm orders in total.
    """
    delta = abs(float(delta))
    sd = float(sd)
    if delta <= 0:
        raise ValueError("delta must be non-zero (a zero effect needs an infinite sample)")
    if sd <= 0:
        raise ValueError(f"sd must be positive, got {sd}")
    z_a, z_b = _z_pair(alpha, power)
    z = z_a + z_b
    return math.ceil(2 * z**2 * sd**2 / delta**2)


def mde(n_per_arm: int, sd: float, alpha: float = 0.05, power: float = 0.80) -> float:
    """The inverse of n_per_arm: the smallest difference in means `n_per_arm` per arm can see.

    Unrounded, in the units of `sd` (stars here).
    """
    n = float(n_per_arm)
    sd = float(sd)
    if n <= 0:
        raise ValueError(f"n_per_arm must be positive, got {n_per_arm}")
    if sd <= 0:
        raise ValueError(f"sd must be positive, got {sd}")
    z_a, z_b = _z_pair(alpha, power)
    return sd * (z_a + z_b) * math.sqrt(2.0 / n)


def n_per_arm_prop(p0: float, p1: float, alpha: float = 0.05, power: float = 0.80) -> int:
    """Orders per arm needed to detect a move from proportion `p0` to `p1`.

    Pooled variance under the null, unpooled under the alternative: the convention most A/B
    sizing calculators use, and the one the acceptance test pins.
    """
    p0 = float(p0)
    p1 = float(p1)
    for name, p in (("p0", p0), ("p1", p1)):
        if not 0.0 <= p <= 1.0:
            raise ValueError(f"{name} must be a proportion in [0, 1], got {p}")
    if p0 == p1:
        raise ValueError("p0 and p1 must differ (a zero effect needs an infinite sample)")
    z_a, z_b = _z_pair(alpha, power)
    pbar = (p0 + p1) / 2
    num = (z_a * math.sqrt(2 * pbar * (1 - pbar))
           + z_b * math.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) ** 2
    return math.ceil(num / (p1 - p0) ** 2)
