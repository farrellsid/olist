"""Unit test for D1's tie-break (reference/contract.md), run through the actual sql/11_review_one.sql
text on a tiny synthetic raw_reviews table: latest answer wins; ties -> latest creation date,
then the largest review_id (string order)."""
from __future__ import annotations

import duckdb

from olist import paths

SQL = (paths.SQL / "11_review_one.sql").read_text(encoding="utf-8")


def _build(rows):
    con = duckdb.connect()
    con.execute("create table raw_reviews (review_id varchar, order_id varchar, review_score integer, "
                "review_creation_date timestamp, review_answer_timestamp timestamp)")
    con.executemany("insert into raw_reviews values (?, ?, ?, ?, ?)", rows)
    con.execute(SQL)
    return con


def test_latest_answer_wins():
    con = _build([
        ("r1", "o1", 1, "2018-01-01", "2018-01-02"),
        ("r2", "o1", 5, "2018-01-01", "2018-01-05"),  # latest answer: this one wins
    ])
    row = con.execute("select review_id, review_score, n_reviews from review_one where order_id = 'o1'").fetchone()
    assert row == ("r2", 5, 2)


def test_tie_answer_breaks_on_creation_date():
    con = _build([
        ("r1", "o1", 1, "2018-01-01", "2018-01-05"),
        ("r2", "o1", 5, "2018-01-03", "2018-01-05"),  # same answer time, later creation date wins
    ])
    row = con.execute("select review_id, review_score from review_one where order_id = 'o1'").fetchone()
    assert row == ("r2", 5)


def test_tie_answer_and_creation_breaks_on_largest_review_id():
    con = _build([
        ("r1", "o1", 1, "2018-01-01", "2018-01-05"),
        ("r9", "o1", 5, "2018-01-01", "2018-01-05"),  # same answer and creation time, largest id wins
    ])
    row = con.execute("select review_id, review_score from review_one where order_id = 'o1'").fetchone()
    assert row == ("r9", 5)


def test_sent_date_and_answer_ts_and_n_reviews():
    con = _build([
        ("r1", "o1", 3, "2018-02-10", "2018-02-12"),
    ])
    row = con.execute(
        "select sent_date, answer_ts, n_reviews from review_one where order_id = 'o1'").fetchone()
    assert str(row[0]) == "2018-02-10"
    assert str(row[1]) == "2018-02-12 00:00:00"
    assert row[2] == 1
