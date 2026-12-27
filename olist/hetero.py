"""Slope heterogeneity by state, category and distance band.

Reads sql/50_slope_inputs.sql (view slope_inputs: order-level days_late, review_score,
customer_state, main_category, distance_band). For each group with >= MIN_LATE_N late orders
(days_late >= 1), reports:
  - the OLS slope of review_score on days_late over days 1..7 (the late side);
  - the OLS slope over days -10..0 (the on-time side);
  - the h = 5 kink from olist.kink.kink, with its honest CI, at the rule-of-thumb M (contract
    D11) computed once on the *whole* sample, not per group, so every group's interval rests on
    the same curvature bound and groups stay directly comparable.
Groups with fewer than MIN_LATE_N late orders are named but never estimated: a slope or a kink
on a few dozen late orders is noise, not a finding.

This is a descriptive map of where the slope is steeper or flatter, not a battery of per-group
hypothesis tests: no correction for the number of groups compared is attempted or implied, and
no single group's interval should be read as "significant" on its own.

    python -m olist.hetero build     # -> results/hetero.json, results/hetero.md
"""
from __future__ import annotations

import json
import sys

import numpy as np

from olist import db, kink as K, paths

MIN_LATE_N = 200
KINK_H = 5

# name in results/hetero.json -> grouping column in slope_inputs
DIMENSIONS = {
    "by_state": "customer_state",
    "by_category": "main_category",
    "by_distance_band": "distance_band",
}

ALL_SQL = "select days_late, review_score from slope_inputs"

GROUP_AGG_SQL = """
    select
        {col} as group_value,
        count(*) as n,
        count(*) filter (where days_late >= 1) as n_late,
        regr_slope(review_score, days_late) filter (where days_late between 1 and 7) as late_est,
        count(*) filter (where days_late between 1 and 7) as late_n,
        regr_slope(review_score, days_late) filter (where days_late between -10 and 0) as ontime_est,
        count(*) filter (where days_late between -10 and 0) as ontime_n
    from slope_inputs
    group by 1
    order by 1
"""


def _group_ry(con, col: str, value):
    where = f"{col} IS NULL" if value is None else f"{col} = ?"
    params = [] if value is None else [value]
    rows = con.execute(f"select days_late, review_score from slope_inputs where {where}", params).fetchall()
    return np.array(rows, dtype=float).T


def _dimension(con, col: str, m_rot: float) -> list[dict]:
    rows = []
    for group_value, n, n_late, late_est, late_n, ontime_est, ontime_n in con.execute(
            GROUP_AGG_SQL.format(col=col)).fetchall():
        if n_late < MIN_LATE_N:
            rows.append({"group_value": group_value, "n": n, "n_late": n_late,
                         "note": "too few late orders"})
            continue
        r, y = _group_ry(con, col, group_value)
        row = {
            "group_value": group_value, "n": n, "n_late": n_late,
            "ols_late_slope": {"est": late_est, "n": late_n, "window": "days 1..7"},
            "ols_ontime_slope": {"est": ontime_est, "n": ontime_n, "window": "days -10..0"},
        }
        try:
            row["kink_h5"] = K.kink(r, y, KINK_H, donut=False, M=m_rot)["kink"]
        except ValueError as exc:
            row["kink_h5"] = None
            row["kink_h5_error"] = str(exc)
        rows.append(row)
    return rows


def _markdown(res: dict) -> str:
    lines = [
        "# Where lateness hurts most: slope by state, category, distance band",
        "",
        "Descriptive of this data. Numbers: `results/hetero.json`, built by",
        "`python -m olist.hetero build` from `slope_inputs` (contract D3 via `analysis_orders`,",
        f"{res['sample']['n']:,} orders). Method for the kink column: contract D11, same estimator",
        "as `olist.kink`.",
        "",
        f"**{res['method_note']}**",
        "",
        f"Groups with fewer than {res['sample']['min_late_n']} late orders are listed by name only",
        "(\"too few late orders\"): a slope or a kink fitted on a few dozen late orders is noise,",
        "not a finding, so none is reported.",
        "",
        f"The honest-CI bound M is computed once on the whole sample (M = {res['M_rot']['M']:.5f}),",
        "not re-fitted per group, so every group's kink column rests on the same curvature bound",
        "and the columns are directly comparable to each other.",
        "",
    ]
    titles = {"by_state": "## By customer state", "by_category": "## By main category",
              "by_distance_band": "## By distance band"}
    for key, title in titles.items():
        lines += [title, "", "| group | n | n late | OLS slope days 1-7 | OLS slope days -10-0 "
                  "| kink h=5 | honest 95% CI |", "|---|---:|---:|---:|---:|---:|:--|"]
        for row in res[key]:
            gv = row["group_value"] if row["group_value"] is not None else "(unknown)"
            if row.get("note"):
                lines.append(f"| {gv} | {row['n']:,} | {row['n_late']:,} | too few late orders | | | |")
                continue
            k = row.get("kink_h5")
            k_cell = f"{k['est']:.4f}" if k else "n/a"
            ci_cell = f"[{k['lo']:.4f}, {k['hi']:.4f}]" if k else row.get("kink_h5_error", "n/a")
            lines.append(
                f"| {gv} | {row['n']:,} | {row['n_late']:,} | "
                f"{row['ols_late_slope']['est']:.4f} | {row['ols_ontime_slope']['est']:.4f} | "
                f"{k_cell} | {ci_cell} |")
        lines.append("")
    lines += [
        "## Limits",
        "",
        "No multiple-comparison correction is attempted or implied: this is a map to be read as a",
        "whole, not a set of independent significance tests, and a single group's interval should",
        "not be read as \"significant\" in isolation.",
        "",
    ]
    return "\n".join(lines) + "\n"


def build(con=None) -> dict:
    con = con or db.connect()
    r_all, y_all = np.array(con.execute(ALL_SQL).fetchall(), dtype=float).T
    m_rot, sides = K.rot_M(r_all, y_all)

    result = {
        "sample": {
            "n": int(r_all.size),
            "source": "slope_inputs (contract D3 via analysis_orders)",
            "min_late_n": MIN_LATE_N,
            "kink_h": KINK_H,
        },
        "M_rot": {
            "M": m_rot, "left": sides[0], "right": sides[1], "window_days": K.ROT_WINDOW,
            "note": ("Computed once on the whole sample (contract D11), the same way as "
                     "olist.kink.build()'s M_rot; used for every group's h=5 kink below so "
                     "every group's honest CI rests on the same curvature bound and groups stay "
                     "comparable. Not recomputed per group."),
        },
        "method_note": ("This is a descriptive map of where the slope is steeper or flatter "
                         "across states, categories and distance bands, not a battery of "
                         "hypothesis tests: no correction for the number of groups compared is "
                         "attempted or implied, and no single group's interval should be read as "
                         "'significant' on its own."),
    }
    for name, col in DIMENSIONS.items():
        result[name] = _dimension(con, col, m_rot)

    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    (paths.RESULTS / "hetero.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (paths.RESULTS / "hetero.md").write_text(_markdown(result), encoding="utf-8")
    return result


def main(argv):
    if argv[:1] != ["build"]:
        print("usage: python -m olist.hetero build")
        return 2
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
