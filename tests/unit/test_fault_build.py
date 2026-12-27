"""Unit test for olist/fault.py build(): results/fault.json and results/fault.md get the right
shape and numbers, computed by SQL over a tiny synthetic connection (not real data). Also checks
that the committed Markdown has its title and no seller id."""
from __future__ import annotations

import json

import duckdb
import pytest

from olist import fault

S1, S2, S3 = "sid_aaa", "sid_bbb", "sid_ccc"


@pytest.fixture
def synthetic_con():
    con = duckdb.connect()
    con.execute("create table analysis_orders (order_id varchar, seller_id varchar, "
                "n_sellers integer, carrier_ts timestamp, days_late integer, is_late boolean, "
                "review_score integer)")
    con.executemany(
        "insert into analysis_orders values (?, ?, ?, ?, ?, ?, ?)",
        [
            ("t1", S1, 1, "2018-01-02 00:00:00", 0, False, 5),    # on time
            ("t2", S1, 1, "2018-01-02 00:00:00", -3, False, 4),   # early
            ("L1", S1, 1, "2018-01-02 00:00:00", 3, True, 1),     # late, handed over early
            ("L2", S2, 1, "2018-01-02 00:00:00", 2, True, 1),     # late, handed over on the deadline
            ("L3", S2, 1, "2018-01-02 00:00:00", 5, True, 1),     # late, handed over late
            ("m1", None, 2, "2018-01-02 00:00:00", 4, True, 1),   # late, multi-seller
            ("x1", S3, 1, None, 2, True, 1),                      # late, no handover timestamp
        ],
    )
    con.execute("create table late_fault (order_id varchar, seller_id varchar, days_late integer, "
                "review_score integer, fault_strict varchar, fault_default varchar, "
                "fault_lenient varchar)")
    con.executemany(
        "insert into late_fault values (?, ?, ?, ?, ?, ?, ?)",
        [
            ("L1", S1, 3, 1, "carrier", "carrier", "carrier"),
            ("L2", S2, 2, 1, "seller", "carrier", "carrier"),
            ("L3", S2, 5, 1, "seller", "seller", "seller"),
            ("m1", None, 4, 1, "carrier", "carrier", "carrier"),
        ],
    )
    con.execute("create table seller_rating_recompute (seller_id varchar, n bigint, "
                "raw_mean double, adj_strict double, adj_default double, adj_lenient double)")
    con.executemany(
        "insert into seller_rating_recompute values (?, ?, ?, ?, ?, ?)",
        [
            (S1, 30, 3.95, 3.99, 4.02, 4.05),   # below 4.0, crosses under default and lenient
            (S2, 40, 3.75, 3.78, 3.82, 3.85),   # below 3.8, crosses 3.8 under default and lenient
            (S3, 50, 4.50, 4.50, 4.55, 4.55),   # never below either line
        ],
    )
    return con


def test_build_shape_and_values(tmp_path, monkeypatch, synthetic_con):
    monkeypatch.setattr(fault.paths, "RESULTS", tmp_path)
    r = fault.build(con=synthetic_con)

    assert r["sample"]["late_fault_n"] == 4
    assert r["sample"]["late_orders_all"] == 5
    assert r["sample"]["late_orders_no_handover"] == 1       # x1
    assert r["sample"]["seller_sample_orders"] == 5          # t1, t2, L1, L2, L3
    assert r["sample"]["n_sellers_n30"] == 3
    assert r["sample"]["mean_score_not_late"] == pytest.approx(4.5)
    assert r["sample"]["mean_score_late"] == pytest.approx(1.0)

    assert r["carrier_share"]["strict"] == pytest.approx(0.5)      # L1, m1
    assert r["carrier_share"]["default"] == pytest.approx(0.75)    # L1, L2, m1
    assert r["carrier_share"]["lenient"] == pytest.approx(0.75)
    assert r["mean_score_by_fault"]["default"]["carrier"]["n"] == 3
    assert r["mean_score_by_fault"]["default"]["seller"]["n"] == 1

    c = r["crossings"]
    assert (c["n_sellers"], c["below_40"], c["below_38"]) == (3, 2, 1)
    assert (c["strict"]["cross_40"], c["default"]["cross_40"], c["lenient"]["cross_40"]) == (0, 1, 1)
    assert (c["strict"]["cross_38"], c["default"]["cross_38"], c["lenient"]["cross_38"]) == (0, 1, 1)

    # the 1-star denominator is the single-seller-with-handover sample, so m1 and x1 are out
    assert r["one_star_share_carrier_late"]["default"]["n_one_star"] == 3
    assert r["one_star_share_carrier_late"]["default"]["share"] == pytest.approx(2 / 3)
    assert r["one_star_share_carrier_late"]["strict"]["share"] == pytest.approx(1 / 3)

    assert r["adj_minus_raw"]["default"]["median"] == pytest.approx(0.07)
    assert r["adj_minus_raw"]["default"]["p90"] == pytest.approx(0.07, abs=0.005)

    bins = {row["bin"]: row for row in r["histogram"]["bins"]}
    assert len(r["histogram"]["bins"]) == 41            # 1.0 to 5.0 in 0.1 steps, zeros included
    assert bins[3.9]["raw_mean"] == 1 and bins[3.9]["adj_default"] == 0
    assert bins[4.0]["adj_default"] == 1                # sid_aaa moves from the 3.9 bin to the 4.0 bin
    assert bins[4.5]["raw_mean"] == 1 and bins[4.5]["adj_default"] == 1
    assert sum(b["raw_mean"] for b in r["histogram"]["bins"]) == 3
    assert r["histogram"]["adj_default_missing"] == 0

    # no seller clears the sensitivity thresholds in this toy sample (s1 has 3 orders, s2 has 2)
    assert r["sensitivity_n_threshold"]["30"]["n_sellers"] == 0
    assert set(r["sensitivity_n_threshold"]) == {"20", "30", "50"}

    written = json.loads((tmp_path / "fault.json").read_text(encoding="utf-8"))
    assert written == r


def test_markdown_has_a_title_and_no_ids(tmp_path, monkeypatch, synthetic_con):
    monkeypatch.setattr(fault.paths, "RESULTS", tmp_path)
    fault.build(con=synthetic_con)
    md = (tmp_path / "fault.md").read_text(encoding="utf-8")

    assert md.startswith("# Whose fault was the delay")
    for seller_id in (S1, S2, S3):
        assert seller_id not in md                      # nothing that can leave the machine has ids
    for banned in ("proves", "guarantee", "always"):
        assert banned not in md.lower()
    for heading in ("## What this is", "## Seller ratings recomputed",
                    "## Sensitivity: the minimum-reviews threshold", "## Guardrail for the memo"):
        assert heading in md
    assert "| default | handover by the deadline |" in md
    assert "descriptive" in md.lower()
