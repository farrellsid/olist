"""Builds the DuckDB database every analysis and test reads.

connect() opens an in-memory DuckDB, runs sql/00_raw.sql (typed raw tables loaded from the
pinned CSVs on E:), then every other sql/NN_<view>.sql file in filename order. Each of those
files must create exactly one view named <view> (CREATE OR REPLACE VIEW <view> AS ...).

For speed, each view is materialised right after its file runs (table _m_<view>, and the view
is redefined as SELECT * FROM _m_<view>), so later views and tests never recompute the stack.
Semantics are unchanged; the original SQL text is what the demo's SQL panel and README show.

    python -m olist.db check     # build everything, print each view's row count, exit 0
"""
from __future__ import annotations

import re
import sys

import duckdb

from olist import paths

VIEW_FILE = re.compile(r"^\d\d_([a-z][a-z0-9_]*)\.sql$")


def sql_files():
    files = sorted(p for p in paths.SQL.glob("*.sql"))
    bad = [p.name for p in files if not VIEW_FILE.match(p.name)]
    if bad:
        raise ValueError(f"sql/ files must be named NN_<view>.sql: {bad}")
    return files


def connect(raw=None, materialize: bool = True) -> duckdb.DuckDBPyConnection:
    raw = (raw or paths.RAW).as_posix()
    con = duckdb.connect()
    con.execute("SET threads TO 4")
    for f in sql_files():
        text = f.read_text(encoding="utf-8").replace("{RAW}", raw)
        con.execute(text)
        name = VIEW_FILE.match(f.name).group(1)
        if name != "raw":
            n = con.execute(
                "select count(*) from duckdb_views() where view_name = ? and not internal", [name]
            ).fetchone()[0]
            if n != 1:
                raise ValueError(f"{f.name} must create a view named {name}")
            if materialize:
                con.execute(f"CREATE OR REPLACE TABLE _m_{name} AS SELECT * FROM {name}")
                con.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM _m_{name}")
    return con


def views(con) -> list[str]:
    return [r[0] for r in con.execute(
        "select view_name from duckdb_views() where not internal order by view_name").fetchall()]


def main(argv):
    if argv[:1] != ["check"]:
        print("usage: python -m olist.db check")
        return 2
    con = connect()
    for v in views(con):
        print(v, con.execute(f"select count(*) from {v}").fetchone()[0])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
