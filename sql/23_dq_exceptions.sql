-- D10 (reference/contract.md). dq_exceptions: anti-joins and impossible timestamp sequences
-- across order_fact / raw_orders / raw_reviews / review_one, named as exception counts instead
-- of being silently dropped by a join. Checks run over all 99,441 orders unless noted.
--
-- Two extra checks beyond the contract's required list:
-- zero_item_orders names how many order_fact rows the "n_items/n_sellers = 0, not NULL"
-- decision actually affects; delivered_without_review names the gap between delivered orders
-- (this view's population) and analysis_orders (D3, inner-joined to review_one), i.e. delivered
-- orders Olist never got a review for.
CREATE OR REPLACE VIEW dq_exceptions AS
SELECT 'carrier_before_purchase' AS check_name, COUNT(*) AS n
FROM order_fact
WHERE carrier_ts IS NOT NULL AND carrier_ts < purchase_ts

UNION ALL
SELECT 'delivered_before_carrier', COUNT(*)
FROM order_fact
WHERE delivered_ts IS NOT NULL AND carrier_ts IS NOT NULL AND delivered_ts < carrier_ts

UNION ALL
SELECT 'duplicate_review_id', COUNT(*)
FROM (SELECT review_id FROM raw_reviews GROUP BY 1 HAVING COUNT(*) > 1)

UNION ALL
SELECT 'orders_with_multiple_reviews', COUNT(*)
FROM review_one
WHERE n_reviews > 1

UNION ALL
SELECT 'delivered_without_date', COUNT(*)
FROM raw_orders
WHERE order_status = 'delivered' AND order_delivered_customer_date IS NULL

UNION ALL
SELECT 'multi_seller_orders', COUNT(*)
FROM order_fact
WHERE n_sellers > 1

UNION ALL
SELECT 'multi_item_orders', COUNT(*)
FROM order_fact
WHERE n_items > 1

UNION ALL
SELECT 'zero_item_orders', COUNT(*)
FROM order_fact
WHERE n_items = 0

UNION ALL
SELECT 'delivered_without_review', COUNT(*)
FROM order_fact
WHERE order_status = 'delivered' AND delivered_ts IS NOT NULL
  AND order_id NOT IN (SELECT order_id FROM review_one);
