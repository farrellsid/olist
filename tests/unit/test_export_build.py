"""Unit test for olist/export.py build()/check(): demo/data/ assembled from synthetic views and
hand-written results JSONs (not real data). Covers contract D12's seller re-key, the allowed
parquet columns, cards.json's per-section "source" tagging, and check()'s byte-for-byte replay.
"""
from __future__ import annotations

import json

import duckdb
import pandas as pd
import pytest

from olist import export

ALLOWED = {"days_late", "review_score", "customer_state", "purchase_month", "high_late_month",
           "answered_before_arrival", "fault_strict", "fault_default", "fault_lenient",
           "seller_key", "promised_days", "actual_days", "main_category", "distance_band"}


@pytest.fixture
def synthetic_con():
    con = duckdb.connect()
    con.execute("create table analysis_orders (order_id varchar, seller_id varchar, "
                "days_late integer, review_score integer, customer_state varchar, "
                "purchase_month varchar, promised_days integer, actual_days integer, "
                "main_category varchar)")
    con.executemany("insert into analysis_orders values (?, ?, ?, ?, ?, ?, ?, ?, ?)", [
        ("o1", "s1", -2, 5, "SP", "2018-01", 10, 8, "toys"),
        ("o2", "s1", 3, 2, "RJ", "2017-11", 10, 13, "toys"),
        ("o3", None, 0, 4, "SP", "2018-03", 5, 5, None),
        ("o4", "s2", 1, 3, "BA", "2018-05", 7, 8, "electronics"),
    ])

    con.execute("create table review_timing (order_id varchar, answered_before_arrival boolean)")
    con.executemany("insert into review_timing values (?, ?)", [
        ("o1", False), ("o2", True), ("o3", False), ("o4", False),
    ])

    con.execute("create table late_fault (order_id varchar, fault_strict varchar, "
                "fault_default varchar, fault_lenient varchar)")
    con.executemany("insert into late_fault values (?, ?, ?, ?)", [
        ("o2", "seller", "seller", "seller"),
        ("o4", "carrier", "carrier", "carrier"),
    ])

    con.execute("create table slope_inputs (order_id varchar, distance_band varchar)")
    con.executemany("insert into slope_inputs values (?, ?)", [
        ("o1", "<300"), ("o2", "300-800"), ("o3", None), ("o4", "800-1500"),
    ])

    con.execute("create table damage_curve (d integer, n integer, mean_score double, "
                "one_star_share double)")
    con.executemany("insert into damage_curve values (?, ?, ?, ?)", [
        (-11, 5, 4.5, 0.0),    # outside -10..14, must be excluded
        (-10, 20, 4.4, 0.02),
        (-2, 30, 4.3, 0.03),
        (0, 40, 4.0, 0.08),
        (1, 15, 3.7, 0.13),
        (3, 10, 2.7, 0.43),
        (14, 3, 1.6, 0.7),
        (20, 1, 1.0, 1.0),     # outside -10..14, must be excluded
    ])
    return con


def _write_results(tmp_path):
    results = tmp_path / "results"
    results.mkdir()
    payloads = {
        "timing.json": {"review_timing": {"late_before_arrival_share": 0.701}},
        "fault.json": {"histogram": {"bins": [1, 2, 3]},
                       "crossings": {"strict": {"cross_40": 1}, "default": {"cross_40": 2},
                                     "lenient": {"cross_40": 3}}},
        "padding.json": {"by_state": [{"customer_state": "SP"}],
                         "assumption_band": {"values": [0.01]}},
        "kink.json": {"grid": [{"h": 5, "donut": False, "kink": {"est": -0.4}}]},
        "baselines.json": {"naive": {"gap": 2.02}, "density": {"ratio_day1_over_day0": 0.64}},
    }
    for name, payload in payloads.items():
        (results / name).write_text(json.dumps(payload), encoding="utf-8")
    return results


def _wire(tmp_path, monkeypatch):
    results = _write_results(tmp_path)
    monkeypatch.setattr(export.paths, "RESULTS", results)
    demo_data = tmp_path / "demo" / "data"
    monkeypatch.setattr(export, "DEMO_DATA", demo_data)
    sha_file = tmp_path / "SHA256SUMS.txt"
    sha_file.write_text("fake raw checksums\n", encoding="utf-8")
    monkeypatch.setattr(export.paths, "SHA256SUMS", sha_file)
    return demo_data


def test_build_writes_all_four_files_with_sourced_cards(tmp_path, monkeypatch, synthetic_con):
    demo_data = _wire(tmp_path, monkeypatch)
    cards = export.build(con=synthetic_con)

    assert {p.name for p in demo_data.iterdir()} == {
        "cards.json", "cards.js", "orders.parquet", "ATTRIBUTION.txt", "manifest.json"}

    # cards.js is the same object, loadable via a classic <script src> (no fetch, works from
    # file://): a plain global assignment, byte-for-byte derived from the same cards dict.
    cards_js = (demo_data / "cards.js").read_text(encoding="utf-8")
    assert cards_js.startswith("window.CARDS_DATA = ")
    assert json.loads(cards_js[len("window.CARDS_DATA = "):-2]) == cards

    # The damage curve is read straight off the view, clamped to -10..14, in order.
    days = [row["d"] for row in cards["damage_curve"]["days"]]
    assert days == [-10, -2, 0, 1, 3, 14]
    assert "source" in cards["damage_curve"]

    # Every results-file section is forwarded verbatim, tagged with its own source file.
    assert cards["fault"]["source"] == "results/fault.json"
    assert cards["fault"]["crossings"]["default"]["cross_40"] == 2
    assert cards["padding"]["source"] == "results/padding.json"
    assert cards["padding"]["assumption_band"]["values"] == [0.01]
    assert cards["kink"]["source"] == "results/kink.json"
    assert cards["timing"]["source"] == "results/timing.json"
    assert cards["baselines"]["source"] == "results/baselines.json"
    assert cards["baselines"]["naive"]["gap"] == 2.02

    on_disk = json.loads((demo_data / "cards.json").read_text(encoding="utf-8"))
    assert on_disk == cards

    assert (demo_data / "ATTRIBUTION.txt").read_text(encoding="utf-8").startswith(export.ATTR)

    manifest = json.loads((demo_data / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["licence"] == "CC BY-NC-SA 4.0"
    assert manifest["source_sha256"] == export._source_sha256()
    assert set(manifest["files"]) == {"cards.json", "cards.js", "orders.parquet", "ATTRIBUTION.txt"}
    assert manifest["built_at"]


def test_orders_parquet_has_only_allowed_columns_and_reseats_sellers(tmp_path, monkeypatch,
                                                                       synthetic_con):
    demo_data = _wire(tmp_path, monkeypatch)
    export.build(con=synthetic_con)

    rows = synthetic_con.execute(
        f"select * from read_parquet('{(demo_data / 'orders.parquet').as_posix()}')").fetchdf()
    assert set(rows.columns) <= ALLOWED
    assert len(rows) == 4

    row_by_state = {(r.days_late, r.customer_state): r for r in rows.itertuples()}

    o1 = row_by_state[(-2, "SP")]
    o2 = row_by_state[(3, "RJ")]
    o3 = row_by_state[(0, "SP")]
    o4 = row_by_state[(1, "BA")]

    # o1 and o2 share seller s1: same dense key. o3 is multi-seller (NULL seller_id): NULL key.
    assert o1.seller_key == o2.seller_key
    assert pd.isna(o3.seller_key)
    assert {o1.seller_key, o4.seller_key} == {1, 2}

    assert o2.high_late_month is True     # 2017-11 is a high-lateness month (contract D9)
    assert o1.high_late_month is False
    assert pd.isna(o1.fault_strict)       # o1 is on time: never in late_fault
    assert o2.fault_strict == "seller"
    assert o4.fault_strict == "carrier"
    assert pd.isna(o3.distance_band)


def test_check_passes_after_build_and_fails_on_drift(tmp_path, monkeypatch, synthetic_con):
    demo_data = _wire(tmp_path, monkeypatch)
    export.build(con=synthetic_con)
    assert export.check(con=synthetic_con) is True

    cards_path = demo_data / "cards.json"
    stale = json.loads(cards_path.read_text(encoding="utf-8"))
    stale["fault"]["crossings"]["default"]["cross_40"] = 999
    cards_path.write_text(json.dumps(stale), encoding="utf-8")
    assert export.check(con=synthetic_con) is False
