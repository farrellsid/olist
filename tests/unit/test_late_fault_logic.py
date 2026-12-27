"""Unit tests for D6/D7 run through the actual sql/30_late_fault.sql and
sql/31_seller_rating_recompute.sql text (not a reimplementation), over a tiny synthetic raw
schema. Checks the three fault definitions' boundaries hour by hour, the nesting property, who
is in and out of each sample, and that olist.fault's parameterised per-seller aggregation agrees
with the contract view at its own threshold.
"""
from __future__ import annotations

import duckdb

from olist import paths
from olist.fault import SELLER_AGG_SQL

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

VIEW_FILES = ["10_geo_zip.sql", "11_review_one.sql", "12_order_fact.sql", "13_analysis_orders.sql",
              "30_late_fault.sql", "31_seller_rating_recompute.sql"]


def _build(orders, items, reviews):
    con = duckdb.connect()
    for stmt in RAW_SCHEMA:
        con.execute(stmt)
    con.executemany("insert into raw_orders values (?, ?, ?, ?, ?, ?, ?)", orders)
    con.executemany(
        "insert into raw_customers values (?, ?, ?, ?)",
        [(f"cu_{oid}", f"uu_{oid}", "SP", "01000") for oid, *_ in orders])
    if items:
        con.executemany("insert into raw_items values (?, ?, ?, ?, ?, ?, ?)", items)
    if reviews:
        con.executemany("insert into raw_reviews values (?, ?, ?, ?, ?)", reviews)
    for name in VIEW_FILES:
        con.execute((paths.SQL / name).read_text(encoding="utf-8"))
    return con


def _order(oid, carrier, delivered, est):
    # customer_id keyed on the whole order id: a collision would duplicate rows in the
    # order_fact join and silently change every count in these tests
    return (oid, f"cu_{oid}", "delivered", "2018-01-01 00:00:00", carrier, delivered, est)


def _late_order(oid, carrier, *, est="2018-01-10 00:00:00", delivered="2018-01-15 00:00:00"):
    """A 5-day-late delivered order whose handover deadline is 2018-01-05 12:00."""
    return _order(oid, carrier, delivered, est)


def _items(oids, seller="s1", limit="2018-01-05 12:00:00"):
    return [(oid, 1, "p1", seller, limit, 10.0, 1.0) for oid in oids]


def _reviews(pairs):
    return [(f"r{oid[1:]}", oid, score, "2018-01-16", "2018-01-17 00:00:00")
            for oid, score in pairs]


def test_fault_boundaries_around_the_deadline():
    # deadline 2018-01-05 12:00; strict needs handover <= 01-04 12:00, lenient <= 01-06 12:00
    cases = {
        "o1": ("2018-01-04 11:00:00", "carrier", "carrier", "carrier"),   # before strict boundary
        "o2": ("2018-01-04 12:00:00", "carrier", "carrier", "carrier"),   # exactly the strict boundary
        "o3": ("2018-01-04 13:00:00", "seller", "carrier", "carrier"),    # just past it
        "o4": ("2018-01-05 12:00:00", "seller", "carrier", "carrier"),    # exactly the deadline
        "o5": ("2018-01-05 13:00:00", "seller", "seller", "carrier"),     # just past the deadline
        "o6": ("2018-01-06 12:00:00", "seller", "seller", "carrier"),     # exactly the lenient boundary
        "o7": ("2018-01-06 13:00:00", "seller", "seller", "seller"),      # past every definition
    }
    orders = [_late_order(oid, carrier) for oid, (carrier, *_) in cases.items()]
    con = _build(orders, _items(cases), _reviews([(oid, 1) for oid in cases]))
    got = dict((row[0], tuple(row[1:])) for row in con.execute(
        "select order_id, fault_strict, fault_default, fault_lenient from late_fault").fetchall())
    assert got == {oid: tuple(v[1:]) for oid, v in cases.items()}
    # nesting: strict carrier-side implies default implies lenient
    assert con.execute(
        "select count(*) from late_fault where (fault_strict = 'carrier' and fault_default = 'seller') "
        "or (fault_default = 'carrier' and fault_lenient = 'seller')").fetchone()[0] == 0


def test_late_fault_sample_is_late_orders_with_a_handover():
    orders = [
        _late_order("o1", "2018-01-05 00:00:00"),                            # late, has handover
        _late_order("o2", None),                                             # late, no handover
        _order("o3", "2018-01-05 00:00:00", "2018-01-10 00:00:00", "2018-01-10 00:00:00"),  # on time (day 0)
        _order("o4", "2018-01-05 00:00:00", "2018-01-08 00:00:00", "2018-01-10 00:00:00"),  # early
    ]
    oids = ["o1", "o2", "o3", "o4"]
    con = _build(orders, _items(oids), _reviews([(oid, 1) for oid in oids]))
    assert [r[0] for r in con.execute("select order_id from late_fault order by 1").fetchall()] == ["o1"]
    assert con.execute("select min(days_late) from late_fault").fetchone()[0] == 5


def test_seller_recompute_drops_only_carrier_side_late_orders():
    # s1: 30 orders. 28 on-time 5-star, 1 carrier-side late 1-star, 1 seller-side late 1-star.
    orders, items, reviews = [], [], []
    for i in range(28):
        oid = f"a{i}"
        orders.append(_order(oid, "2018-01-05 00:00:00", "2018-01-10 00:00:00", "2018-01-10 00:00:00"))
        reviews += _reviews([(oid, 5)])
    orders.append(_late_order("b0", "2018-01-04 00:00:00"))   # handed over early -> carrier-side
    orders.append(_late_order("b1", "2018-01-09 00:00:00"))   # handed over late  -> seller-side
    reviews += _reviews([("b0", 1), ("b1", 1)])
    items = _items([o[0] for o in orders])
    con = _build(orders, items, reviews)
    row = con.execute(
        "select n, raw_mean, adj_strict, adj_default, adj_lenient from seller_rating_recompute"
    ).fetchone()
    n, raw, a_strict, a_default, a_lenient = row
    assert n == 30
    assert raw == (28 * 5 + 2) / 30                      # both 1-stars counted
    assert a_strict == a_default == (28 * 5 + 1) / 29    # only the carrier-side one dropped
    assert a_lenient == (28 * 5 + 1) / 29                # b1 is still seller-side under lenient


def test_seller_recompute_excludes_small_multi_seller_and_handover_less_sellers():
    orders, items, reviews = [], [], []
    for seller, count, carrier in (("s1", 30, "2018-01-05 00:00:00"),   # kept
                                   ("s2", 29, "2018-01-05 00:00:00"),   # too few reviews
                                   ("s3", 30, None)):                   # no handover timestamp
        for i in range(count):
            oid = f"{seller}x{i}"
            orders.append(_order(oid, carrier, "2018-01-10 00:00:00", "2018-01-10 00:00:00"))
            items += _items([oid], seller=seller)
            reviews += _reviews([(oid, 4)])
    # a 30-order multi-seller block: two sellers on every order, so n_sellers = 2
    for i in range(30):
        oid = f"mx{i}"
        orders.append(_order(oid, "2018-01-05 00:00:00", "2018-01-10 00:00:00", "2018-01-10 00:00:00"))
        items += [(oid, 1, "p1", "m1", "2018-01-05 12:00:00", 10.0, 1.0),
                  (oid, 2, "p1", "m2", "2018-01-05 12:00:00", 10.0, 1.0)]
        reviews += _reviews([(oid, 4)])
    con = _build(orders, items, reviews)
    assert [r[0] for r in con.execute(
        "select seller_id from seller_rating_recompute order by 1").fetchall()] == ["s1"]


def test_fault_module_threshold_sql_matches_the_contract_view_at_30():
    orders, items, reviews = [], [], []
    for seller, count in (("s1", 30), ("s2", 25), ("s3", 50)):
        for i in range(count):
            oid = f"{seller}x{i}"
            late = i % 5 == 0
            if late:
                orders.append(_late_order(oid, "2018-01-04 00:00:00" if i % 10 == 0
                                          else "2018-01-09 00:00:00"))
            else:
                orders.append(_order(oid, "2018-01-05 00:00:00", "2018-01-10 00:00:00",
                                     "2018-01-10 00:00:00"))
            items += _items([oid], seller=seller)
            reviews += _reviews([(oid, 1 if late else 5)])
    con = _build(orders, items, reviews)
    cols = "seller_id, n, raw_mean, adj_strict, adj_default, adj_lenient"
    view = con.execute(f"select {cols} from seller_rating_recompute order by 1").fetchall()
    param = con.execute(
        f"select {cols} from ({SELLER_AGG_SQL.format(n_min=30)}) order by 1").fetchall()
    assert view == param
    assert [r[0] for r in view] == ["s1", "s3"]
    # and the threshold really is the only moving part
    assert [r[0] for r in con.execute(
        f"select seller_id from ({SELLER_AGG_SQL.format(n_min=20)}) order by 1").fetchall()] == \
        ["s1", "s2", "s3"]
