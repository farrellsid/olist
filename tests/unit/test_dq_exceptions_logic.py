"""Unit test for D10's dq_exceptions checks, run through the actual sql/23_dq_exceptions.sql
text (not a reimplementation) over order_fact/review_one built from a tiny synthetic raw schema."""
from __future__ import annotations

import duckdb

from olist import paths

RAW_SCHEMA = [
    "create table raw_orders (order_id varchar, customer_id varchar, order_status varchar, "
    "order_purchase_timestamp timestamp, order_delivered_carrier_date timestamp, "
    "order_delivered_customer_date timestamp, order_estimated_delivery_date timestamp)",
    "create table raw_customers (customer_id varchar, customer_unique_id varchar, "
    "customer_state varchar, customer_zip_code_prefix varchar)",
    "create table raw_items (order_id varchar, order_item_id integer, product_id varchar, "
    "seller_id varchar, shipping_limit_date timestamp, price decimal(10,2), freight_value decimal(10,2))",
    "create table raw_products (product_id varchar, product_category_name varchar)",
    "create table raw_category_translation (product_category_name varchar, "
    "product_category_name_english varchar)",
    "create table raw_sellers (seller_id varchar, seller_zip_code_prefix varchar)",
    "create table raw_geolocation (geolocation_zip_code_prefix varchar, "
    "geolocation_lat double, geolocation_lng double)",
    "create table raw_reviews (review_id varchar, order_id varchar, review_score integer, "
    "review_creation_date timestamp, review_answer_timestamp timestamp)",
]


def _build(orders, items, reviews):
    con = duckdb.connect()
    for stmt in RAW_SCHEMA:
        con.execute(stmt)
    con.executemany("insert into raw_orders values (?, ?, ?, ?, ?, ?, ?)", orders)
    customers = [(f"c{oid[1:]}", f"u{oid[1:]}", "SP", "01000") for oid, *_ in orders]
    con.executemany("insert into raw_customers values (?, ?, ?, ?)", customers)
    if items:
        con.executemany("insert into raw_items values (?, ?, ?, ?, ?, ?, ?)", items)
    if reviews:
        con.executemany("insert into raw_reviews values (?, ?, ?, ?, ?)", reviews)
    con.execute((paths.SQL / "10_geo_zip.sql").read_text(encoding="utf-8"))
    con.execute((paths.SQL / "11_review_one.sql").read_text(encoding="utf-8"))
    con.execute((paths.SQL / "12_order_fact.sql").read_text(encoding="utf-8"))
    con.execute((paths.SQL / "23_dq_exceptions.sql").read_text(encoding="utf-8"))
    return con


def _checks(con):
    return dict(con.execute("select check_name, n from dq_exceptions").fetchall())


def test_carrier_before_purchase_and_delivered_before_carrier():
    orders = [
        # carrier handover before purchase: impossible sequence
        ("o1", "c1", "delivered", "2018-01-10", "2018-01-05", "2018-01-15", "2018-01-20"),
        # delivered before carrier handover: impossible sequence
        ("o2", "c2", "delivered", "2018-01-01", "2018-01-10", "2018-01-05", "2018-01-20"),
        # clean order
        ("o3", "c3", "delivered", "2018-01-01", "2018-01-03", "2018-01-05", "2018-01-20"),
    ]
    items = [(oid, 1, "p1", "s1", "2018-01-02", 10.0, 1.0) for oid in ("o1", "o2", "o3")]
    con = _build(orders, items, [])
    d = _checks(con)
    assert d["carrier_before_purchase"] == 1
    assert d["delivered_before_carrier"] == 1


def test_duplicate_review_id_and_multiple_reviews_per_order():
    orders = [("o1", "c1", "delivered", "2018-01-01", "2018-01-02", "2018-01-05", "2018-01-20")]
    items = [("o1", 1, "p1", "s1", "2018-01-02", 10.0, 1.0)]
    reviews = [
        ("r1", "o1", 3, "2018-01-06", "2018-01-07"),
        ("r1", "o1", 3, "2018-01-06", "2018-01-07"),  # same review_id reused (duplicate)
    ]
    con = _build(orders, items, reviews)
    d = _checks(con)
    assert d["duplicate_review_id"] == 1
    assert d["orders_with_multiple_reviews"] == 1


def test_multi_seller_multi_item_and_zero_item_orders():
    orders = [
        ("o1", "c1", "delivered", "2018-01-01", "2018-01-02", "2018-01-05", "2018-01-20"),  # 2 sellers
        ("o2", "c2", "delivered", "2018-01-01", "2018-01-02", "2018-01-05", "2018-01-20"),  # 2 items, 1 seller
        ("o3", "c3", "delivered", "2018-01-01", "2018-01-02", "2018-01-05", "2018-01-20"),  # no items
    ]
    items = [
        ("o1", 1, "p1", "s1", "2018-01-02", 10.0, 1.0),
        ("o1", 2, "p1", "s2", "2018-01-02", 10.0, 1.0),
        ("o2", 1, "p1", "s1", "2018-01-02", 10.0, 1.0),
        ("o2", 2, "p1", "s1", "2018-01-02", 10.0, 1.0),
    ]
    con = _build(orders, items, [])
    d = _checks(con)
    assert d["multi_seller_orders"] == 1
    assert d["multi_item_orders"] == 2  # o1 (2 items) and o2 (2 items) both qualify
    assert d["zero_item_orders"] == 1


def test_delivered_without_date_and_without_review():
    orders = [
        ("o1", "c1", "delivered", "2018-01-01", "2018-01-02", None, "2018-01-20"),  # delivered, no date
        ("o2", "c2", "delivered", "2018-01-01", "2018-01-02", "2018-01-05", "2018-01-20"),  # no review
    ]
    items = [(oid, 1, "p1", "s1", "2018-01-02", 10.0, 1.0) for oid in ("o1", "o2")]
    con = _build(orders, items, [])
    d = _checks(con)
    assert d["delivered_without_date"] == 1
    assert d["delivered_without_review"] == 1
