"""results/ab_sizing.json: the sizing behind the survey-timing A/B proposal.

The proposal: the survey
goes out at min(delivered + 1, promised + 2), so an order that is still undelivered two days
after the promise is surveyed *before* the parcel arrives. The hypothesis is that holding that
survey until the parcel lands raises the score. It is a hypothesis, not a finding: this data
cannot separate "surveyed early" from "late", which is exactly why the deliverable is an
experiment proposal and not an estimate.

Everything counted here comes from DuckDB over analysis_orders (contract D3); the design
calculations come from olist.power. The eligible population is the orders the treatment would
touch: still undelivered at promise + 2 days, which in this data is days_late >= 3 (an order
delivered on day +2 is handed over before the survey rule's promise + 2 trigger fires).

    python -m olist.abplan build        # -> results/ab_sizing.json

Nothing here has been run as an experiment, and it cannot be run on this public data: the
numbers below size a test, they do not report one.
"""
from __future__ import annotations

import json
import math
import sys

from olist import db, paths, power

# Eligible = still undelivered when the survey rule (D4) would fire at promised + 2.
ELIGIBLE_PREDICATE = "days_late >= 3"

# 2016 is three sparse months and 2018's orders stop in August, so only 2017 is a full twelve
# months of orders. Every duration in this file is expressed in 2017 months for that reason.
SIZING_YEAR = "2017"
FULL_YEAR_MONTHS = 12

# Effects the proposal is sized for, in stars of mean review score.
EFFECT_SIZES_STARS = (0.2, 0.3)

# Secondary metric: absolute percentage-point falls in the 1-star share, plus one relative fall.
ONE_STAR_ABS_DROPS = (0.03, 0.05)
ONE_STAR_REL_DROPS = (0.10,)

ALPHA = 0.05
POWER = 0.80

BY_YEAR_SQL = f"""
    select
        substr(purchase_month, 1, 4) as purchase_year,
        min(purchase_month) as first_month,
        max(purchase_month) as last_month,
        count(distinct purchase_month) as n_months,
        count(*) as n_orders,
        count(*) filter (where {ELIGIBLE_PREDICATE}) as n_eligible
    from analysis_orders
    group by 1
    order by 1
"""

# One row of eligible-population statistics, over whatever window the caller filters to.
STATS_SQL = f"""
    select
        count(*) as n,
        avg(review_score) as mean_score,
        stddev_samp(review_score) as sd_score,
        avg(case when review_score = 1 then 1.0 else 0.0 end) as one_star_share,
        avg(case when answer_ts < delivered_ts then 1.0 else 0.0 end) as answered_before_arrival,
        avg(days_late) as mean_days_late
    from analysis_orders
    where {ELIGIBLE_PREDICATE} and {{window}}
"""

# The comparison the hypothesis rests on: on-time orders are surveyed after arrival already.
CONTEXT_SQL = """
    select
        count(*) filter (where days_late >= 3) as n_eligible,
        count(*) filter (where days_late between 1 and 2) as n_late_not_eligible,
        avg(case when answer_ts < delivered_ts then 1.0 else 0.0 end)
            filter (where days_late >= 3) as before_arrival_eligible,
        avg(case when answer_ts < delivered_ts then 1.0 else 0.0 end)
            filter (where days_late between 1 and 2) as before_arrival_late_not_eligible,
        avg(case when answer_ts < delivered_ts then 1.0 else 0.0 end)
            filter (where days_late <= 0) as before_arrival_on_time,
        avg(review_score) filter (where days_late >= 3) as mean_score_eligible,
        avg(review_score) filter (where days_late <= 0) as mean_score_on_time
    from analysis_orders
"""


def _stats(con, window: str) -> dict:
    row = con.execute(STATS_SQL.format(window=window)).fetchone()
    keys = ("n", "mean_score", "sd_score", "one_star_share", "answered_before_arrival",
            "mean_days_late")
    return dict(zip(keys, row))


def _months(total_orders: float, per_month: float) -> float:
    """Months of enrolment a total order count implies at the eligible arrival rate."""
    return total_orders / per_month if per_month > 0 else float("nan")


def _duration_rows(per_month: float, sd: float) -> list[dict]:
    """n per arm (and the enrolment time it implies) for each mean-score effect size."""
    rows = []
    for delta in EFFECT_SIZES_STARS:
        n = power.n_per_arm(delta, sd, alpha=ALPHA, power=POWER)
        rows.append({
            "effect_stars": delta,
            "n_per_arm": n,
            "n_total": 2 * n,
            "months_of_eligible_orders": _months(2 * n, per_month),
        })
    return rows


def _mde_rows(eligible_per_year: int, per_month: float, sd: float) -> list[dict]:
    """MDE for a 6- and a 12-month run of eligible orders split 50/50."""
    rows = []
    for months in (6, 12):
        total = eligible_per_year * months / FULL_YEAR_MONTHS
        n_arm = math.floor(total / 2)
        rows.append({
            "months": months,
            "eligible_orders": total,
            "n_per_arm": n_arm,
            "mde_stars": power.mde(n_arm, sd, alpha=ALPHA, power=POWER) if n_arm > 0 else None,
            "effects_detectable_stars": [
                d for d in EFFECT_SIZES_STARS
                if n_arm > 0 and n_arm >= power.n_per_arm(d, sd, alpha=ALPHA, power=POWER)
            ],
        })
    return rows


def _one_star_rows(p0: float, per_month: float) -> list[dict]:
    """Secondary metric: n per arm for a fall in the 1-star share, absolute and relative."""
    targets = [(f"-{d * 100:.0f} pp (absolute)", p0 - d) for d in ONE_STAR_ABS_DROPS]
    targets += [(f"-{d * 100:.0f} % (relative)", p0 * (1 - d)) for d in ONE_STAR_REL_DROPS]
    rows = []
    for label, p1 in targets:
        if not 0.0 <= p1 <= 1.0 or p1 == p0:
            rows.append({"effect": label, "p1": p1, "note": "not a reachable proportion"})
            continue
        n = power.n_per_arm_prop(p0, p1, alpha=ALPHA, power=POWER)
        rows.append({
            "effect": label,
            "p0": p0,
            "p1": p1,
            "n_per_arm": n,
            "n_total": 2 * n,
            "months_of_eligible_orders": _months(2 * n, per_month),
        })
    return rows


def build(con=None) -> dict:
    con = con or db.connect()

    by_year = [
        {"purchase_year": y, "first_month": first, "last_month": last, "n_months": n_months,
         "n_orders": n_orders, "n_eligible": n_eligible,
         "eligible_share": n_eligible / n_orders if n_orders else None,
         "full_year": n_months == FULL_YEAR_MONTHS}
        for y, first, last, n_months, n_orders, n_eligible in con.execute(BY_YEAR_SQL).fetchall()
    ]

    year_stats = _stats(con, f"substr(purchase_month, 1, 4) = '{SIZING_YEAR}'")
    all_stats = _stats(con, "true")
    eligible_per_year = year_stats["n"]
    per_month = eligible_per_year / FULL_YEAR_MONTHS
    sd = year_stats["sd_score"]

    ctx = dict(zip(
        ("n_eligible", "n_late_not_eligible", "before_arrival_eligible",
         "before_arrival_late_not_eligible", "before_arrival_on_time",
         "mean_score_eligible", "mean_score_on_time"),
        con.execute(CONTEXT_SQL).fetchone()))

    result = {
        "eligibility": {
            "definition": ("orders still undelivered when the survey rule would fire at "
                           "promised + 2 days; in this data that is days_late >= 3"),
            "predicate": ELIGIBLE_PREDICATE,
            "source_view": "analysis_orders (contract D3, 95,824 delivered reviewed orders)",
            "note": ("An order delivered on day +2 is already in the buyer's hands before the "
                     "promised + 2 trigger, so it keeps the current timing and is not eligible."),
        },
        "by_year": by_year,
        "sizing_year": {
            "year": SIZING_YEAR,
            "why": ("2017 is the only full twelve months of orders in this data (2016 is three "
                    "sparse months, 2018's orders stop in August), so the rate of eligible "
                    "orders per month and every duration below are measured on 2017 alone."),
            "months": FULL_YEAR_MONTHS,
            "eligible_orders": eligible_per_year,
            "eligible_orders_per_month": per_month,
            "mean_score": year_stats["mean_score"],
            "sd_score": sd,
            "one_star_share": year_stats["one_star_share"],
            "answered_before_arrival_share": year_stats["answered_before_arrival"],
            "mean_days_late": year_stats["mean_days_late"],
            "rate_check": {
                "eligible_per_month_by_year": {
                    r["purchase_year"]: r["n_eligible"] / r["n_months"] for r in by_year
                },
                "note": ("The partial years are shown only as a rate check. 2018's eight months "
                         "run at a higher rate than 2017's twelve, both because Olist grew and "
                         "because two of the three high-lateness months (contract D9) fall in "
                         "it, so sizing on 2017 gives the longer, more cautious duration."),
            },
        },
        "all_months": {
            "window": "every month in the data, 2016-09 to 2018-10",
            "eligible_orders": all_stats["n"],
            "mean_score": all_stats["mean_score"],
            "sd_score": all_stats["sd_score"],
            "one_star_share": all_stats["one_star_share"],
            "answered_before_arrival_share": all_stats["answered_before_arrival"],
            "note": ("Reported so the reader can see the 2017 SD is not a special year; the "
                     "sizing uses 2017 because only its enrolment rate is a full-year rate."),
        },
        "design": {
            "unit": "order",
            "alpha": ALPHA,
            "power": POWER,
            "test": "two-sided two-sample z test on means, equal arms (olist.power)",
            "allocation": "50/50",
            "sd_source": f"SD of review_score among {SIZING_YEAR} eligible orders",
            "primary_metric": "mean review score",
            "secondary_metric": "share of 1-star reviews",
        },
        "mde_by_duration": _mde_rows(eligible_per_year, per_month, sd),
        "n_per_arm_by_effect": _duration_rows(per_month, sd),
        "one_star_share_sizing": {
            "p0": year_stats["one_star_share"],
            "p0_source": f"1-star share among {SIZING_YEAR} eligible orders",
            "rows": _one_star_rows(year_stats["one_star_share"], per_month),
        },
        "context": ctx,
        "guardrails": {
            "response_rate": ("Cannot be estimated from this data: Olist's public tables hold "
                              "only surveys that were answered, so there is no denominator of "
                              "surveys sent. The experiment must log sends to measure it."),
            "time_to_response": ("Measurable in principle (sent_date to answer_ts) but the send "
                                 "date is date-only here, so this data gives it to the day at "
                                 "best. The experiment should log send timestamps."),
        },
        "limits": [
            "Not run. This is a proposal; nothing here reports an experimental result.",
            ("The eligible counts are 2016-2018 Olist volumes. A live test would re-derive the "
             "enrolment rate on current volume before committing to a duration."),
            ("Review scores are integers 1-5, so the mean-difference calculation is a normal "
             "approximation; the 1-star-share row is the proportion version of the same test."),
            ("Treating each order as an independent unit ignores repeat customers and sellers; "
             "repeat customers are about 3 % of this data, so the effect on the variance is "
             "small, but a live test should cluster or randomise at the customer level."),
        ],
    }

    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    (paths.RESULTS / "ab_sizing.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main(argv):
    if argv[:1] != ["build"]:
        print("usage: python -m olist.abplan build")
        return 2
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
