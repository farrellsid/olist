-- Slope heterogeneity. slope_inputs: order-level inputs for
-- olist/hetero.py's by-state / by-category / by-distance-band slope and kink map. distance_band
-- buckets distance_km (order_fact, contract D2) into four bands; NULL distance (multi-seller
-- orders, per D2) stays NULL rather than being forced into a band.
CREATE OR REPLACE VIEW slope_inputs AS
SELECT
    order_id,
    days_late,
    review_score,
    customer_state,
    main_category,
    CASE
        WHEN distance_km IS NULL THEN NULL
        WHEN distance_km < 300 THEN '<300'
        WHEN distance_km < 800 THEN '300-800'
        WHEN distance_km < 1500 THEN '800-1500'
        ELSE '>=1500'
    END AS distance_band
FROM analysis_orders;
