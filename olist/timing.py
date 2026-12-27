"""results/timing.json (survey rule, review timing, damage curve by day).

    python -m olist.timing build
"""
from __future__ import annotations

import json
import sys

from olist import db, paths

BY_DAYS_LATE_SQL = """
    select
        days_late,
        count(*) as n,
        avg(review_score) as mean_score,
        avg((review_score = 1)::int) as one_star_share,
        avg((sent_date < date(delivered_ts))::int) as sent_before_delivery_share,
        avg((answer_ts < delivered_ts)::int) as answered_before_arrival_share
    from analysis_orders
    where days_late between -3 and 10
    group by 1
    order by 1
"""


def _scalar(con, sql):
    return con.execute(sql).fetchone()[0]


def build(con=None) -> dict:
    con = con or db.connect()

    survey_rule = {
        "n": _scalar(con, "select count(*) from survey_rule"),
        "exact_share": _scalar(con, "select avg((diff_days = 0)::int) from survey_rule"),
        "within1_share": _scalar(con, "select avg((abs(diff_days) <= 1)::int) from survey_rule"),
    }

    review_timing = {
        "late_before_arrival_share": _scalar(
            con, "select avg(answered_before_arrival::int) from review_timing where is_late"),
        "ontime_before_arrival_share": _scalar(
            con, "select avg(answered_before_arrival::int) from review_timing where not is_late"),
    }

    by_days_late = [
        {
            "days_late": days_late,
            "n": n,
            "mean_score": mean_score,
            "one_star_share": one_star_share,
            "sent_before_delivery_share": sent_before_delivery_share,
            "answered_before_arrival_share": answered_before_arrival_share,
        }
        for days_late, n, mean_score, one_star_share, sent_before_delivery_share,
            answered_before_arrival_share in con.execute(BY_DAYS_LATE_SQL).fetchall()
    ]

    result = {
        "survey_rule": survey_rule,
        "review_timing": review_timing,
        "by_days_late": by_days_late,
    }

    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    (paths.RESULTS / "timing.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main(argv):
    if argv[:1] != ["build"]:
        print("usage: python -m olist.timing build")
        return 2
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
