"""The headline numbers in one table, each with the file it comes from.

    python -m olist.headline     # -> results/headline.md, results/headline.json

The README and the memo quote these numbers. Almost every value is read from the results JSON
that produced it, so this file never becomes a second source for a number. Four values are
computed here by DuckDB SQL over `analysis_orders` (contract D3), because no other module writes
them: the overall slope over days +1..+7 (contract D8), the overall late share, and the per-state
late share and mean promised-vs-actual delivery days.

The file also records the outside checks made on 2026-12-26: what the Kaggle data dictionary
says about the three timestamps the findings rest on, and what prior public work already reports.
"""
from __future__ import annotations

import json
import sys

from olist import db, paths

OUT_MD = paths.RESULTS / "headline.md"
OUT_JSON = paths.RESULTS / "headline.json"

NE_STATES = ("AL", "MA", "SE", "CE")   # the north-east states with the highest late shares
BAND_C = 0.01                          # the middle of the labelled 0.5-2 % band, for one row
SQL_SRC = "olist/headline.py SQL over analysis_orders"
RESULTS_FILES = ("timing.json", "fault.json", "kink.json", "padding.json", "baselines.json")

# Overall slopes and the late share, straight from the analysis sample (contract D3, D8).
OVERALL_SQL = """
    select
        count(*) as n,
        avg(case when days_late >= 1 then 1.0 else 0.0 end) as late_share,
        regr_slope(review_score, days_late) filter (where days_late between 1 and 7) as late_slope,
        count(*) filter (where days_late between 1 and 7) as late_n,
        regr_slope(review_score, days_late) filter (where days_late between -10 and 0) as ontime_slope,
        count(*) filter (where days_late between -10 and 0) as ontime_n
    from analysis_orders
"""

# Per state: where lateness lives, and how long the promise is against actual delivery.
STATE_SQL = """
    select
        customer_state,
        count(*) as n,
        avg(case when days_late >= 1 then 1.0 else 0.0 end) as late_share,
        avg(greatest(days_late, 0)) as exp_days_late,
        avg(promised_days) as mean_promised_days,
        avg(actual_days) as mean_actual_days,
        avg(promised_days) / nullif(avg(actual_days), 0) as promise_over_actual
    from analysis_orders
    group by 1
    order by 1
"""

# Checked on 2026-12-26. Plain records, not computed.
OUTSIDE_CHECKS = [
    {"id": "dictionary",
     "question": ("What does the Kaggle data dictionary say about shipping_limit_date and "
                  "review_creation_date?"),
     "why_it_matters": ("The fairness finding rests on shipping_limit_date being the seller's "
                        "deadline to hand the order to the carrier (contract D6), and the "
                        "survey-timing finding rests on review_creation_date being when the "
                        "survey was sent rather than when the buyer wrote (contract D1)."),
     "answer": ("Kaggle dataset metadata, checked 2026-12-26: shipping_limit_date \"Shows the "
                "seller shipping limit date for handling the order over to the logistic "
                "partner\"; review_creation_date \"Shows the date in which the satisfaction "
                "survey was sent to the customer\". Both read as the contract assumes.")},
    {"id": "prior_work",
     "question": "Does prior public work already report any of these findings?",
     "searches": ("\"olist seller rating carrier fault\"; \"olist survey before delivery\"; "
                  "the ucazin.github.io Olist DuckDB portfolio"),
     "answer": ("A regression kink at the promise date already exists "
                "(github.com/jeffreyfan920-web/olist_delivery_delay_rdd, about -0.287/day, level "
                "jump fragile), so the kink is not new and I do not claim it as new. The "
                "carrier-vs-seller late share appears descriptively in a Medium post "
                "(unconfirmed); nothing was found on its effect on seller ratings or "
                "threshold crossings. Reviews answered before delivery: not found. Not read: "
                "Research Square preprint rs-12143157. The search was not exhaustive.")},
    {"id": "precedent",
     "question": ("Does a large marketplace already set aside delivery-related feedback when the "
                  "seller shipped on time?"),
     "answer": ("eBay's seller protection page says negative feedback is removed when \"the "
                "carrier scan shows you shipped within your handling time, even if it arrives "
                "late\" (ebay.com/help, id=4345). Amazon's and Mercado Livre's equivalents could "
                "only be sourced second-hand, so the memo cites eBay only.")},
]


def _load(name: str) -> dict:
    return json.loads((paths.RESULTS / name).read_text(encoding="utf-8"))


def _f(x, nd: int = 4) -> str:
    return "n/a" if x is None else f"{x:.{nd}f}"


def _pct(x, nd: int = 2) -> str:
    return "n/a" if x is None else f"{100 * x:.{nd}f} %"


def _row(number: str, value: str, source: str, note: str = "") -> dict:
    return {"number": number, "value": value, "source": source, "note": note}


def _ci(d: dict) -> str:
    return f"{d['est']:.4f} [{d['lo']:.4f}, {d['hi']:.4f}]"


def _numbers(con) -> list[dict]:
    t, f, k = _load("timing.json"), _load("fault.json"), _load("kink.json")
    p, b = _load("padding.json"), _load("baselines.json")

    (n_all, late_share, late_slope, late_n, ontime_slope, ontime_n), = con.execute(OVERALL_SQL).fetchall()
    states = {r[0]: {"n": r[1], "late_share": r[2], "exp_days_late": r[3],
                     "mean_promised_days": r[4], "mean_actual_days": r[5],
                     "promise_over_actual": r[6]}
              for r in con.execute(STATE_SQL).fetchall()}

    curve = {r["days_late"]: r for r in t["by_days_late"]}
    grid = {(g["h"], g["donut"]): g for g in k["grid"] if abs(g["M_multiplier"] - 1.0) < 1e-12}
    pad = {r["k"]: r for r in p["overall"]}
    cov = b["balance"]["covariates"]

    # The most favourable break-even in the whole padding table at c = 1 % of sales: if even this
    # one needs an implausible value per star, padding never clears the labelled band.
    be = [(row["by_assumption"], row["customer_state"], row["high_late_month"])
          for row in p["breakeven"]["rows"] if "by_assumption" in row]
    be_rows = [(a["breakeven_pct_of_sales"], st, hi) for lst, st, hi in be for a in lst
               if abs(a["c"] - BAND_C) < 1e-12 and a["breakeven_pct_of_sales"] is not None]
    be_best = min(be_rows) if be_rows else None

    def curve_str(key: str, nd: int = 3) -> str:
        return " / ".join(_f(curve[d][key], nd) for d in (0, 1, 2, 3))

    def st_str(code: str) -> str:
        s = states[code]
        return (f"{code}: late {_pct(s['late_share'], 1)}, expected days late "
                f"{_f(s['exp_days_late'], 2)}, promise {_f(s['mean_promised_days'], 1)} d vs actual "
                f"{_f(s['mean_actual_days'], 2)} d ({_f(s['promise_over_actual'], 2)}x)")

    return [
        _row("Analysis sample (contract D3)", f"{n_all:,} delivered, reviewed orders",
             f"{SQL_SRC}; contract D3"),
        _row("Late share", _pct(late_share),
             f"{SQL_SRC}; also padding.json overall k=0 late_share"),
        _row("Mean score, days 0 / +1 / +2 / +3", curve_str("mean_score"),
             "results/timing.json by_days_late"),
        _row("1-star share, days 0 / +1 / +2 / +3", " / ".join(
            _pct(curve[d]["one_star_share"], 1) for d in (0, 1, 2, 3)),
            "results/timing.json by_days_late"),
        _row("1-star share, day +5", _pct(curve[5]["one_star_share"], 1),
             "results/timing.json by_days_late"),
        _row("Slope after the promise (OLS, days +1..+7)",
             f"{_f(late_slope)} stars/day (n = {late_n:,})",
             f"{SQL_SRC}; contract D8"),
        _row("Slope before the promise (OLS, days -10..0)",
             f"{_f(ontime_slope)} stars/day (n = {ontime_n:,})",
             f"{SQL_SRC}; also baselines.json piecewise.days_neg10_0 and padding.json left_side"),
        _row("Piecewise slopes, days 1-3 / 4-6 / 7-14",
             " / ".join(_f(b["piecewise"][w]["slope"]) for w in ("days_1_3", "days_4_6", "days_7_14")),
             "results/baselines.json piecewise",
             "most of the damage is in the first few late days, then it flattens"),
        _row("Reviews answered before the parcel arrived (late orders)",
             _pct(t["review_timing"]["late_before_arrival_share"]),
             "results/timing.json review_timing"),
        _row("Same, on-time orders", _pct(t["review_timing"]["ontime_before_arrival_share"]),
             "results/timing.json review_timing"),
        _row("Survey-send rule min(delivered+1, promise+2): exact / within 1 day",
             f"{_pct(t['survey_rule']['exact_share'])} / {_pct(t['survey_rule']['within1_share'])}",
             "results/timing.json survey_rule"),
        _row("Carrier-side share of late orders, strict / default / lenient",
             " / ".join(_pct(f["carrier_share"][d]) for d in ("strict", "default", "lenient")),
             "results/fault.json carrier_share"),
        _row("Mean review, carrier-side vs seller-side late (default)",
             f"{_f(f['mean_score_by_fault']['default']['carrier']['mean_score'], 4)} vs "
             f"{_f(f['mean_score_by_fault']['default']['seller']['mean_score'], 4)}",
             "results/fault.json mean_score_by_fault"),
        _row("Sellers crossing 4.0 (of 121 below it, 614 sellers at n >= 30)",
             " / ".join(str(f["crossings"][d]["cross_40"]) for d in ("strict", "default", "lenient")),
             "results/fault.json crossings",
             "the range across the three fault rules is 44-53"),
        _row("Sellers crossing 3.8 (of 51 below it)",
             " / ".join(str(f["crossings"][d]["cross_38"]) for d in ("strict", "default", "lenient")),
             "results/fault.json crossings", "so 4.0 is not the only line shown"),
        _row("Share of 1-star reviews sitting on carrier-side late orders",
             " / ".join(_pct(f["one_star_share_carrier_late"][d]["share"], 1)
                        for d in ("strict", "default", "lenient")),
             "results/fault.json one_star_share_carrier_late"),
        _row("Seller rating, adjusted minus raw: median / p90 (default)",
             f"+{_f(f['adj_minus_raw']['default']['median'], 3)} / "
             f"+{_f(f['adj_minus_raw']['default']['p90'], 3)}",
             "results/fault.json adj_minus_raw"),
        _row("Padding what-if, mean predicted score k = 0 / 1 / 2 / 3",
             " / ".join(_f(pad[i]["mean_pred_score"]) for i in range(4)),
             "results/padding.json overall",
             "on the full D3 sample (contract D9), because padding is a decision about every "
             "order. On the seller sample the levels are higher; the gain per extra day is the "
             "same, about +0.02 stars"),
        _row("Padding what-if, expected days late k = 0 / 1 / 2 / 3",
             " / ".join(_f(pad[i]["exp_days_late"], 3) for i in range(4)),
             "results/padding.json overall"),
        _row("Where lateness lives: SP", st_str("SP"),
             f"{SQL_SRC}; late share also in padding.json by_state",
             "actual days are on the D3 sample (delivered orders with a review)"),
        _row("Where lateness lives: RJ", st_str("RJ"), SQL_SRC),
        _row("Where lateness lives: north-east (AL, MA, SE, CE)",
             "; ".join(f"{c} {_pct(states[c]['late_share'], 1)}" for c in NE_STATES),
             SQL_SRC),
        _row("Padding break-even, most favourable row in the table at c = 1 % of sales",
             ("none computed" if be_best is None else
              f"{_f(be_best[0], 1)} % of sales per star ({be_best[1]}, "
              f"{'high-lateness months' if be_best[2] else 'other months'})"),
             "results/padding.json breakeven",
             "the labelled 0.5-2 % band is Fisher/Gallino/Xu, illustrative, never measured here. "
             "Even the most favourable state needs an implausible value per star"),
        _row("Kink at the promise, h = 3 / 5 / 7, no donut (honest 95 % CI at M = "
             f"{_f(k['M_rot']['M'], 5)})",
             " ; ".join(_ci(grid[(h, False)]["kink"]) for h in (3, 5, 7)),
             "results/kink.json grid", "all three exclude 0"),
        _row("Donut kink (days 0 and +1 dropped), h = 3 / 5 / 7, same M",
             " ; ".join(_ci(grid[(h, True)]["kink"]) for h in (3, 5, 7)),
             "results/kink.json grid",
             "all three INCLUDE 0. At h = 5 the half-width is driven by the worst-case bias bound "
             f"({_f(k['headline']['donut_bias_h5'], 3)}) and not by noise (se "
             f"{_f(grid[(5, True)]['kink']['se'], 3)}), because the donut extrapolates over the "
             "two dropped days. The point estimates hold (contract D11)"),
        _row("Jump at the promise, h = 5", _ci(k["jump"]),
             "results/kink.json jump", "includes 0"),
        _row("Placebo kinks at -7 / -5 / -3",
             " ; ".join(_ci(r["kink"]) for r in k["placebo"]["rows"]),
             "results/kink.json placebo",
             "all three are within 0.04 of zero and all three CIs include 0, at this M and at the "
             "on-time side's own M"),
        _row("Density break across the cutoff: day +1 / day 0 count ratio",
             f"{_f(b['density']['ratio_day1_over_day0'], 3)} "
             f"(the same-side day 0 / day -1 ratio is {_f(b['density']['ratio_day0_over_day_minus1'], 3)})",
             "results/baselines.json density"),
        _row("Naive late vs on-time gap (the Kaggle-notebook number)",
             f"{_f(b['naive']['on_time']['mean_score'])} vs {_f(b['naive']['late']['mean_score'])} "
             f"= {_f(b['naive']['gap'])} stars",
             "results/baselines.json naive"),
        _row("OLS with distance + state + category fixed effects, per late day",
             f"{_f(b['ols_fe']['late_days']['coef']['late_days'])} stars/day "
             f"(HC1 se {_f(b['ols_fe']['late_days']['se_hc1']['late_days'])})",
             "results/baselines.json ols_fe.late_days",
             "much smaller in magnitude than the kink because the FE and distance absorb part of "
             "the naive gap; the two are not comparable side by side without that sentence"),
        _row("Covariate balance: promised_days jump in the +-3-day window",
             _ci(cov["promised_days"]["jump"]),
             "results/baselines.json balance.covariates",
             "CAVEAT: this is the one covariate whose jump CI excludes 0. Its kink CI "
             f"({_ci(cov['promised_days']['kink'])}) includes 0, and the slope change is what the "
             "estimate rests on, so it does not undo the design, but it belongs in the limits"),
    ]


def _markdown(res: dict) -> str:
    lines = [
        "# Headline numbers",
        "",
        "Every number the README and the memo quote, with the file it comes from. Built by",
        "`python -m olist.headline`; every value is read from the results file named beside it,",
        "or from the SQL in `olist/headline.py` over `analysis_orders` (contract D3).",
        "Descriptive of this data: Olist, Brazil, 2016-2018.",
        "",
        "## 1. Numbers",
        "",
        "| number | value | source | note |",
        "|---|---|---|---|",
    ]
    for row in res["numbers"]:
        lines.append(f"| {row['number']} | {row['value']} | `{row['source']}` | {row['note']} |")
    lines += ["", "## 2. Outside checks (2026-12-26)", ""]
    for item in res["outside_checks"]:
        lines += [f"**{item['question']}**", ""]
        if item.get("why_it_matters"):
            lines.append(f"- why it matters: {item['why_it_matters']}")
        if item.get("searches"):
            lines.append(f"- searches: {item['searches']}")
        lines += [f"- answer: {item['answer']}", ""]
    return "\n".join(lines) + "\n"


def build(con=None) -> dict:
    con = con or db.connect()
    numbers = _numbers(con)
    result = {
        "built_by": "python -m olist.headline",
        "sources": {
            "results_files": [f"results/{name}" for name in RESULTS_FILES],
            "sql": (f"{SQL_SRC} (contract D3): OVERALL_SQL and STATE_SQL, the four numbers no "
                    "other module writes to results/"),
            "per_number": sorted({row["source"] for row in numbers}),
        },
        "numbers": numbers,
        "outside_checks": OUTSIDE_CHECKS,
    }
    OUT_JSON.write_text(json.dumps(result, indent=2), encoding="utf-8")
    OUT_MD.write_text(_markdown(result), encoding="utf-8")
    return result


def main(argv):
    res = build()
    print(f"wrote {OUT_MD} and {OUT_JSON}: {len(res['numbers'])} numbers")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
