-- D9 (reference/contract.md). padding_whatif: what-if a buyer were promised k extra days.
-- Every D3 order's days_late becomes days_late - k; the predicted score is read off the damage
-- curve (sql/22_damage_curve.sql) at that shifted, clamped day. mean_pred_score_cap7 holds the
-- curve at its d = 7 value for every d > 7 (the "credible part" rule: the curve
-- past day 7 is thin and the memo should not lean on it). This treats the curve as causal
-- (descriptive what-if, not a causal estimate). It runs over the full D3 sample, not
-- the seller-fairness subsample.
CREATE OR REPLACE VIEW padding_whatif AS
WITH ks AS (
    SELECT unnest(range(0, 8)) AS k
),
shifted AS (
    SELECT
        ks.k,
        a.customer_state,
        a.purchase_month IN ('2017-11', '2018-02', '2018-03') AS high_late_month,
        a.days_late,
        GREATEST(LEAST(a.days_late - ks.k, 20), -30) AS d,
        LEAST(GREATEST(LEAST(a.days_late - ks.k, 20), -30), 7) AS d_cap7
    FROM analysis_orders a
    CROSS JOIN ks
)
SELECT
    s.k,
    s.customer_state,
    s.high_late_month,
    COUNT(*) AS n,
    AVG(dc.mean_score) AS mean_pred_score,
    AVG(dc7.mean_score) AS mean_pred_score_cap7,
    AVG(GREATEST(s.days_late - s.k, 0)) AS exp_days_late,
    AVG((s.days_late - s.k >= 1)::INT) AS late_share
FROM shifted s
JOIN damage_curve dc ON dc.d = s.d
JOIN damage_curve dc7 ON dc7.d = s.d_cap7
GROUP BY 1, 2, 3;
