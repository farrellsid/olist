-- D6 (reference/contract.md). late_fault: for every late analysis order (days_late >= 1) that
-- has a carrier handover timestamp, did the seller hand the parcel over by its own deadline?
-- The deadline is shipping_limit_ts (D2: the max shipping_limit_date over the order's items);
-- the handover is carrier_ts (order_delivered_carrier_date).
--   'carrier' = the seller met its deadline, so the remaining delay happened after handover
--   'seller'  = it did not
-- Three definitions with a symmetric one-day grace, nested by construction:
-- strict carrier-side implies default implies lenient. Orders with no handover timestamp are
-- left out rather than assigned a fault with no evidence. Descriptive, not causal: this says
-- who was late against the deadline in the data, not who caused the delay.
CREATE OR REPLACE VIEW late_fault AS
SELECT
    order_id,
    seller_id,
    days_late,
    review_score,
    CASE WHEN carrier_ts <= shipping_limit_ts - INTERVAL 1 DAY
         THEN 'carrier' ELSE 'seller' END AS fault_strict,
    CASE WHEN carrier_ts <= shipping_limit_ts
         THEN 'carrier' ELSE 'seller' END AS fault_default,
    CASE WHEN carrier_ts <= shipping_limit_ts + INTERVAL 1 DAY
         THEN 'carrier' ELSE 'seller' END AS fault_lenient
FROM analysis_orders
WHERE days_late >= 1 AND carrier_ts IS NOT NULL;
