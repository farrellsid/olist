-- D3 (reference/contract.md). analysis_orders: delivered order_fact rows (non-NULL delivered
-- timestamp), inner-joined to review_one. The sample every headline number is on.
CREATE OR REPLACE VIEW analysis_orders AS
SELECT
    of.*,
    r.review_id,
    r.review_score,
    r.sent_date,
    r.answer_ts,
    r.n_reviews,
    (of.days_late >= 1) AS is_late,
    strftime(of.purchase_ts, '%Y-%m') AS purchase_month
FROM order_fact of
JOIN review_one r ON r.order_id = of.order_id
WHERE of.order_status = 'delivered' AND of.delivered_ts IS NOT NULL;
