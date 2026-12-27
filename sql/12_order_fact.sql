-- D2 (reference/contract.md). order_fact: one row per order (all 99,441), items rolled up to
-- order grain before any join (an item-level join before aggregation double-counts multi-item
-- orders). Multi-seller orders get seller_id NULL and distance_km NULL.
CREATE OR REPLACE VIEW order_fact AS
WITH items_agg AS (
    SELECT
        order_id,
        COUNT(*) AS n_items,
        COUNT(DISTINCT seller_id) AS n_sellers,
        MAX(seller_id) AS any_seller_id,
        MAX(shipping_limit_date) AS shipping_limit_ts,
        SUM(price) AS price_total,
        SUM(freight_value) AS freight_total
    FROM raw_items
    GROUP BY order_id
),
item_cat AS (
    SELECT
        order_id,
        product_id,
        ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY price DESC, order_item_id ASC) AS rn
    FROM raw_items
),
main_cat AS (
    SELECT ic.order_id, t.product_category_name_english AS main_category
    FROM item_cat ic
    LEFT JOIN raw_products p ON p.product_id = ic.product_id
    LEFT JOIN raw_category_translation t ON t.product_category_name = p.product_category_name
    WHERE ic.rn = 1
),
cust AS (
    SELECT o.order_id, c.customer_unique_id, c.customer_state, c.customer_zip_code_prefix
    FROM raw_orders o
    JOIN raw_customers c ON c.customer_id = o.customer_id
)
SELECT
    o.order_id,
    cust.customer_unique_id,
    cust.customer_state,
    CASE WHEN COALESCE(ia.n_sellers, 0) = 1 THEN ia.any_seller_id ELSE NULL END AS seller_id,
    COALESCE(ia.n_sellers, 0) AS n_sellers,
    COALESCE(ia.n_items, 0) AS n_items,
    o.order_status,
    o.order_purchase_timestamp AS purchase_ts,
    o.order_delivered_carrier_date AS carrier_ts,
    o.order_delivered_customer_date AS delivered_ts,
    CAST(o.order_estimated_delivery_date AS DATE) AS est_date,
    ia.shipping_limit_ts,
    date_diff('day', CAST(o.order_purchase_timestamp AS DATE), CAST(o.order_estimated_delivery_date AS DATE)) AS promised_days,
    date_diff('day', CAST(o.order_purchase_timestamp AS DATE), CAST(o.order_delivered_customer_date AS DATE)) AS actual_days,
    date_diff('day', CAST(o.order_estimated_delivery_date AS DATE), CAST(o.order_delivered_customer_date AS DATE)) AS days_late,
    ia.price_total,
    ia.freight_total,
    CASE WHEN COALESCE(ia.n_sellers, 0) = 1 THEN
        6371.0 * 2 * ASIN(SQRT(
            POWER(SIN(RADIANS(sg.lat - cg.lat) / 2), 2) +
            COS(RADIANS(cg.lat)) * COS(RADIANS(sg.lat)) *
            POWER(SIN(RADIANS(sg.lng - cg.lng) / 2), 2)
        ))
    ELSE NULL END AS distance_km,
    main_cat.main_category
FROM raw_orders o
JOIN cust ON cust.order_id = o.order_id
LEFT JOIN items_agg ia ON ia.order_id = o.order_id
LEFT JOIN main_cat ON main_cat.order_id = o.order_id
LEFT JOIN raw_sellers s ON s.seller_id = ia.any_seller_id
LEFT JOIN geo_zip cg ON cg.zip_prefix = cust.customer_zip_code_prefix
LEFT JOIN geo_zip sg ON sg.zip_prefix = s.seller_zip_code_prefix;
