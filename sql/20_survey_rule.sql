-- D4 (reference/contract.md). survey_rule: reconstructs Olist's hidden survey-send rule.
--
-- The satisfaction-survey email date (review_one.sent_date, from review_creation_date, D1) is
-- not simply "the day after delivery". Two candidate trigger dates compete, and the data is
-- consistent with Olist firing on whichever comes first:
--   1. date(delivered) + 1 day  -- the ordinary "day after the parcel arrives" trigger
--   2. est_date + 2 days        -- a backstop that fires 2 days after the PROMISED date even if
--                                  the parcel still hasn't arrived, so a very late order's survey
--                                  is not delayed indefinitely waiting on delivery
-- rule_date = least(candidate 1, candidate 2) matches the actual sent_date exactly for 92.60% of
-- analysis_orders (within 1 day for 97.46%, tested in tests/acceptance/test_timing.py) -- this is
-- recovered business logic, not a guessed formula.
CREATE OR REPLACE VIEW survey_rule AS
WITH r AS (
    SELECT
        order_id,
        days_late,
        sent_date,
        LEAST(date(delivered_ts) + 1, est_date + 2) AS rule_date
    FROM analysis_orders
)
SELECT
    order_id,
    days_late,
    rule_date,
    sent_date,
    date_diff('day', rule_date, sent_date) AS diff_days
FROM r;
