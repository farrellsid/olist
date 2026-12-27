"""The kink at the promise date, with honest confidence intervals (contract D11).

The running variable is r = days_late (integer days). The cutoff sits at c = 0.5, between the
promised day (r = 0, on time) and the day after it (r = 1, the first late day). The estimand is
the change in slope of the review score at that cutoff: stars lost per extra day late. The jump
is reported alongside and is expected to be about zero (there is no jump).

Inference is honest in the Armstrong-Kolesar sense: with about seven daily support points per
side the usual asymptotics do not apply, so instead of assuming the local linear fit is
unbiased we bound the second derivative of the conditional mean by M on each side, carry the
resulting worst-case bias B through to the interval, and widen the interval by the folded-normal
critical value cv(B/se). M itself comes from a rule of thumb (a global quadratic per side), and
the grid reports 0.5 M and 2 M so the reader can see how much the interval depends on it.

    python -m olist.kink build     # -> results/kink.json, results/kink.md

Nothing here tunes M, h or the donut to move a number: the donut rows are reported as they come
out (contract D11 says so).
"""
from __future__ import annotations

import json
import sys

import numpy as np
from scipy import stats

# --- contract D11 constants -------------------------------------------------------------------
CUTOFF = 0.5                 # between r = 0 (on time) and r = 1 (first late day)
ROT_WINDOW = 14              # rule-of-thumb M: global quadratic on r in [-14, 0] and [1, 14]

# --- build() grid -----------------------------------------------------------------------------
H_GRID = (3, 5, 7)
DONUT_GRID = (False, True)
M_MULTIPLIERS = (0.5, 1.0, 2.0)
PLACEBO_CUTOFFS = (-7, -5, -3)   # fake cutoffs, on the on-time side only
PLACEBO_H = 3
JUMP_H = 5

RY_SQL = "select days_late, review_score from analysis_orders"


# Above this |t| the folded normal's lower tail is below machine precision, so the quantile is
# the one-sided |t| + z(1 - alpha) to the last bit. Switching there also keeps the function
# finite when the bias dwarfs the standard error: scipy's ncx2.ppf returns nan once the
# noncentrality t**2 gets very large, which happens on an exactly fitted (zero-residual) sample.
_CV_ASYMPTOTE_T = 50.0


def cv_honest(t: float, alpha: float = 0.05) -> float:
    """Critical value for a bias-bounded interval: c with P(|N(t, 1)| <= c) = 1 - alpha.

    |N(t, 1)| squared is noncentral chi-square with 1 degree of freedom and noncentrality t**2,
    so the quantile is the square root of that distribution's quantile. cv(0) = 1.959964 (the
    usual two-sided value); as the worst-case bias comes to dominate the noise the interval
    becomes one-sided and cv grows like |t| + 1.644854.
    """
    t = abs(float(t))
    if not np.isfinite(t):
        raise ValueError("cv_honest needs a finite t (bias / standard error)")
    if t >= _CV_ASYMPTOTE_T:
        return float(t + stats.norm.ppf(1.0 - alpha))
    return float(np.sqrt(stats.ncx2.ppf(1.0 - alpha, 1, t * t)))


def _clean(r, y):
    r = np.asarray(r, dtype=float).ravel()
    y = np.asarray(y, dtype=float).ravel()
    if r.size != y.size:
        raise ValueError(f"r and y must be the same length ({r.size} vs {y.size})")
    ok = np.isfinite(r) & np.isfinite(y)
    return r[ok], y[ok]


def rot_M(r, y, window: int = ROT_WINDOW):
    """Rule-of-thumb bound on |f''| (contract D11): 2 x |quadratic coefficient| per side.

    Returns (M, [M_left, M_right]) with M = max(M_left, M_right). The quadratic is a plain
    unweighted OLS fit of y on [1, x, x**2] over r in [-window, 0] (left) and [1, window]
    (right); x = r - CUTOFF, but a shift does not change the quadratic coefficient.
    """
    r, y = _clean(r, y)
    sides = []
    for lo, hi, name in ((-window, 0, "left"), (1, window, "right")):
        m = (r >= lo) & (r <= hi)
        x = r[m] - CUTOFF
        if np.unique(x).size < 3:
            raise ValueError(
                f"rule-of-thumb M needs at least 3 distinct days on the {name} side "
                f"(r in [{lo}, {hi}]); found {np.unique(x).size}")
        design = np.column_stack([np.ones(x.size), x, x * x])
        beta = np.linalg.lstsq(design, y[m], rcond=None)[0]
        sides.append(2.0 * abs(float(beta[2])))
    return max(sides), sides


def _support(r, h: int, donut: bool):
    """D11 window: left r in {-h+1, ..., 0}, right r in {1, ..., h}; donut drops r in {0, 1}."""
    keep = (r >= -h + 1) & (r <= h)
    if donut:
        keep &= (r != 0) & (r != 1)
    return keep


def kink(r, y, h: int, donut: bool = False, M: float = 0.0, alpha: float = 0.05) -> dict:
    """Local linear kink estimate at r = CUTOFF with honest CIs (contract D11).

    Weighted least squares of y on [1, x, D, D*x] with x = r - 0.5 and D = 1[r >= 1], triangular
    weights w = 1 - |x| / h over the D11 window. Returns a dict with "jump" (coefficient on D),
    "kink" (on D*x, the change in slope), "slope_left" (on x) and "slope_right"
    (slope_left + kink); each is {"est", "se", "bias", "lo", "hi", "n"}.

    se is EHW (sum of a_i**2 e_i**2 for the estimate's own linear weights a and the fit's own
    residuals e). bias is the worst-case bias B = (M/2) * sum |a_i| x_i**2 under |f''| <= M;
    slope_left carries no bias by D11. The interval is est +- cv(B/se) * se.
    """
    if h < 1:
        raise ValueError(f"bandwidth h must be at least 1 day (got {h})")
    if M < 0:
        raise ValueError(f"M must not be negative (got {M})")
    r, y = _clean(r, y)
    keep = _support(r, h, donut)
    rk, yk = r[keep], y[keep]
    x = rk - CUTOFF
    d = (rk >= 1).astype(float)
    side = "donut window" if donut else "window"
    for label, mask in (("left (on time, r <= 0)", d == 0), ("right (late, r >= 1)", d == 1)):
        if not mask.any():
            raise ValueError(
                f"no data on the {label} of the cutoff in the h = {h} {side}: "
                f"the kink needs orders on both sides")
        if np.unique(rk[mask]).size < 2:
            raise ValueError(
                f"only one distinct day on the {label} of the cutoff in the h = {h} {side}: "
                f"a line through one day is not identified")

    w = 1.0 - np.abs(x) / h
    design = np.column_stack([np.ones(x.size), x, d, d * x])
    xtw = design.T * w                                   # 4 x n
    try:
        weights = np.linalg.solve(xtw @ design, xtw)     # 4 x n, beta = weights @ y
    except np.linalg.LinAlgError as exc:                 # pragma: no cover - guarded above
        raise ValueError(f"the h = {h} {side} does not identify the four coefficients: {exc}")
    beta = weights @ yk
    resid = yk - design @ beta

    out = {}
    quantities = (
        ("jump", weights[2], float(beta[2]), True),
        ("kink", weights[3], float(beta[3]), True),
        ("slope_left", weights[1], float(beta[1]), False),
        ("slope_right", weights[1] + weights[3], float(beta[1] + beta[3]), True),
    )
    for name, a, est, biased in quantities:
        se = float(np.sqrt(np.sum(a * a * resid * resid)))
        b = (M / 2.0) * float(np.sum(np.abs(a) * x * x)) if biased else 0.0
        if se > 0:
            half = cv_honest(b / se, alpha) * se
        else:
            # cv(B/se) * se -> B as se -> 0: with no residual variance only the bias is left.
            half = b
        out[name] = {"est": est, "se": se, "bias": b,
                     "lo": est - half, "hi": est + half, "n": int(rk.size)}
    return out


# --- results/kink.json ---------------------------------------------------------------------

def _grid(r, y, m_rot: float) -> list[dict]:
    rows = []
    for h in H_GRID:
        for donut in DONUT_GRID:
            for mult in M_MULTIPLIERS:
                m = mult * m_rot
                est = kink(r, y, h, donut=donut, M=m)
                rows.append({"h": h, "donut": donut, "M_multiplier": mult, "M": m, **est})
    return rows


def _placebo(r, y, m_rot: float, m_left: float) -> dict:
    """Kinks at fake cutoffs on the on-time side only (contract D11).

    Only orders with days_late <= 0 enter, and r is shifted by the fake cutoff so that the fake
    cutoff again sits between r = 0 and r = 1: a fake cutoff of -7 makes day -7 the "on time"
    day and day -6 the first "late" day. With h = 3 the widest placebo window is days -9..-4, so
    no placebo window touches the real cutoff.
    """
    on_time = r <= 0
    r0, y0 = r[on_time], y[on_time]
    rows = []
    for fake in PLACEBO_CUTOFFS:
        shifted = r0 - fake
        main = kink(shifted, y0, PLACEBO_H, M=m_rot)
        alt = kink(shifted, y0, PLACEBO_H, M=m_left)
        rows.append({
            "fake_cutoff": fake,
            "days_left": [fake - PLACEBO_H + 1, fake],
            "days_right": [fake + 1, fake + PLACEBO_H],
            "n": main["kink"]["n"],
            "M": m_rot,
            **{k: v for k, v in main.items()},
            "sensitivity_M_left": {"M": m_left, "kink": alt["kink"]},
        })
    return {
        "h": PLACEBO_H,
        "sample": "analysis_orders with days_late <= 0 (the on-time side only)",
        "M": m_rot,
        "M_left": m_left,
        "note": ("A fake cutoff of k puts the break between day k and day k + 1 and shifts r by k, "
                 "so the fake cutoff sits between r = 0 and r = 1 exactly as the real one does. "
                 "The headline CI uses the same M as the real estimate so the rows compare "
                 "directly; sensitivity_M_left uses the left-side rule-of-thumb M, which is the "
                 "curvature bound that actually applies where these windows sit."),
        "rows": rows,
    }


def _rdrobust_crosscheck(r, y) -> dict:
    """Optional conventional cross-check (a row, never the method).

    rdrobust with deriv = 1, p = 1, triangular kernel, h = JUMP_H and c = 0.5 fits the same local
    linear model on the same support, so its "Conventional" row should land on our point
    estimate. Its CIs assume the fit is unbiased, so they are conventional, not honest.
    """
    note = ("conventional, not honest: rdrobust's intervals assume the local linear fit is "
            "unbiased, which is what the honest CIs here refuse to assume with about seven "
            "daily support points per side. Point estimate only, as a cross-check.")
    try:
        from rdrobust import rdrobust as _rd
        out = _rd(y=np.asarray(y, float), x=np.asarray(r, float), c=CUTOFF,
                  deriv=1, p=1, h=float(JUMP_H), kernel="tri", masspoints="off")
        return {
            "available": True, "h": JUMP_H, "deriv": 1, "p": 1, "kernel": "tri",
            "kink_est": float(np.asarray(out.coef)[0, 0]),
            "kink_se": float(np.asarray(out.se)[0, 0]),
            "kink_ci_conventional": [float(np.asarray(out.ci)[0, 0]),
                                     float(np.asarray(out.ci)[0, 1])],
            "note": note,
        }
    except Exception as exc:                      # the cross-check never blocks the build
        return {"available": False, "reason": f"{type(exc).__name__}: {exc}", "note": note}


def _markdown(res: dict) -> str:
    m = res["M_rot"]
    lines = [
        "# The kink at the promise date, with honest confidence intervals",
        "",
        "Descriptive of this data. Numbers: `results/kink.json`, built by",
        "`python -m olist.kink build` from `analysis_orders` (contract D3,",
        f"{res['sample']['n']:,} delivered and reviewed orders). Method: contract D11.",
        "",
        "## What is being estimated",
        "",
        "The running variable is days late: 0 is the promised day, 1 the day after it. The cutoff",
        "sits at 0.5, between them. The estimate is the change in slope of the review score at",
        "that cutoff, in stars per day, with the step at the cutoff (the jump) reported next to",
        "it. Each side gets its own line, fitted with triangular weights over a window of h days.",
        "",
        "The confidence intervals are honest in the sense of Armstrong and Kolesar: with about",
        "seven daily support points per side, instead of assuming the straight line is the truth",
        "we bound the curvature of the underlying curve by M on each side, work out the largest",
        "bias that bound allows, and widen the interval by it. M comes from a rule of thumb (a",
        f"quadratic fitted to each side over {m['window_days']} days). The late side sets it at",
        f"{m['right']:.5f}; the on-time side is far flatter at {m['left']:.5f}, so M is",
        f"{m['M']:.5f}. The table shows 0.5 M and 2 M as well, because the interval depends on M",
        "and the reader should be able to see how much.",
        "",
        "## Kink estimates (stars per day)",
        "",
        "| h (days) | donut | M | estimate | se | worst-case bias | honest 95% CI | n |",
        "|---:|:--|---:|---:|---:|---:|:--|---:|",
    ]
    for row in res["grid"]:
        k = row["kink"]
        lines.append(
            f"| {row['h']} | {'yes' if row['donut'] else 'no'} | {row['M']:.5f} | "
            f"{k['est']:.4f} | {k['se']:.4f} | {k['bias']:.4f} | "
            f"[{k['lo']:.4f}, {k['hi']:.4f}] | {k['n']:,} |")

    j = res["jump"]
    lines += [
        "",
        "## What the table says",
        "",
        f"The point estimates are stable in sign and size: between {res['headline']['kink_min']:.2f}",
        f"and {res['headline']['kink_max']:.2f} stars per day across every cell of the grid. Each",
        "extra day past the promise costs about a third of a star in this data.",
        "",
        "Without the donut, at the rule-of-thumb M, the honest interval excludes zero at all three",
        "bandwidths. **With the donut, which drops the promised day and the first late day, the",
        "honest interval includes zero at all three bandwidths.** That is the result as it came",
        "out; nothing here was tuned to move it (contract D11 says so in as many words). It is a",
        "finding, not a bug.",
        "",
        "What that does mean: on the honest standard, this data does not rule out a curve whose",
        "slope does not change at the promise date once the two days either side of it are set",
        "aside. The donut has to reach across two missing days, so the curvature bound allows a",
        f"large bias ({res['headline']['donut_bias_h5']:.2f} stars per day at h = 5), and a wide",
        "interval follows from that bound, not from noisy data (the standard errors barely move).",
        "",
        "What it does not mean: it is not evidence that lateness is free, and it does not touch the",
        "damage curve itself, which is a description rather than an estimate. In this data the mean",
        "score is 4.03 on the promised day, 3.73 one day later, 3.18 two days later and 2.68 three",
        "days later (contract D8, `results/timing.json`). The reading the donut is consistent with",
        "is that the cost starts on the second late day rather than the first, which is itself a",
        "decision about how much grace a promise can carry.",
        "",
        "## The jump, the placebos, and the cross-check",
        "",
        f"At h = {j['h']} the step at the cutoff is {j['est']:.4f} stars, with an honest CI of",
        f"[{j['lo']:.4f}, {j['hi']:.4f}] on {j['n']:,} orders: the interval includes zero. Next to",
        "the 2-star raw gap between on-time and late orders, and next to a third of a star per day",
        "of lateness, a step of this size is small and this data does not separate it from zero.",
        "The damage is in the change of slope, not in a step. A headline built on the step would",
        "have had to report a number its own interval cannot sign.",
        "",
        "Placebo kinks, on the on-time side only (so no placebo window touches the real cutoff),",
        f"at fake cutoffs {', '.join(str(c) for c in PLACEBO_CUTOFFS)} days and h = {PLACEBO_H}:",
        "",
        "| fake cutoff | estimate | se | honest 95% CI (same M) | honest 95% CI (left-side M) | n |",
        "|---:|---:|---:|:--|:--|---:|",
    ]
    for row in res["placebo"]["rows"]:
        k, alt = row["kink"], row["sensitivity_M_left"]["kink"]
        lines.append(
            f"| {row['fake_cutoff']} | {k['est']:.4f} | {k['se']:.4f} | "
            f"[{k['lo']:.4f}, {k['hi']:.4f}] | [{alt['lo']:.4f}, {alt['hi']:.4f}] | {k['n']:,} |")
    lines += [
        "",
        "The on-time side is close to flat, so a placebo break there should be small, and it is.",
        "The left-side M column is the sharper test of the two: it uses the curvature bound that",
        "actually applies where these windows sit, instead of the bound set by the late side.",
        "",
    ]
    cc = res["rdrobust_crosscheck"]
    if cc.get("available"):
        lines.append(
            f"Cross-check: rdrobust (deriv = 1, p = 1, triangular, h = {cc['h']}, c = 0.5) gives a "
            f"kink of {cc['kink_est']:.4f} with a conventional interval of "
            f"[{cc['kink_ci_conventional'][0]:.4f}, {cc['kink_ci_conventional'][1]:.4f}]. "
            "Conventional, not honest: it assumes the straight line is unbiased.")
    else:
        lines.append(f"Cross-check: rdrobust did not run here ({cc.get('reason')}).")
    lines += [
        "",
        "## Limits",
        "",
        "Day-level running variable, about seven support points per side; the count of orders",
        "drops sharply across the cutoff, which is why the donut is the main",
        "check rather than a footnote. These are estimates on observational data: the window is",
        "narrow and the two sides look similar, but nothing here was randomised.",
        "",
    ]
    return "\n".join(lines) + "\n"


def build(con=None) -> dict:
    from olist import db, paths
    con = con or db.connect()
    r, y = np.array(con.execute(RY_SQL).fetchall(), dtype=float).T
    r, y = _clean(r, y)

    m_rot, sides = rot_M(r, y)
    grid = _grid(r, y, m_rot)
    jump_cell = kink(r, y, JUMP_H, donut=False, M=m_rot)
    jump = {"h": JUMP_H, "donut": False, "M": m_rot, **jump_cell["jump"],
            "includes_zero": bool(jump_cell["jump"]["lo"] < 0 < jump_cell["jump"]["hi"]),
            "note": ("Contract D11: there is no step at the promise date, "
                     "the damage is a change in slope. Reported so the absence is visible.")}

    kinks = [row["kink"]["est"] for row in grid]
    donut_h5 = next(row for row in grid
                    if row["h"] == 5 and row["donut"] and row["M_multiplier"] == 1.0)
    headline = {
        "kink_min": min(kinks), "kink_max": max(kinks),
        "donut_includes_zero_at_rot_M": all(
            row["kink"]["lo"] < 0 < row["kink"]["hi"]
            for row in grid if row["donut"] and row["M_multiplier"] == 1.0),
        "no_donut_excludes_zero_at_rot_M": all(
            not (row["kink"]["lo"] < 0 < row["kink"]["hi"])
            for row in grid if not row["donut"] and row["M_multiplier"] == 1.0),
        "donut_bias_h5": donut_h5["kink"]["bias"],
        "note": ("The point estimates hold across the grid; at the rule-of-thumb M the donut's "
                 "honest CIs include 0 while the no-donut CIs do not. Reported as it came out "
                 "(contract D11)."),
    }

    result = {
        "sample": {
            "n": int(r.size),
            "source": "analysis_orders (contract D3)",
            "running_variable": "days_late (integer days; 0 = the promised day)",
            "outcome": "review_score (1-5 stars)",
            "cutoff": CUTOFF,
        },
        "M_rot": {
            "M": m_rot, "left": sides[0], "right": sides[1],
            "window_days": ROT_WINDOW,
            "multipliers": list(M_MULTIPLIERS),
            "note": ("Rule of thumb (contract D11): a global quadratic of the score on the day "
                     "count over r in [-14, 0] and [1, 14]; M = max over sides of 2 x |quadratic "
                     "coefficient|. The late side sets M; the on-time side is far flatter."),
        },
        "grid": grid,
        "placebo": _placebo(r, y, m_rot, sides[0]),
        "jump": jump,
        "rdrobust_crosscheck": _rdrobust_crosscheck(r, y),
        "headline": headline,
    }

    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    (paths.RESULTS / "kink.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (paths.RESULTS / "kink.md").write_text(_markdown(result), encoding="utf-8")
    return result


def main(argv):
    if argv[:1] != ["build"]:
        print("usage: python -m olist.kink build")
        return 2
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
