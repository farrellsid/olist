"""Unit test for the haversine expression in sql/12_order_fact.sql, against a known city pair,
run through the actual SQL text (not a reimplementation) on a tiny synthetic schema."""
from __future__ import annotations

import math

import duckdb
import pytest

from olist import paths

SAO_PAULO = (-23.5505, -46.6333)
RIO_DE_JANEIRO = (-22.9068, -43.1729)


def _python_haversine(lat1, lng1, lat2, lng2) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlng / 2) ** 2
    return r * 2 * math.asin(math.sqrt(a))


def test_haversine_matches_known_city_pair():
    con = duckdb.connect()
    con.execute("create table raw_orders (order_id varchar, customer_id varchar, order_status varchar, "
                "order_purchase_timestamp timestamp, order_delivered_carrier_date timestamp, "
                "order_delivered_customer_date timestamp, order_estimated_delivery_date timestamp)")
    con.execute("create table raw_customers (customer_id varchar, customer_unique_id varchar, "
                "customer_state varchar, customer_zip_code_prefix varchar)")
    con.execute("create table raw_items (order_id varchar, order_item_id integer, product_id varchar, "
                "seller_id varchar, shipping_limit_date timestamp, price decimal(10,2), freight_value decimal(10,2))")
    con.execute("create table raw_products (product_id varchar, product_category_name varchar)")
    con.execute("create table raw_category_translation (product_category_name varchar, "
                "product_category_name_english varchar)")
    con.execute("create table raw_sellers (seller_id varchar, seller_zip_code_prefix varchar)")
    con.execute("create table raw_geolocation (geolocation_zip_code_prefix varchar, "
                "geolocation_lat double, geolocation_lng double)")

    con.execute("insert into raw_orders values "
                "('o1', 'c1', 'delivered', '2017-01-01', '2017-01-02', '2017-01-05', '2017-01-10')")
    con.execute("insert into raw_customers values ('c1', 'u1', 'SP', '01000')")
    con.execute("insert into raw_items values ('o1', 1, 'p1', 's1', '2017-01-01', 10.0, 1.0)")
    con.execute("insert into raw_products values ('p1', 'cat1')")
    con.execute("insert into raw_category_translation values ('cat1', 'cat1_en')")
    con.execute("insert into raw_sellers values ('s1', '20000')")
    con.execute("insert into raw_geolocation values ('01000', ?, ?)", list(SAO_PAULO))
    con.execute("insert into raw_geolocation values ('20000', ?, ?)", list(RIO_DE_JANEIRO))

    con.execute((paths.SQL / "10_geo_zip.sql").read_text(encoding="utf-8"))
    con.execute((paths.SQL / "12_order_fact.sql").read_text(encoding="utf-8"))

    got = con.execute("select distance_km from order_fact where order_id = 'o1'").fetchone()[0]
    expected = _python_haversine(*SAO_PAULO, *RIO_DE_JANEIRO)
    assert got == pytest.approx(expected, abs=1e-6)
    # sanity: the real-world SP-RJ great-circle distance is on the order of 350 km
    assert 300 < got < 400
