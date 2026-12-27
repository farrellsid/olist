-- D5 (reference/contract.md). review_timing: was the review answered (answer_ts, when the
-- customer actually wrote it) before the parcel physically arrived (delivered_ts)? Strict
-- timestamp comparison, not the sent_date used by survey_rule.
CREATE OR REPLACE VIEW review_timing AS
SELECT
    order_id,
    days_late,
    is_late,
    (answer_ts < delivered_ts) AS answered_before_arrival
FROM analysis_orders;
