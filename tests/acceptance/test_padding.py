"""padding_whatif (contract D9)."""
import pytest

from tests.acceptance._db import cols, need_sql, scalar


@pytest.fixture(scope="module", autouse=True)
def _built():
    need_sql("padding_whatif")


def test_columns_and_grid(con):
    assert {"k", "customer_state", "high_late_month", "n", "mean_pred_score", "mean_pred_score_cap7",
            "exp_days_late", "late_share"} <= cols(con, "padding_whatif")
    assert sorted(r[0] for r in con.execute("select distinct k from padding_whatif").fetchall()) == list(range(8))
    for k in range(8):
        assert scalar(con, f"select sum(n) from padding_whatif where k = {k}") == 95824
    assert scalar(con, "select count(distinct customer_state) from padding_whatif") == 27


@pytest.mark.parametrize("k, score, edl, late", [
    (0, 4.1559, 0.7004, 0.0666), (1, 4.1751, 0.6338, 0.0580),
    (2, 4.1916, 0.5758, 0.0524), (3, 4.2060, 0.5234, 0.0473),
])
def test_overall(con, k, score, edl, late):
    s, e, l = con.execute(f"""select sum(n * mean_pred_score) / sum(n), sum(n * exp_days_late) / sum(n),
                              sum(n * late_share) / sum(n) from padding_whatif where k = {k}""").fetchone()
    assert s == pytest.approx(score, abs=1e-4)
    assert e == pytest.approx(edl, abs=1e-4)
    assert l == pytest.approx(late, abs=1e-4)


def test_k0_matches_sample(con):
    # with k = 0 the predicted mean equals the observed mean over the clipped curve
    assert scalar(con, "select sum(n * mean_pred_score) / sum(n) from padding_whatif where k = 0") == pytest.approx(
        scalar(con, "select avg(review_score) from analysis_orders"), abs=1e-9)


@pytest.mark.parametrize("k, cap7", [(0, 4.16211), (1, 4.18067), (2, 4.19659), (3, 4.21057), (7, 4.24790)])
def test_cap7(con, k, cap7):
    # the curve held at its day-7 value for d > 7 (contract D9)
    got = scalar(con, f"select sum(n * mean_pred_score_cap7) / sum(n) from padding_whatif where k = {k}")
    assert got == pytest.approx(cap7, abs=1e-4)


def test_states_and_high_late_months(con):
    sp = scalar(con, "select sum(n * late_share) / sum(n) from padding_whatif where k = 0 and customer_state = 'SP'")
    rj = scalar(con, "select sum(n * late_share) / sum(n) from padding_whatif where k = 0 and customer_state = 'RJ'")
    assert sp == pytest.approx(0.044, abs=5e-4) and rj == pytest.approx(0.119, abs=5e-4)
    hl = dict(con.execute("""select high_late_month, sum(n * late_share) / sum(n) from padding_whatif
                             where k = 0 group by 1""").fetchall())
    assert hl[True] > 0.14 and hl[False] < 0.06
