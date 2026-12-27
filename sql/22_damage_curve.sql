-- D8 (reference/contract.md). damage_curve: review score and 1-star share per day of lateness,
-- clamped to d in [-30, 20] so a handful of extreme outliers don't each get their own empty-ish
-- bin. This is the dose-response curve the kink estimator (olist/kink.py) fits a line to on either side of 0.
CREATE OR REPLACE VIEW damage_curve AS
SELECT
    GREATEST(LEAST(days_late, 20), -30) AS d,
    COUNT(*) AS n,
    AVG(review_score) AS mean_score,
    AVG((review_score = 1)::INT) AS one_star_share
FROM analysis_orders
GROUP BY 1;
