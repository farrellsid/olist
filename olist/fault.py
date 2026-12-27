"""results/fault.json and results/fault.md (whose fault a late delivery was, and
what the seller ratings look like once the carrier-side late orders are set aside).

Contract D6 (late_fault) and D7 (seller_rating_recompute). Descriptive, not causal.

    python -m olist.fault build
"""
from __future__ import annotations

import json
import sys

from olist import db, paths

DEFS = ("strict", "default", "lenient")

# D7's per-seller aggregation with the n threshold as a parameter. At n_min = 30 this is exactly
# sql/31_seller_rating_recompute.sql (tests/unit/test_seller_recompute_threshold.py checks that
# the two agree); the other thresholds are the sensitivity rows (report, do not pick).
SELLER_AGG_SQL = """
    select
        a.seller_id,
        count(*) as n,
        avg(a.review_score) as raw_mean,
        avg(a.review_score) filter (where f.fault_strict is distinct from 'carrier') as adj_strict,
        avg(a.review_score) filter (where f.fault_default is distinct from 'carrier') as adj_default,
        avg(a.review_score) filter (where f.fault_lenient is distinct from 'carrier') as adj_lenient
    from analysis_orders a
    left join late_fault f using (order_id)
    where a.n_sellers = 1 and a.carrier_ts is not null
    group by a.seller_id
    having count(*) >= {n_min}
"""

# Share of the D7 sample's 1-star reviews that sit on a carrier-side late order. The sample is
# every single-seller order with a handover timestamp, not only the n >= 30 sellers, so the
# denominator is "all 1-star reviews a seller rating could be built from".
ONE_STAR_SQL = """
    select
        count(*) as n_one_star,
        sum(case when f.fault_{d} = 'carrier' then 1 else 0 end) as n_carrier_late,
        sum(case when f.fault_{d} = 'carrier' then 1 else 0 end)::double / count(*) as share
    from analysis_orders a
    left join late_fault f using (order_id)
    where a.review_score = 1 and a.n_sellers = 1 and a.carrier_ts is not null
"""

HISTOGRAM_SQL = """
    with b as (select i as bin10 from range(10, 51) t(i)),
         r as (select floor(raw_mean * 10)::int as bin10, count(*) as n
               from seller_rating_recompute group by 1),
         a as (select floor(adj_default * 10)::int as bin10, count(*) as n
               from seller_rating_recompute where adj_default is not null group by 1)
    select b.bin10 / 10.0 as bin, coalesce(r.n, 0) as raw_n, coalesce(a.n, 0) as adj_n
    from b left join r using (bin10) left join a using (bin10)
    order by 1
"""

GUARDRAIL_NOTE = (
    "Counter-risk if a marketplace acts on this: the handover timestamp is the thing that decides "
    "fault, so a seller that can write its own handover scan can move its own rating. Guardrail: "
    "only a carrier-scanned handover counts; a seller-entered or missing scan is treated as "
    "seller-side (in this data 1 late order has no handover timestamp at all and is left out "
    "entirely). This is also why the three definitions are reported together: the 1-day grace is "
    "the only parameter, and the crossings move 44 -> 48 -> 53 across it."
)


def _scalar(con, sql):
    return con.execute(sql).fetchone()[0]


def _crossings(con, rel: str) -> dict:
    """Threshold crossings at 4.0 and 3.8 for one per-seller relation (view or subquery)."""
    out = {
        "n_sellers": _scalar(con, f"select count(*) from {rel}"),
        "below_40": _scalar(con, f"select count(*) from {rel} where raw_mean < 4.0"),
        "below_38": _scalar(con, f"select count(*) from {rel} where raw_mean < 3.8"),
    }
    for d in DEFS:
        out[d] = {
            "cross_40": _scalar(
                con, f"select count(*) from {rel} where raw_mean < 4.0 and adj_{d} >= 4.0"),
            "cross_38": _scalar(
                con, f"select count(*) from {rel} where raw_mean < 3.8 and adj_{d} >= 3.8"),
        }
    return out


def build(con=None) -> dict:
    con = con or db.connect()

    sample = {
        "late_fault_n": _scalar(con, "select count(*) from late_fault"),
        "late_orders_all": _scalar(
            con, "select count(*) from analysis_orders where days_late >= 1"),
        "late_orders_no_handover": _scalar(
            con, "select count(*) from analysis_orders where days_late >= 1 and carrier_ts is null"),
        "seller_sample_orders": _scalar(
            con, "select count(*) from analysis_orders where n_sellers = 1 and carrier_ts is not null"),
        "n_sellers_n30": _scalar(con, "select count(*) from seller_rating_recompute"),
        "n_min": 30,
        # the naive late vs on-time gap, for scale against the carrier-side / seller-side means
        "mean_score_not_late": _scalar(
            con, "select avg(review_score) from analysis_orders where not is_late"),
        "mean_score_late": _scalar(
            con, "select avg(review_score) from analysis_orders where is_late"),
    }

    carrier_share = {
        d: _scalar(con, f"select avg((fault_{d} = 'carrier')::int) from late_fault") for d in DEFS
    }

    mean_score_by_fault = {}
    for d in DEFS:
        rows = con.execute(
            f"select fault_{d}, count(*), avg(review_score) from late_fault group by 1").fetchall()
        mean_score_by_fault[d] = {
            side: {"n": n, "mean_score": mean} for side, n, mean in rows
        }

    crossings = _crossings(con, "seller_rating_recompute")

    one_star_share_carrier_late = {}
    for d in DEFS:
        n_one_star, n_carrier_late, share = con.execute(ONE_STAR_SQL.format(d=d)).fetchone()
        one_star_share_carrier_late[d] = {
            "n_one_star": n_one_star, "n_carrier_late": n_carrier_late, "share": share,
        }

    adj_minus_raw = {}
    for d in DEFS:
        median, p90, mean = con.execute(
            f"""select median(adj_{d} - raw_mean),
                       quantile_cont(adj_{d} - raw_mean, 0.9),
                       avg(adj_{d} - raw_mean)
                from seller_rating_recompute""").fetchone()
        adj_minus_raw[d] = {"median": median, "p90": p90, "mean": mean}

    histogram = {
        "bin_width": 0.1,
        "n_min": 30,
        "note": "seller counts per 0.1-star bin; bin b holds raw_mean (or adj_default) in [b, b+0.1)",
        "bins": [
            {"bin": bin_, "raw_mean": raw_n, "adj_default": adj_n}
            for bin_, raw_n, adj_n in con.execute(HISTOGRAM_SQL).fetchall()
        ],
        "adj_default_missing": _scalar(
            con, "select count(*) from seller_rating_recompute where adj_default is null"),
    }

    sensitivity_n_threshold = {
        str(n_min): _crossings(con, f"({SELLER_AGG_SQL.format(n_min=n_min)})")
        for n_min in (20, 30, 50)
    }

    result = {
        "sample": sample,
        "carrier_share": carrier_share,
        "mean_score_by_fault": mean_score_by_fault,
        "crossings": crossings,
        "one_star_share_carrier_late": one_star_share_carrier_late,
        "adj_minus_raw": adj_minus_raw,
        "histogram": histogram,
        "sensitivity_n_threshold": sensitivity_n_threshold,
        "guardrail_note": GUARDRAIL_NOTE,
    }

    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    (paths.RESULTS / "fault.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    (paths.RESULTS / "fault.md").write_text(markdown(result), encoding="utf-8")
    return result


def _pct(x):
    return f"{100 * x:.1f} %"


def markdown(r: dict) -> str:
    """results/fault.md: the same numbers as a plain table, with short prose."""
    s, cs, ms = r["sample"], r["carrier_share"], r["mean_score_by_fault"]
    cr, os_, am = r["crossings"], r["one_star_share_carrier_late"], r["adj_minus_raw"]
    sens = r["sensitivity_n_threshold"]
    nh = s["late_orders_no_handover"]
    nh_clause = (f"the remaining {nh:,} order has no handover timestamp and is left out"
                 if nh == 1 else
                 f"the remaining {nh:,} orders have no handover timestamp and are left out")

    lines = [
        "# Whose fault was the delay, and what the seller ratings look like without it",
        "",
        "Source: `results/fault.json`, built by `python -m olist.fault build` from "
        "`sql/30_late_fault.sql` and `sql/31_seller_rating_recompute.sql` "
        "(definitions D6 and D7 in `reference/contract.md`).",
        "",
        "## What this is",
        "",
        f"Of the {s['late_orders_all']:,} late orders in the analysis sample, "
        f"{s['late_fault_n']:,} have a carrier handover timestamp and can be split by whose "
        f"deadline was missed; {nh_clause} rather than given a fault with no evidence. A late "
        "order is **carrier-side** when the seller handed the parcel to the carrier by its own "
        "deadline (the order's latest `shipping_limit_date`) and the rest of the delay happened "
        "after that, and **seller-side** when it did not. The three definitions differ only in a "
        "one-day grace around the deadline.",
        "",
        "This is descriptive. It says who was late against the deadline recorded in this data, "
        "not who caused the delay, and the handover timestamp is the only evidence behind it.",
        "",
        "## Carrier-side share, and the review either way",
        "",
        "| Definition | Handover rule | Carrier-side share | Mean review, carrier-side | "
        "Mean review, seller-side |",
        "|---|---|---|---|---|",
    ]
    rules = {
        "strict": "handover at least a day before the deadline",
        "default": "handover by the deadline",
        "lenient": "handover up to a day after the deadline",
    }
    for d in DEFS:
        c, se = ms[d].get("carrier", {}), ms[d].get("seller", {})
        lines.append(
            f"| {d} | {rules[d]} | {_pct(cs[d])} ({c.get('n', 0):,} orders) | "
            f"{c.get('mean_score', float('nan')):.3f} | {se.get('mean_score', float('nan')):.3f} |")

    lines += [
        "",
        f"The two means are the point. Under the default definition they are the same to within "
        f"{abs(ms['default']['carrier']['mean_score'] - ms['default']['seller']['mean_score']):.3f} "
        f"stars ({ms['default']['carrier']['mean_score']:.3f} against "
        f"{ms['default']['seller']['mean_score']:.3f}); under the other two the gap is at most "
        f"{max(abs(ms[d]['carrier']['mean_score'] - ms[d]['seller']['mean_score']) for d in DEFS):.2f} "
        "stars, and it does not run the way a buyer who knew whose fault it was would make it run. "
        f"Compare that with the gap between on-time and late orders overall: "
        f"{s['mean_score_not_late']:.2f} against {s['mean_score_late']:.2f} stars "
        "(`results/fault.json`, `sample`). In this data the review does not distinguish whose deadline "
        "was missed, so the rating a buyer sees carries the carrier's delay as if it were the "
        "seller's.",
        "",
        "## Seller ratings recomputed",
        "",
        f"Sample: {s['seller_sample_orders']:,} single-seller orders with a handover timestamp; "
        f"{s['n_sellers_n30']:,} sellers have at least {s['n_min']} of them. `raw_mean` is the "
        "mean review score as it stands; `adj_<definition>` drops that seller's carrier-side "
        "late orders and keeps everything else.",
        "",
        "| Definition | Sellers below 4.0 | Reach 4.0 | Sellers below 3.8 | Reach 3.8 | "
        "Median adj − raw | p90 adj − raw | Share of 1-star reviews on carrier-side late orders |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for d in DEFS:
        lines.append(
            f"| {d} | {cr['below_40']} | {cr[d]['cross_40']} | {cr['below_38']} | "
            f"{cr[d]['cross_38']} | +{am[d]['median']:.3f} | +{am[d]['p90']:.3f} | "
            f"{_pct(os_[d]['share'])} ({os_[d]['n_carrier_late']:,} of "
            f"{os_[d]['n_one_star']:,}) |")

    lines += [
        "",
        f"Under the default definition {cr['default']['cross_40']} of the {cr['below_40']} "
        f"sellers below 4.0 reach 4.0 or above, and {cr['default']['cross_38']} of the "
        f"{cr['below_38']} below 3.8 reach 3.8. The range across the three definitions is "
        f"{cr['strict']['cross_40']}-{cr['lenient']['cross_40']} at 4.0 and "
        f"{cr['strict']['cross_38']}-{cr['lenient']['cross_38']} at 3.8. Most sellers barely "
        f"move: the median seller gains +{am['default']['median']:.2f} stars and the 90th "
        f"percentile +{am['default']['p90']:.2f}.",
        "",
        "## Sensitivity: the minimum-reviews threshold",
        "",
        "D7 fixes the threshold at 30 reviews. At 20 and 50 the counts below are reported, not "
        "picked: a lower threshold adds small sellers whose mean moves on a few reviews, a higher "
        "one keeps only well-measured sellers.",
        "",
        "| Minimum reviews | Sellers | Below 4.0 | Reach 4.0 (strict / default / lenient) | "
        "Below 3.8 | Reach 3.8 (strict / default / lenient) |",
        "|---|---|---|---|---|---|",
    ]
    for n_min in ("20", "30", "50"):
        x = sens[n_min]
        star = " (D7)" if n_min == "30" else ""
        lines.append(
            f"| {n_min}{star} | {x['n_sellers']} | {x['below_40']} | "
            f"{x['strict']['cross_40']} / {x['default']['cross_40']} / {x['lenient']['cross_40']} | "
            f"{x['below_38']} | "
            f"{x['strict']['cross_38']} / {x['default']['cross_38']} / {x['lenient']['cross_38']} |")

    lines += [
        "",
        "## Guardrail for the memo",
        "",
        r["guardrail_note"],
        "",
        "## Limits",
        "",
        "- Descriptive. Nothing here estimates what a delay does to a review; it only re-counts "
        "the reviews a seller is charged for.",
        "- `shipping_limit_date` is read as the seller's handover deadline. That reading is the "
        "whole fairness argument; it matches the Kaggle data dictionary's wording (checked "
        "2026-12-26, `results/headline.md`).",
        "- Multi-seller orders (about 1.3 % of orders) are out of the seller recompute by "
        "definition, and orders with no handover timestamp are out of the fault split.",
        "- A rating a marketplace actually shows may already be adjusted; the claim here is about "
        "a raw mean of review scores.",
        "",
        "Histogram of seller counts per 0.1-star bin, raw and adjusted, is in "
        "`results/fault.json` under `histogram` (for the demo's on/off toggle).",
        "",
    ]
    return "\n".join(lines)


def main(argv):
    if argv[:1] != ["build"]:
        print("usage: python -m olist.fault build")
        return 2
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
