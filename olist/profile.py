"""Data profile: results/data_profile.md, built from SQL over the views.

    python -m olist.profile build
"""
from __future__ import annotations

import sys

from olist import db, paths

RAW_TABLES = ["raw_orders", "raw_items", "raw_reviews", "raw_customers", "raw_sellers",
              "raw_products", "raw_geolocation", "raw_category_translation"]

ORDER_TS_COLS = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
                 "order_delivered_customer_date", "order_estimated_delivery_date"]


def _rows(con, sql):
    return con.execute(sql).fetchall()


def _scalar(con, sql):
    return con.execute(sql).fetchone()[0]


def _licence_attribution() -> str:
    text = (paths.REFERENCE / "licence.md").read_text(encoding="utf-8")
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("`Data:"):
            return s.strip("`")
    return ""


def build(con=None) -> str:
    con = con or db.connect()
    lines = [
        "# Data profile (built from SQL over the views)",
        "",
        "## Row counts",
        "",
        "| table/view | rows |",
        "|---|---|",
    ]
    for t in RAW_TABLES:
        lines.append(f"| {t} | {_scalar(con, f'select count(*) from {t}')} |")
    for v in db.views(con):
        lines.append(f"| {v} | {_scalar(con, f'select count(*) from {v}')} |")
    lines.append("")

    lines += ["## order_status counts (order_fact)", "", "| order_status | n |", "|---|---|"]
    for status, n in _rows(con, "select order_status, count(*) from order_fact group by 1 order by 2 desc"):
        lines.append(f"| {status} | {n} |")
    lines.append("")

    n_analysis = _scalar(con, "select count(*) from analysis_orders")
    late_share = _scalar(con, "select avg(is_late::int) from analysis_orders")
    lines += [
        "## Analysis sample (analysis_orders, D3)",
        "",
        f"- n = {n_analysis}",
        f"- late share = {late_share:.4f}",
        "",
    ]

    n_review_rows = _scalar(con, "select count(*) from raw_reviews")
    n_review_orders = _scalar(con, "select count(distinct order_id) from raw_reviews")
    n_dup_review_id = _scalar(
        con, "select count(*) from (select review_id from raw_reviews group by 1 having count(*) > 1)")
    lines += [
        "## Reviews",
        "",
        f"- review rows: {n_review_rows}",
        f"- distinct orders reviewed: {n_review_orders}",
        f"- review_id values used more than once: {n_dup_review_id}",
        "",
    ]

    lines += ["## Missing timestamps per column", "", "| column | n missing |", "|---|---|"]
    for col in ORDER_TS_COLS:
        lines.append(f"| raw_orders.{col} | {_scalar(con, f'select count(*) from raw_orders where {col} is null')} |")
    lines.append(f"| raw_items.shipping_limit_date | "
                 f"{_scalar(con, 'select count(*) from raw_items where shipping_limit_date is null')} |")
    lines.append(f"| raw_reviews.review_creation_date | "
                 f"{_scalar(con, 'select count(*) from raw_reviews where review_creation_date is null')} |")
    lines.append(f"| raw_reviews.review_answer_timestamp | "
                 f"{_scalar(con, 'select count(*) from raw_reviews where review_answer_timestamp is null')} |")
    lines.append("")

    month_rows = _rows(con, "select strftime(purchase_ts, '%Y-%m') as month, count(*) as n "
                             "from order_fact group by 1 order by 1")
    lines += ["## Purchase months covered (order_fact)", "", "| month | n |", "|---|---|"]
    for month, n in month_rows:
        lines.append(f"| {month} | {n} |")
    lines.append("")
    sparse_2016 = [m for m, n in month_rows if m.startswith("2016")]
    tail_2018 = [m for m, n in month_rows if m >= "2018-09"]
    lines += [
        f"- sparse 2016 months (few orders, early pilot): {sparse_2016}",
        f"- 2018-09+ tail (data collection window ends): {tail_2018}",
        "",
    ]

    lines += ["## Licence", "", _licence_attribution(), ""]

    lines += [
        "## Dictionary semantics we rely on",
        "",
        "(checked against the Kaggle data dictionary on 2026-12-26; see `results/headline.md`)",
        "",
        "- `sent_date` (review_one, from `review_creation_date`): the date the satisfaction survey "
        "was **sent** to the buyer, not when the buyer wrote the review.",
        "- `answer_ts` (review_one, from `review_answer_timestamp`): when the buyer **answered** the "
        "survey, i.e. when the review was written.",
        "- `shipping_limit_ts` (order_fact, from `shipping_limit_date`): the **seller's deadline** to "
        "hand the order to the carrier, not a delivery promise shown to the buyer.",
        "",
    ]

    text = "\n".join(lines) + "\n"
    paths.RESULTS.mkdir(parents=True, exist_ok=True)
    (paths.RESULTS / "data_profile.md").write_text(text, encoding="utf-8")
    return text


def main(argv):
    if argv[:1] != ["build"]:
        print("usage: python -m olist.profile build")
        return 2
    build()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
