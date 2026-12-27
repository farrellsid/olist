"""Base views: geo_zip, review_one, order_fact, analysis_orders (reference/contract.md D1-D3)."""
import pytest

from tests.acceptance._db import cols, need_sql, scalar


@pytest.fixture(scope="module", autouse=True)
def _built():
    need_sql("geo_zip", "review_one", "order_fact", "analysis_orders")


def test_columns(con):
    assert {"zip_prefix", "lat", "lng"} <= cols(con, "geo_zip")
    assert {"order_id", "review_id", "review_score", "sent_date", "answer_ts", "n_reviews"} <= cols(con, "review_one")
    of = {"order_id", "customer_unique_id", "customer_state", "seller_id", "n_sellers", "n_items",
          "order_status", "purchase_ts", "carrier_ts", "delivered_ts", "est_date", "shipping_limit_ts",
          "promised_days", "actual_days", "days_late", "price_total", "freight_total", "distance_km",
          "main_category"}
    assert of <= cols(con, "order_fact")
    assert of | {"review_score", "sent_date", "answer_ts", "is_late", "purchase_month"} <= cols(con, "analysis_orders")


def test_review_one_grain(con):
    assert scalar(con, "select count(*) from review_one") == 98673
    assert scalar(con, "select count(distinct order_id) from review_one") == 98673
    assert scalar(con, "select sum(n_reviews) from review_one") == 99224
    # D1 tie-break: latest answer kept
    assert scalar(con, """select count(*) from review_one o join raw_reviews r using (order_id)
                          where r.review_answer_timestamp > o.answer_ts""") == 0


def test_order_fact_grain(con):
    assert scalar(con, "select count(*) from order_fact") == 99441
    assert scalar(con, "select count(distinct order_id) from order_fact") == 99441
    assert scalar(con, "select count(*) from order_fact where n_sellers > 1 and seller_id is not null") == 0
    assert scalar(con, "select round(avg((n_sellers > 1)::int), 4) from order_fact where n_items > 0") == pytest.approx(0.0130, abs=1e-4)
    assert scalar(con, "select round(avg((n_items > 1)::int), 4) from order_fact where n_items > 0") == pytest.approx(0.0994, abs=1e-4)
    # price/freight roll-up is exact
    assert scalar(con, "select sum(price_total) from order_fact") == scalar(con, "select sum(price) from raw_items")


def test_distance_sane(con):
    share = scalar(con, "select avg((distance_km is not null)::int) from order_fact where n_sellers = 1")
    assert share > 0.98
    assert scalar(con, "select max(distance_km) from order_fact") < 5000
    med = scalar(con, "select median(distance_km) from order_fact")
    assert 200 < med < 1000


def test_analysis_sample(con):
    assert scalar(con, "select count(*) from analysis_orders") == 95824
    assert scalar(con, "select avg(is_late::int) from analysis_orders") == pytest.approx(0.06659, abs=5e-5)
    assert scalar(con, "select count(*) from analysis_orders where is_late <> (days_late >= 1)") == 0
    on = scalar(con, "select avg(review_score) from analysis_orders where not is_late")
    late = scalar(con, "select avg(review_score) from analysis_orders where is_late")
    assert on == pytest.approx(4.290, abs=0.001) and late == pytest.approx(2.270, abs=0.001)
    assert scalar(con, "select purchase_month from analysis_orders order by purchase_ts limit 1") [:4] == "2016"
