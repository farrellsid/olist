"""Unit test for olist/sqlpanel.py build()/check(): panel_queries.json/js assembled from a
synthetic orders.parquet (not real data), and re-derived from it on check().
"""
from __future__ import annotations

import json
import re

import duckdb
import pytest

from olist import sqlpanel


@pytest.fixture
def synthetic_orders_parquet(tmp_path):
    con = duckdb.connect()
    con.execute(
        "create table orders (days_late integer, review_score integer, customer_state varchar, "
        "answered_before_arrival boolean, fault_strict varchar, fault_default varchar, "
        "fault_lenient varchar, seller_key integer)"
    )
    rows = []
    # Seller 1: 25 five-star non-late orders + 10 one-star carrier-side late orders = 35 (>=30).
    # raw_mean = (25*5 + 10*1) / 35 = 3.857 < 4.0; dropping the 10 carrier-side orders leaves
    # just the 25 five-stars, adj_default = 5.0 >= 4.0: a seller that crosses the line.
    for i in range(25):
        rows.append((-1, 5, "SP", False, None, None, None, 1))
    for i in range(10):
        rows.append((2, 1, "SP", True, "carrier", "carrier", "carrier", 1))
    # Seller 2: only 4 orders, one of them seller-side late (not carrier's fault): never reaches
    # n >= 30, so excluded from seller_crossings, but its seller-side row still counts in the
    # carrier-side-share denominator (orders with a known fault label).
    for i in range(3):
        rows.append((0, 4, "RJ", False, None, None, None, 2))
    rows.append((3, 1, "RJ", True, "seller", "seller", "seller", 2))
    # A multi-seller order (NULL seller_key): never enters any seller metric.
    rows.append((1, 2, "BA", False, None, None, None, None))
    con.executemany(
        "insert into orders values (?, ?, ?, ?, ?, ?, ?, ?)", rows
    )
    out = tmp_path / "orders.parquet"
    con.execute(f"copy orders to '{out.as_posix()}' (format parquet)")
    return out


def _wire(tmp_path, monkeypatch, parquet_path):
    monkeypatch.setattr(sqlpanel, "ORDERS_PARQUET", parquet_path)
    monkeypatch.setattr(sqlpanel, "PANEL_QUERIES_JSON", tmp_path / "panel_queries.json")
    monkeypatch.setattr(sqlpanel, "PANEL_QUERIES_JS", tmp_path / "panel_queries.js")


def test_build_writes_five_queries_each_with_real_expected_rows(tmp_path, monkeypatch,
                                                                   synthetic_orders_parquet):
    _wire(tmp_path, monkeypatch, synthetic_orders_parquet)
    queries = sqlpanel.build()

    assert len(queries) >= 5
    for q in queries:
        assert {"id", "title", "sql", "expected"} <= q.keys()
        assert isinstance(q["expected"], list) and len(q["expected"]) >= 1
        # No query may reach outside the shipped parquet.
        assert not re.search(r"read_csv|read_json|https?:|attach|install|load\s", q["sql"], re.I)

    on_disk = json.loads(sqlpanel.PANEL_QUERIES_JSON.read_text(encoding="utf-8"))
    assert on_disk == queries

    js_text = sqlpanel.PANEL_QUERIES_JS.read_text(encoding="utf-8")
    assert js_text.startswith("window.PANEL_QUERIES = ")
    assert json.loads(js_text[len("window.PANEL_QUERIES = "):-2]) == queries


def test_seller_crossings_and_carrier_share_match_synthetic_data(tmp_path, monkeypatch,
                                                                    synthetic_orders_parquet):
    _wire(tmp_path, monkeypatch, synthetic_orders_parquet)
    queries = sqlpanel.build()
    by_id = {q["id"]: q for q in queries}

    below, crossing = by_id["seller_crossings"]["expected"][0]
    assert below == 1
    assert crossing == 1

    n_late_with_handover, strict, default, lenient = by_id["carrier_share"]["expected"][0]
    assert n_late_with_handover == 11  # 10 carrier-side + 1 seller-side, both have a fault label
    assert strict == pytest.approx(10 / 11)
    assert default == pytest.approx(10 / 11)
    assert lenient == pytest.approx(10 / 11)


def test_check_passes_after_build_and_fails_on_drift(tmp_path, monkeypatch,
                                                        synthetic_orders_parquet):
    _wire(tmp_path, monkeypatch, synthetic_orders_parquet)
    sqlpanel.build()
    assert sqlpanel.check() is True

    stale = json.loads(sqlpanel.PANEL_QUERIES_JSON.read_text(encoding="utf-8"))
    stale[0]["expected"] = [[999]]
    sqlpanel.PANEL_QUERIES_JSON.write_text(json.dumps(stale), encoding="utf-8")
    assert sqlpanel.check() is False
