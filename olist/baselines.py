"""Baselines, covariate balance, density break, piecewise slopes.

Four pieces, all read straight off `analysis_orders` (contract D3), no new SQL view:
  - naive: mean review score, on-time vs late orders (the Kaggle-notebook number, 4.29 vs 2.27).
  - ols_fe: OLS of review_score on distance_km (and its square), customer_state fixed effects and
    main_category fixed effects, plus a lateness regressor -- once with is_late (0/1), once with
    late_days = GREATEST(days_late, 0) (the dose), so the second regression shows the per-day
    cost directly rather than a single step. numpy lstsq on dummies; HC1 (heteroskedasticity-
    consistent) standard errors. Rows with a NULL regressor (distance_km or main_category) are
    dropped and counted.
  - balance: a kink design's covariate-balance check is "no kink (and no jump) in the
    covariates" within the h = 3 support (days_late in [-2, 3]). Applies olist.kink.kink to
    distance_km, freight_total, price_total, promised_days, the SP share and the top-5
    categories' shares, each with its own rule-of-thumb M (contract D11). Reported as it comes
    out, never filtered.
  - density: order counts per days_late in [-7, 7], and the ratio across the cutoff (day 1 over
    day 0) against the same-side ratio the day before (day 0 over day -1); likely causes are
    named as hypotheses, not findings.
  - piecewise: OLS slope of review_score on days_late for days 1-3, 4-6, 7-14 and -10..0 (the
    curve is concave, contract D8; the headline uses days 1-3 "where most of the money is").

    python -m olist.baselines build     # -> results/baselines.json, results/baselines.md
"""
from __future__ import annotations

import json
import sys

import numpy as np

from olist import db, kink as K, paths

BALANCE_H = 3   # support days_late in [-2, 3], same bandwidth as the kink's h = 3

NAIVE_SQL = """
    select is_late, avg(review_score) as mean_score, count(*) as n
    from analysis_orders
    group by is_late
"""

OLS_SQL = """
    select review_score, days_late, distance_km, customer_state, main_category
    from analysis_orders
"""

COVARIATE_SQL = """
    select days_late, distance_km, freight_total, price_total, promised_days, customer_state,
           main_category
    from analysis_orders
"""

TOP5_CATEGORY_SQL = """
    select main_category, count(*) as n
    from analysis_orders
    where main_category is not null
    group by main_category
    order by n desc, main_category
    limit 5
"""

DENSITY_SQL = """
    select days_late, count(*) as n
    from analysis_orders
    where days_late between -7 and 7
    group by days_late
"""

PIECEWISE_SQL = """
    select
        regr_slope(review_score, days_late) filter (where days_late between 1 and 3) as s1_3,
        count(*) filter (where days_late between 1 and 3) as n1_3,
        regr_slope(review_score, days_late) filter (where days_late between 4 and 6) as s4_6,
        count(*) filter (where days_late between 4 and 6) as n4_6,
        regr_slope(review_score, days_late) filter (where days_late between 7 and 14) as s7_14,
        count(*) filter (where days_late between 7 and 14) as n7_14,
        regr_slope(review_score, days_late) filter (where days_late between -10 and 0) as sneg,
        count(*) filter (where days_late between -10 and 0) as nneg
    from analysis_orders
"""


def _naive(con) -> dict:
    by_late = {bool(is_late): {"mean_score": m, "n": n}
               for is_late, m, n in con.execute(NAIVE_SQL).fetchall()}
    on_time, late = by_late[False], by_late[True]
    return {
        "on_time": on_time,
        "late": late,
        "gap": on_time["mean_score"] - late["mean_score"],
        "note": ("Naive mean review score, on-time vs late orders, no adjustment of any kind "
                 "(the Kaggle-notebook number)."),
    }


def _encode_fe(rows) -> dict:
    """Common design pieces for both ols_fe regressions: y, the two lateness regressors,
    distance_km, and dummy matrices for customer_state and main_category (first level of each,
    sorted, is the reference, absorbed into the intercept). Drops rows with a NULL distance_km
    (multi-seller orders, contract D2) or NULL main_category (unknown category, contract D2)."""
    y, is_late_l, late_days_l, dist_l, states, cats = [], [], [], [], [], []
    n_dropped = 0
    for score, days_late, distance_km, state, cat in rows:
        if distance_km is None or cat is None:
            n_dropped += 1
            continue
        y.append(score)
        is_late_l.append(1.0 if days_late >= 1 else 0.0)
        late_days_l.append(float(max(days_late, 0)))
        dist_l.append(distance_km)
        states.append(state)
        cats.append(cat)

    state_levels = sorted(set(states))
    cat_levels = sorted(set(cats))
    state_cols = state_levels[1:]
    cat_cols = cat_levels[1:]
    state_idx = {s: i for i, s in enumerate(state_cols)}
    cat_idx = {c: i for i, c in enumerate(cat_cols)}
    n = len(y)
    state_mat = np.zeros((n, len(state_cols)))
    cat_mat = np.zeros((n, len(cat_cols)))
    for i, s in enumerate(states):
        j = state_idx.get(s)
        if j is not None:
            state_mat[i, j] = 1.0
    for i, c in enumerate(cats):
        j = cat_idx.get(c)
        if j is not None:
            cat_mat[i, j] = 1.0

    return {
        "y": np.asarray(y, dtype=float),
        "is_late": np.asarray(is_late_l, dtype=float),
        "late_days": np.asarray(late_days_l, dtype=float),
        "distance_km": np.asarray(dist_l, dtype=float),
        "state_mat": state_mat, "cat_mat": cat_mat,
        "n_dropped": n_dropped,
        "n_states": len(state_levels), "n_categories": len(cat_levels),
    }


def _fit_ols(enc: dict, regressor_name: str) -> dict:
    """OLS of y on [1, regressor, distance_km, distance_km**2, state FE, category FE], HC1 SEs."""
    y = enc["y"]
    dist = enc["distance_km"]
    design = np.column_stack(
        [np.ones_like(y), enc[regressor_name], dist, dist * dist, enc["state_mat"], enc["cat_mat"]])
    beta, *_ = np.linalg.lstsq(design, y, rcond=None)
    resid = y - design @ beta
    n, k = design.shape
    xtx_inv = np.linalg.pinv(design.T @ design)
    meat = (design * resid[:, None]).T @ (design * resid[:, None])
    hc1 = n / (n - k) if n > k else float("nan")
    vcov = hc1 * (xtx_inv @ meat @ xtx_inv)
    se = np.sqrt(np.clip(np.diag(vcov), 0.0, None))

    ss_res = float(np.sum(resid ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")

    names = ["intercept", regressor_name, "distance_km", "distance_km_sq"]
    return {
        "n": n, "n_dropped": enc["n_dropped"],
        "dropped_reason": "NULL distance_km (multi-seller orders) or NULL main_category (unknown category)",
        "n_state_fe": enc["n_states"], "n_category_fe": enc["n_categories"],
        "coef": {name: float(beta[i]) for i, name in enumerate(names)},
        "se_hc1": {name: float(se[i]) for i, name in enumerate(names)},
        "r2": r2,
    }


def _ols_fe(con) -> dict:
    rows = con.execute(OLS_SQL).fetchall()
    enc = _encode_fe(rows)
    return {
        "note": ("OLS of review_score on distance_km (and its square), customer_state fixed "
                 "effects and main_category fixed effects, plus a lateness regressor: is_late "
                 "(0/1) first, then late_days = GREATEST(days_late, 0) so the per-day dose "
                 "shows. HC1 (heteroskedasticity-consistent) standard errors. Not causal: "
                 "distance and the FE are controls, not an identification strategy."),
        "is_late": _fit_ols(enc, "is_late"),
        "late_days": _fit_ols(enc, "late_days"),
    }


def _balance(con) -> dict:
    rows = con.execute(COVARIATE_SQL).fetchall()
    days_late = np.array([r[0] for r in rows], dtype=float)
    distance_km = np.array([np.nan if r[1] is None else r[1] for r in rows], dtype=float)
    freight_total = np.array([np.nan if r[2] is None else r[2] for r in rows], dtype=float)
    price_total = np.array([np.nan if r[3] is None else r[3] for r in rows], dtype=float)
    promised_days = np.array([np.nan if r[4] is None else r[4] for r in rows], dtype=float)
    state = [r[5] for r in rows]
    category = [r[6] for r in rows]

    top5 = [c for c, _ in con.execute(TOP5_CATEGORY_SQL).fetchall()]

    covariates = {
        "distance_km": distance_km,
        "freight_total": freight_total,
        "price_total": price_total,
        "promised_days": promised_days,
        "sp_share": np.array([1.0 if s == "SP" else 0.0 for s in state], dtype=float),
    }
    for cat in top5:
        covariates[f"category_share_{cat}"] = np.array(
            [1.0 if c == cat else 0.0 for c in category], dtype=float)

    out = {}
    for name, y in covariates.items():
        m_rot, sides = K.rot_M(days_late, y)
        est = K.kink(days_late, y, BALANCE_H, M=m_rot)
        out[name] = {
            "M_rot": m_rot, "M_left": sides[0], "M_right": sides[1],
            "kink": est["kink"], "jump": est["jump"],
        }

    return {
        "window": f"days_late in [-{BALANCE_H - 1}, {BALANCE_H}] (h = {BALANCE_H} support, contract D11)",
        "top5_categories": top5,
        "covariates": out,
        "note": ("A kink design's balance check is \"no kink, and no jump, in the covariates\": "
                 "if orders just before and just after the promise differ in distance, freight, "
                 "price, promised length or composition, the change in slope at the cutoff could "
                 "be picking up a difference in who is in each group rather than a day of "
                 "waiting. Each covariate gets its own rule-of-thumb M (contract D11); every "
                 "covariate is reported, none is used to filter the sample."),
    }


def _density(con) -> dict:
    counts = {d: 0 for d in range(-7, 8)}
    counts.update({d: n for d, n in con.execute(DENSITY_SQL).fetchall()})
    day_m1, day_0, day_1 = counts[-1], counts[0], counts[1]
    return {
        "counts": [{"days_late": d, "n": counts[d]} for d in range(-7, 8)],
        "ratio_day1_over_day0": (day_1 / day_0) if day_0 else None,
        "ratio_day0_over_day_minus1": (day_0 / day_m1) if day_m1 else None,
        "note": ("Hypotheses, not findings, for any drop in order counts across the cutoff: "
                 "carrier due-date prioritisation (an order due \"today\" "
                 "may get pushed to be delivered on day 0 rather than slip to day 1), or a "
                 "recording effect once an order is already late (the delivered timestamp may be "
                 "captured differently)."),
    }


def _piecewise(con) -> dict:
    s1_3, n1_3, s4_6, n4_6, s7_14, n7_14, sneg, nneg = con.execute(PIECEWISE_SQL).fetchone()
    return {
        "days_1_3": {"slope": s1_3, "n": n1_3},
        "days_4_6": {"slope": s4_6, "n": n4_6},
        "days_7_14": {"slope": s7_14, "n": n7_14},
        "days_neg10_0": {"slope": sneg, "n": nneg},
        "note": ("OLS slope of review_score on days_late (order level, DuckDB regr_slope). "
                 "Contract D8: the damage curve is concave, so the headline uses days 1-3, where "
                 "most of the money is."),
    }


def _markdown(res: dict) -> str:
    n = res["naive"]
    ols = res["ols_fe"]
    bal = res["balance"]
    dens = res["density"]
    pw = res["piecewise"]
    lines = [
        "# Baselines, covariate balance, density break, piecewise slopes",
        "",
        "Descriptive of this data. Numbers: `results/baselines.json`, built by",
        "`python -m olist.baselines build` from `analysis_orders` (contract D3).",
        "",
        "## 1. Naive gap",
        "",
        f"On-time mean score {n['on_time']['mean_score']:.4f} (n={n['on_time']['n']:,}); late mean "
        f"score {n['late']['mean_score']:.4f} (n={n['late']['n']:,}); gap {n['gap']:.4f} stars. "
        "This is the Kaggle-notebook number: no adjustment of any kind.",
        "",
        "## 2. OLS with distance, state and category fixed effects",
        "",
        "| regressor | n | n dropped | coef on lateness | se (HC1) | distance_km | "
        "distance_km^2 | r2 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key, label in (("is_late", "is_late (0/1)"), ("late_days", "late_days (dose)")):
        o = ols[key]
        lines.append(
            f"| {label} | {o['n']:,} | {o['n_dropped']:,} | {o['coef'][key]:.4f} | "
            f"{o['se_hc1'][key]:.4f} | {o['coef']['distance_km']:.6f} | "
            f"{o['coef']['distance_km_sq']:.8f} | {o['r2']:.4f} |")
    lines += [
        "",
        f"Rows dropped for a NULL distance_km or main_category: {ols['is_late']['n_dropped']:,} "
        f"of {ols['is_late']['n'] + ols['is_late']['n_dropped']:,}. The dose regressor "
        "(late_days) is the one that matters for the per-day cost story; is_late is a single "
        "step and is reported next to it for comparison. Not causal: distance and the fixed "
        "effects are controls here, not an identification strategy (that is what the kink in "
        "`olist.kink` is for).",
        "",
        "## 3. Covariate balance in the kink's support window",
        "",
        f"{bal['window']}. Top-5 categories by order count: {', '.join(bal['top5_categories'])}.",
        "",
        "| covariate | M_rot | kink est | kink 95% CI | jump est | jump 95% CI |",
        "|---|---:|---:|:--|---:|:--|",
    ]
    for name, c in bal["covariates"].items():
        k, j = c["kink"], c["jump"]
        lines.append(
            f"| {name} | {c['M_rot']:.5f} | {k['est']:.4f} | [{k['lo']:.4f}, {k['hi']:.4f}] | "
            f"{j['est']:.4f} | [{j['lo']:.4f}, {j['hi']:.4f}] |")
    lines += [
        "",
        bal["note"],
        "",
        "## 4. Density break across the cutoff",
        "",
        f"Ratio of orders at day +1 to day 0: {dens['ratio_day1_over_day0']:.4f}; the same-side "
        f"ratio the day before, day 0 to day -1: {dens['ratio_day0_over_day_minus1']:.4f}.",
        "",
        dens["note"],
        "",
        "## 5. Piecewise slopes (stars per day, OLS)",
        "",
        "| window | slope | n |",
        "|---|---:|---:|",
        f"| days -10..0 | {pw['days_neg10_0']['slope']:.4f} | {pw['days_neg10_0']['n']:,} |",
        f"| days 1-3 | {pw['days_1_3']['slope']:.4f} | {pw['days_1_3']['n']:,} |",
        f"| days 4-6 | {pw['days_4_6']['slope']:.4f} | {pw['days_4_6']['n']:,} |",
        f"| days 7-14 | {pw['days_7_14']['slope']:.4f} | {pw['days_7_14']['n']:,} |",
        "",
        pw["note"],
        "",
        "## Limits",
        "",
        "The naive gap and the OLS FE regressions are both descriptive: neither controls for "
        "why an order is late, so neither is a causal estimate of lateness's cost (that is the "
        "kink in `olist.kink`, contract D11). The balance check and the density break are both "
        "diagnostics for the kink design, not findings in their own right.",
        "",
    ]
    return "\n".join(lines) + "\n"


def build(con=None) -> dict:
    con = con or db.connect()
    result = {
        "naive": _naive(con),
        "ols_fe": _ols_fe(con),
        "balance": _balance(con),
        "density": _density(con),
        "piecewise": _piecewise(con),
    }
    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    (paths.RESULTS / "baselines.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (paths.RESULTS / "baselines.md").write_text(_markdown(result), encoding="utf-8")
    return result


def main(argv):
    if argv[:1] != ["build"]:
        print("usage: python -m olist.baselines build")
        return 2
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
