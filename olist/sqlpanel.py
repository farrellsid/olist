"""The in-browser SQL panel's data.

build() writes:
  - demo/data/panel_queries.json  5-8 queries (id, title, sql, expected) that recompute one
    card number each straight from demo/data/orders.parquet (registered as a table named
    `orders`, exactly as demo/js/sqlpanel.js does).
    "expected" is whatever Python DuckDB returns for that SQL against the shipped parquet file,
    so the browser's in-page fallback (when DuckDB-WASM cannot load) always shows a real,
    reproducible result, not a hand-typed number that could drift from the data.
  - demo/data/panel_queries.js    the same list as `window.PANEL_QUERIES = [...];`, so the page
    can read it via a classic <script src> at load time (same reasoning as export.py's
    cards.js: fetch() of a local file and cross-file ES module imports are both blocked under
    file://, but a plain script-tag global assignment is not). This is small (five short
    queries and their result rows), unlike the DuckDB-WASM engine itself, so shipping it on
    page load does not conflict with the rule that nothing heavy loads before the click.

check() rebuilds the same list from the same parquet file and passes only if it is
byte-for-byte equal (as parsed JSON) to what is on disk, same replay pattern as export.check().

    python -m olist.sqlpanel build
    python -m olist.sqlpanel check
"""
from __future__ import annotations

import json
import sys

import duckdb

from olist import paths

ORDERS_PARQUET = paths.DEMO / "data" / "orders.parquet"
PANEL_QUERIES_JSON = paths.DEMO / "data" / "panel_queries.json"
PANEL_QUERIES_JS = paths.DEMO / "data" / "panel_queries.js"

# Five queries, one per headline number: the damage curve, the before-arrival share,
# the carrier-side share per fault definition, the 4.0 crossings, and padding at k=1 for one
# state (SP, the state the memo's "2.3x promise" line is about). Each is plain SQL over the
# `orders` table only - no reference to any view or results/*.json - so it is exactly what a
# reader could type into the panel themselves.
QUERIES = [
    {
        "id": "damage_curve",
        "title": "Card 1: average review score and 1-star share by days late",
        "sql": (
            "SELECT\n"
            "  GREATEST(LEAST(days_late, 20), -30) AS d,\n"
            "  COUNT(*) AS n,\n"
            "  AVG(review_score) AS mean_score,\n"
            "  AVG(CASE WHEN review_score = 1 THEN 1.0 ELSE 0.0 END) AS one_star_share\n"
            "FROM orders\n"
            "WHERE days_late BETWEEN -10 AND 14\n"
            "GROUP BY 1\n"
            "ORDER BY 1"
        ),
    },
    {
        "id": "before_arrival",
        "title": "Card 2: share of late-order reviews answered before the parcel arrived",
        "sql": (
            "SELECT\n"
            "  COUNT(*) AS n_late_orders,\n"
            "  AVG(CASE WHEN answered_before_arrival THEN 1.0 ELSE 0.0 END) AS before_arrival_share\n"
            "FROM orders\n"
            "WHERE days_late >= 1"
        ),
    },
    {
        "id": "carrier_share",
        "title": "Card 2: carrier-side share of late orders, strict / default / lenient",
        "sql": (
            "SELECT\n"
            "  COUNT(*) FILTER (WHERE fault_default IS NOT NULL) AS n_late_with_handover,\n"
            "  AVG(CASE WHEN fault_strict = 'carrier' THEN 1.0 ELSE 0.0 END)\n"
            "    FILTER (WHERE fault_strict IS NOT NULL) AS carrier_share_strict,\n"
            "  AVG(CASE WHEN fault_default = 'carrier' THEN 1.0 ELSE 0.0 END)\n"
            "    FILTER (WHERE fault_default IS NOT NULL) AS carrier_share_default,\n"
            "  AVG(CASE WHEN fault_lenient = 'carrier' THEN 1.0 ELSE 0.0 END)\n"
            "    FILTER (WHERE fault_lenient IS NOT NULL) AS carrier_share_lenient\n"
            "FROM orders"
        ),
    },
    {
        "id": "seller_crossings",
        "title": "Card 2: sellers below 4.0 stars, raw vs adjusted for carrier-side late orders",
        "sql": (
            "WITH seller_agg AS (\n"
            "  SELECT\n"
            "    seller_key,\n"
            "    COUNT(*) AS n,\n"
            "    AVG(review_score) AS raw_mean,\n"
            "    AVG(review_score) FILTER (WHERE fault_default IS DISTINCT FROM 'carrier') AS adj_default\n"
            "  FROM orders\n"
            "  WHERE seller_key IS NOT NULL\n"
            "  GROUP BY seller_key\n"
            "  HAVING COUNT(*) >= 30\n"
            ")\n"
            "SELECT\n"
            "  COUNT(*) FILTER (WHERE raw_mean < 4.0) AS sellers_below_4_0,\n"
            "  COUNT(*) FILTER (WHERE raw_mean < 4.0 AND adj_default >= 4.0) AS sellers_crossing_4_0\n"
            "FROM seller_agg"
        ),
    },
    {
        "id": "padding_k1_sp",
        "title": "Card 3: padding SP's promise by 1 day",
        "sql": (
            "WITH curve AS (\n"
            "  SELECT\n"
            "    GREATEST(LEAST(days_late, 20), -30) AS d,\n"
            "    AVG(review_score) AS mean_score\n"
            "  FROM orders\n"
            "  GROUP BY 1\n"
            "),\n"
            "padded AS (\n"
            "  SELECT\n"
            "    GREATEST(LEAST(days_late - 1, 20), -30) AS d,\n"
            "    CASE WHEN days_late - 1 >= 1 THEN 1.0 ELSE 0.0 END AS late,\n"
            "    GREATEST(days_late - 1, 0) AS extra_days_late\n"
            "  FROM orders\n"
            "  WHERE customer_state = 'SP'\n"
            ")\n"
            "SELECT\n"
            "  COUNT(*) AS n,\n"
            "  AVG(c.mean_score) AS mean_pred_score_k1,\n"
            "  AVG(p.late) AS late_share_k1,\n"
            "  AVG(p.extra_days_late) AS exp_days_late_k1\n"
            "FROM padded p\n"
            "JOIN curve c ON c.d = p.d"
        ),
    },
]


def _orders_con() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute(f"CREATE OR REPLACE VIEW orders AS SELECT * FROM read_parquet('{ORDERS_PARQUET.as_posix()}')")
    return con


def _run(con, queries=QUERIES) -> list[dict]:
    out = []
    for q in queries:
        rows = con.execute(q["sql"]).fetchall()
        out.append({**q, "expected": [list(r) for r in rows]})
    return out


def _queries_js_text(queries: list[dict]) -> str:
    return "window.PANEL_QUERIES = " + json.dumps(queries, indent=2) + ";\n"


def build(con=None, write: bool = True) -> list[dict]:
    con = con or _orders_con()
    queries = _run(con)
    if write:
        PANEL_QUERIES_JSON.parent.mkdir(parents=True, exist_ok=True)
        PANEL_QUERIES_JSON.write_text(json.dumps(queries, indent=2), encoding="utf-8")
        PANEL_QUERIES_JS.write_text(_queries_js_text(queries), encoding="utf-8")
    return queries


def check(con=None) -> bool:
    con = con or _orders_con()
    fresh = build(con=con, write=False)

    if not PANEL_QUERIES_JSON.exists():
        print("CHECK FAIL: demo/data/panel_queries.json missing")
        return False
    on_disk = json.loads(PANEL_QUERIES_JSON.read_text(encoding="utf-8"))
    if on_disk != fresh:
        print("CHECK FAIL: demo/data/panel_queries.json does not match a fresh rebuild from orders.parquet")
        return False

    if not PANEL_QUERIES_JS.exists():
        print("CHECK FAIL: demo/data/panel_queries.js missing")
        return False
    if PANEL_QUERIES_JS.read_text(encoding="utf-8") != _queries_js_text(fresh):
        print("CHECK FAIL: demo/data/panel_queries.js does not match a fresh rebuild from orders.parquet")
        return False

    print("CHECK OK: sqlpanel")
    return True


def main(argv):
    if argv[:1] == ["build"]:
        build()
        print(f"wrote {PANEL_QUERIES_JSON} and {PANEL_QUERIES_JS}")
        return 0
    if argv[:1] == ["check"]:
        return 0 if check() else 1
    print("usage: python -m olist.sqlpanel build|check")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
