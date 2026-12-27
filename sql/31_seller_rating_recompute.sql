-- D7 (reference/contract.md). seller_rating_recompute: what each seller's shown rating would be
-- if the late orders it handed over on time did not count.
-- Sample: D3 orders with exactly one seller (multi-seller orders never enter seller metrics, D2)
-- and a non-NULL carrier handover timestamp, so every late order in the sample has a fault label.
-- One row per seller with n >= 30 such reviewed orders.
--   raw_mean    = the mean review score as it stands (the number a buyer would see if the shown
--                 rating is a raw mean)
--   adj_<def>   = the same mean after dropping that seller's carrier-side late orders under
--                 fault definition <def>
-- A seller's non-late orders and its seller-side late orders are kept in every column.
CREATE OR REPLACE VIEW seller_rating_recompute AS
SELECT
    a.seller_id,
    count(*) AS n,
    avg(a.review_score) AS raw_mean,
    avg(a.review_score) FILTER (WHERE f.fault_strict IS DISTINCT FROM 'carrier') AS adj_strict,
    avg(a.review_score) FILTER (WHERE f.fault_default IS DISTINCT FROM 'carrier') AS adj_default,
    avg(a.review_score) FILTER (WHERE f.fault_lenient IS DISTINCT FROM 'carrier') AS adj_lenient
FROM analysis_orders a
LEFT JOIN late_fault f USING (order_id)
WHERE a.n_sellers = 1 AND a.carrier_ts IS NOT NULL
GROUP BY a.seller_id
HAVING count(*) >= 30;
