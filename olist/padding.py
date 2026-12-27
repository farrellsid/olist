"""results/padding.json (padding what-if by state and high-lateness months; a
break-even star value for one more promised day).

Contract D9 (padding_whatif), with a break-even framing rather than a sales number.
Descriptive: treats the damage curve as causal, same caveat as D9 itself.

    python -m olist.padding build
"""
from __future__ import annotations

import json
import sys

from olist import db, paths

# States (and high-lateness-month split) with fewer than this many orders at k = 0 are reported
# by name only, not by number: a share or a stars-saved figure on a few hundred orders is noise.
MIN_STATE_N = 300

# Sales lost per extra day of promise, as a share of sales: illustrative, never measured
# here. Fisher, Gallino & Xu (2019, JMR) studied a US apparel retailer on a 7-business-day
# delivery baseline; 0.5-2 % is their estimated range, 1.45 % their point estimate.
ASSUMPTION_BAND = [0.005, 0.01, 0.0145, 0.02]
ASSUMPTION_BAND_LABEL = ("US apparel retailer, 7-business-day baseline (Fisher, Gallino & Xu "
                          "2019); illustrative, not measured here")

OVERALL_SQL = """
    select
        k,
        sum(n * mean_pred_score) / sum(n) as mean_pred_score,
        sum(n * mean_pred_score_cap7) / sum(n) as mean_pred_score_cap7,
        sum(n * exp_days_late) / sum(n) as exp_days_late,
        sum(n * late_share) / sum(n) as late_share
    from padding_whatif
    group by k
    order by k
"""

# k = 0..4 is enough to build the four k -> k+1 differences (k = 0..3) the by_state and
# breakeven sections need.
BY_STATE_MONTH_SQL = """
    select customer_state, high_late_month, k, n, late_share, mean_pred_score, mean_pred_score_cap7
    from padding_whatif
    where k <= 4
    order by customer_state, high_late_month, k
"""

LEFT_SLOPE_SQL = """
    select regr_slope(review_score, days_late)
    from analysis_orders
    where days_late between -10 and 0
"""


def _scalar(con, sql):
    return con.execute(sql).fetchone()[0]


def _group_by_state_month(con) -> dict:
    """{(state, high_late_month): {k: {n, late_share, mean_pred_score, mean_pred_score_cap7}}}."""
    out: dict = {}
    for state, hlm, k, n, late_share, score, score_cap7 in con.execute(
            BY_STATE_MONTH_SQL).fetchall():
        out.setdefault((state, hlm), {})[k] = {
            "n": n, "late_share": late_share,
            "mean_pred_score": score, "mean_pred_score_cap7": score_cap7,
        }
    return out


def _by_state(groups: dict) -> list[dict]:
    rows = []
    for (state, hlm), by_k in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        n0 = by_k[0]["n"]
        if n0 < MIN_STATE_N:
            rows.append({
                "customer_state": state, "high_late_month": hlm, "n": n0,
                "note": "too few orders",
            })
            continue
        saved = []
        for k in range(4):
            saved.append({
                "k": k, "to_k": k + 1,
                "cap7": 1000 * (by_k[k + 1]["mean_pred_score_cap7"] - by_k[k]["mean_pred_score_cap7"]),
                "uncapped": 1000 * (by_k[k + 1]["mean_pred_score"] - by_k[k]["mean_pred_score"]),
            })
        rows.append({
            "customer_state": state, "high_late_month": hlm, "n": n0,
            "late_share_k0": by_k[0]["late_share"],
            "stars_saved_per_1000": saved,
        })
    return rows


def _breakeven(groups: dict) -> dict:
    rows = []
    for (state, hlm), by_k in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        n0 = by_k[0]["n"]
        if n0 < MIN_STATE_N:
            rows.append({
                "customer_state": state, "high_late_month": hlm, "n": n0,
                "note": "too few orders",
            })
            continue
        stars_saved = by_k[1]["mean_pred_score_cap7"] - by_k[0]["mean_pred_score_cap7"]
        by_assumption = []
        for c in ASSUMPTION_BAND:
            if stars_saved > 0:
                b_pct = 100 * c / stars_saved
                sentence = (f"one more promised day pays only if one star of average review is "
                            f"worth more than {b_pct:.2f} % of sales")
            else:
                b_pct = None
                sentence = ("padding buys no stars here (k = 0 to 1 does not raise the "
                             "predicted score), so no star value makes an extra day pay")
            by_assumption.append({"c": c, "breakeven_pct_of_sales": b_pct, "sentence": sentence})
        rows.append({
            "customer_state": state, "high_late_month": hlm, "n": n0,
            "stars_saved_per_order_cap7": stars_saved,
            "by_assumption": by_assumption,
        })
    return rows


def build(con=None) -> dict:
    con = con or db.connect()

    overall = [
        {
            "k": k, "mean_pred_score": score, "mean_pred_score_cap7": score_cap7,
            "exp_days_late": edl, "late_share": late,
        }
        for k, score, score_cap7, edl, late in con.execute(OVERALL_SQL).fetchall()
    ]

    groups = _group_by_state_month(con)
    by_state = _by_state(groups)

    breakeven = {
        "k_from": 0, "k_to": 1,
        "min_state_n": MIN_STATE_N,
        "note": ("B is a break-even threshold computed from the labelled assumption_band, not a "
                 "measured number: never present it as measured. c is the illustrative share of "
                 "sales lost per extra promised day; stars_saved_per_order_cap7 is the measured "
                 "part, from mean_pred_score_cap7 going from k = 0 to k = 1."),
        "rows": _breakeven(groups),
    }

    left_side = {
        "slope_stars_per_day": _scalar(con, LEFT_SLOPE_SQL),
        "window": "days_late in [-10, 0], OLS slope of review_score on days_late (order level)",
        "note": ("Padding buys almost no delight: arriving earlier than promised barely moves the "
                 "review, unlike arriving late (contract D8)."),
    }

    result = {
        "overall": overall,
        "by_state": by_state,
        "breakeven": breakeven,
        "assumption_band": {"values": ASSUMPTION_BAND, "label": ASSUMPTION_BAND_LABEL},
        "left_side": left_side,
    }

    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    (paths.RESULTS / "padding.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main(argv):
    if argv[:1] != ["build"]:
        print("usage: python -m olist.padding build")
        return 2
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
