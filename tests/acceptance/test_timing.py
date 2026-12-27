"""survey_rule, review_timing, damage_curve, dq_exceptions (contract D4, D5, D8, D10)."""
import numpy as np
import pytest

from tests.acceptance._db import cols, need_sql, scalar


@pytest.fixture(scope="module", autouse=True)
def _built():
    need_sql("survey_rule", "review_timing", "damage_curve", "dq_exceptions")


def test_survey_rule(con):
    assert {"order_id", "days_late", "rule_date", "sent_date", "diff_days"} <= cols(con, "survey_rule")
    assert scalar(con, "select count(*) from survey_rule") == 95824
    assert scalar(con, "select avg((diff_days = 0)::int) from survey_rule") == pytest.approx(0.92603, abs=5e-5)
    assert scalar(con, "select avg((abs(diff_days) <= 1)::int) from survey_rule") == pytest.approx(0.97459, abs=5e-5)


def test_review_timing(con):
    assert {"order_id", "days_late", "is_late", "answered_before_arrival"} <= cols(con, "review_timing")
    late = scalar(con, "select avg(answered_before_arrival::int) from review_timing where is_late")
    on = scalar(con, "select avg(answered_before_arrival::int) from review_timing where not is_late")
    assert late == pytest.approx(0.70099, abs=5e-5)
    assert on == pytest.approx(0.00201, abs=5e-5)


def test_damage_curve(con):
    assert {"d", "n", "mean_score", "one_star_share"} <= cols(con, "damage_curve")
    c = {r[0]: r[1:] for r in con.execute("select d, n, mean_score, one_star_share from damage_curve").fetchall()}
    assert min(c) == -30 and max(c) == 20 and sum(v[0] for v in c.values()) == 95824
    for d, n, m, one in [(0, 1280, 4.034, 0.085), (1, 820, 3.732, 0.130), (2, 536, 3.179, 0.274),
                         (3, 496, 2.683, 0.425), (5, 434, 2.189, 0.553)]:
        assert c[d][0] == n
        assert c[d][1] == pytest.approx(m, abs=6e-4)
        assert c[d][2] == pytest.approx(one, abs=6e-4)


def test_slopes(con):
    def slope(lo, hi):
        x, y = np.array(con.execute(f"select days_late, review_score from analysis_orders "
                                    f"where days_late between {lo} and {hi}").fetchall(), float).T
        return np.polyfit(x, y, 1)[0]
    assert slope(-10, 0) == pytest.approx(-0.0253, abs=1e-4)
    assert slope(1, 7) == pytest.approx(-0.3218, abs=1e-4)


def test_dq(con):
    d = dict(con.execute("select check_name, n from dq_exceptions").fetchall())
    assert d["carrier_before_purchase"] == 166
    assert d["delivered_before_carrier"] == 23
    assert d["duplicate_review_id"] == 789
    assert d["orders_with_multiple_reviews"] == scalar(con, "select count(*) from review_one where n_reviews > 1")
    assert d["delivered_without_date"] == scalar(
        con, "select count(*) from raw_orders where order_status = 'delivered' and order_delivered_customer_date is null")
    assert d["multi_seller_orders"] == scalar(con, "select count(*) from order_fact where n_sellers > 1")
    assert d["multi_item_orders"] == scalar(con, "select count(*) from order_fact where n_items > 1")
