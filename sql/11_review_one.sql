-- D1 (reference/contract.md). review_one: one row per order, the latest answer; ties broken by
-- latest creation date, then the largest review_id (string order). n_reviews = rows the order had.
CREATE OR REPLACE VIEW review_one AS
WITH ranked AS (
    SELECT
        order_id,
        review_id,
        review_score,
        CAST(review_creation_date AS DATE) AS sent_date,
        review_answer_timestamp AS answer_ts,
        COUNT(*) OVER (PARTITION BY order_id) AS n_reviews,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY review_answer_timestamp DESC NULLS LAST,
                     review_creation_date DESC NULLS LAST,
                     review_id DESC
        ) AS rn
    FROM raw_reviews
)
SELECT order_id, review_id, review_score, sent_date, answer_ts, n_reviews
FROM ranked
WHERE rn = 1;
