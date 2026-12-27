"""The pinned raw data and the typed raw tables (sql/00_raw.sql, olist/db.py)."""
import hashlib

import pytest

from olist import paths


def test_hashes_match():
    if not paths.SHA256SUMS.exists():
        pytest.skip("pinned data not on E:")
    lines = [l.split() for l in paths.SHA256SUMS.read_text().splitlines() if l.strip()]
    assert len(lines) == 9
    for digest, name in lines:
        h = hashlib.sha256((paths.RAW / name.lstrip("*")).read_bytes()).hexdigest()
        assert h == digest, name


@pytest.mark.parametrize("table, n", [
    ("raw_orders", 99441), ("raw_items", 112650), ("raw_reviews", 99224),
    ("raw_customers", 99441), ("raw_sellers", 3095), ("raw_products", 32951),
    ("raw_geolocation", 1000163), ("raw_category_translation", 71),
])
def test_raw_counts(con, table, n):
    assert con.execute(f"select count(*) from {table}").fetchone()[0] == n


def test_raw_facts(con):
    q = lambda s: con.execute(s).fetchone()[0]
    assert q("select count(distinct order_id) from raw_reviews") == 98673
    assert q("select count(*) from (select review_id from raw_reviews group by 1 having count(*) > 1)") == 789
    assert q("select count(*) from raw_orders where order_status = 'delivered' "
             "and order_delivered_customer_date is not null") == 96470
