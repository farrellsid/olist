"""late_fault and seller_rating_recompute (contract D6, D7)."""
import pytest

from tests.acceptance._db import cols, need_sql, scalar


@pytest.fixture(scope="module", autouse=True)
def _built():
    need_sql("late_fault", "seller_rating_recompute")


def test_late_fault(con):
    assert {"order_id", "seller_id", "days_late", "review_score", "fault_strict", "fault_default",
            "fault_lenient"} <= cols(con, "late_fault")
    assert scalar(con, "select count(*) from late_fault") == 6380
    assert scalar(con, "select min(days_late) from late_fault") == 1
    for d, share in [("strict", 0.61850), ("default", 0.72304), ("lenient", 0.79890)]:
        assert scalar(con, f"select count(*) from late_fault where fault_{d} not in ('carrier', 'seller')") == 0
        assert scalar(con, f"select avg((fault_{d} = 'carrier')::int) from late_fault") == pytest.approx(share, abs=5e-5)
    m = dict(con.execute("select fault_default, avg(review_score) from late_fault group by 1").fetchall())
    assert m["carrier"] == pytest.approx(2.2716, abs=1e-4)
    assert m["seller"] == pytest.approx(2.2660, abs=1e-4)
    # nested definitions: strict carrier-side implies default implies lenient
    assert scalar(con, "select count(*) from late_fault where fault_strict = 'carrier' and fault_default = 'seller'") == 0
    assert scalar(con, "select count(*) from late_fault where fault_default = 'carrier' and fault_lenient = 'seller'") == 0


def test_seller_recompute(con):
    assert {"seller_id", "n", "raw_mean", "adj_strict", "adj_default", "adj_lenient"} <= cols(con, "seller_rating_recompute")
    assert scalar(con, "select count(*) from seller_rating_recompute") == 614
    assert scalar(con, "select min(n) from seller_rating_recompute") >= 30
    assert scalar(con, "select count(*) from seller_rating_recompute where raw_mean < 4.0") == 121
    assert scalar(con, "select count(*) from seller_rating_recompute where raw_mean < 3.8") == 51
    for d, c40, c38 in [("strict", 44, 13), ("default", 48, 15), ("lenient", 53, 16)]:
        assert scalar(con, f"select count(*) from seller_rating_recompute where raw_mean < 4.0 and adj_{d} >= 4.0") == c40
        assert scalar(con, f"select count(*) from seller_rating_recompute where raw_mean < 3.8 and adj_{d} >= 3.8") == c38
    med = scalar(con, "select median(adj_default - raw_mean) from seller_rating_recompute")
    assert med == pytest.approx(0.0780, abs=1e-4)


def test_one_star_share_on_carrier_late(con):
    # share of the D7 sample's 1-star reviews that sit on carrier-side late orders
    for d, share in [("strict", 0.24219), ("default", 0.27724), ("lenient", 0.30465)]:
        got = scalar(con, f"""
            select sum(case when f.fault_{d} = 'carrier' then 1 else 0 end)::double / count(*)
            from analysis_orders a left join late_fault f using (order_id)
            where a.review_score = 1 and a.n_sellers = 1 and a.carrier_ts is not null""")
        assert got == pytest.approx(share, abs=5e-5)
