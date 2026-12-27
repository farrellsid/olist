# Data profile (built from SQL over the views)

## Row counts

| table/view | rows |
|---|---|
| raw_orders | 99441 |
| raw_items | 112650 |
| raw_reviews | 99224 |
| raw_customers | 99441 |
| raw_sellers | 3095 |
| raw_products | 32951 |
| raw_geolocation | 1000163 |
| raw_category_translation | 71 |
| analysis_orders | 95824 |
| geo_zip | 19010 |
| order_fact | 99441 |
| review_one | 98673 |

## order_status counts (order_fact)

| order_status | n |
|---|---|
| delivered | 96478 |
| shipped | 1107 |
| canceled | 625 |
| unavailable | 609 |
| invoiced | 314 |
| processing | 301 |
| created | 5 |
| approved | 2 |

## Analysis sample (analysis_orders, D3)

- n = 95824
- late share = 0.0666

## Reviews

- review rows: 99224
- distinct orders reviewed: 98673
- review_id values used more than once: 789

## Missing timestamps per column

| column | n missing |
|---|---|
| raw_orders.order_purchase_timestamp | 0 |
| raw_orders.order_approved_at | 160 |
| raw_orders.order_delivered_carrier_date | 1783 |
| raw_orders.order_delivered_customer_date | 2965 |
| raw_orders.order_estimated_delivery_date | 0 |
| raw_items.shipping_limit_date | 0 |
| raw_reviews.review_creation_date | 0 |
| raw_reviews.review_answer_timestamp | 0 |

## Purchase months covered (order_fact)

| month | n |
|---|---|
| 2016-09 | 4 |
| 2016-10 | 324 |
| 2016-12 | 1 |
| 2017-01 | 800 |
| 2017-02 | 1780 |
| 2017-03 | 2682 |
| 2017-04 | 2404 |
| 2017-05 | 3700 |
| 2017-06 | 3245 |
| 2017-07 | 4026 |
| 2017-08 | 4331 |
| 2017-09 | 4285 |
| 2017-10 | 4631 |
| 2017-11 | 7544 |
| 2017-12 | 5673 |
| 2018-01 | 7269 |
| 2018-02 | 6728 |
| 2018-03 | 7211 |
| 2018-04 | 6939 |
| 2018-05 | 6873 |
| 2018-06 | 6167 |
| 2018-07 | 6292 |
| 2018-08 | 6512 |
| 2018-09 | 16 |
| 2018-10 | 4 |

- sparse 2016 months (few orders, early pilot): ['2016-09', '2016-10', '2016-12']
- 2018-09+ tail (data collection window ends): ['2018-09', '2018-10']

## Licence

Data: Brazilian E-Commerce Public Dataset by Olist (Kaggle, olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0. Derived tables are shared under the same licence. Not affiliated with or endorsed by Olist.

## Dictionary semantics we rely on

(checked against the Kaggle data dictionary on 2026-12-26; see `results/headline.md`)

- `sent_date` (review_one, from `review_creation_date`): the date the satisfaction survey was **sent** to the buyer, not when the buyer wrote the review.
- `answer_ts` (review_one, from `review_answer_timestamp`): when the buyer **answered** the survey, i.e. when the review was written.
- `shipping_limit_ts` (order_fact, from `shipping_limit_date`): the **seller's deadline** to hand the order to the carrier, not a delivery promise shown to the buyer.

