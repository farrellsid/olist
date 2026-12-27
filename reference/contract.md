# Definitions and view contract (2026-12-26)

Binding for every module. The acceptance tests in `tests/acceptance/` check these definitions
against numbers re-derived from the pinned data with a separate scratch implementation in DuckDB
(2026-12-26). Never change a definition to make a number move.

Day arithmetic: `date(x)` means `CAST(x AS DATE)`; day differences use `date_diff('day', a, b)` = b − a.

## D1. Review per order (`review_one`)
Olist has 99,224 review rows over 98,673 orders and 789 `review_id` values used more than once.
Keep **one review per order**: the row with the latest `review_answer_timestamp`; ties broken by
latest `review_creation_date`, then the largest `review_id` (string order). `n_reviews` = review
rows the order had.
- `sent_date` = `date(review_creation_date)`: per the Kaggle data dictionary this is the date the
  satisfaction survey was **sent**, not when the customer wrote it.
- `answer_ts` = `review_answer_timestamp`: when the customer answered. This is "when the review
  was written".

## D2. Order grain (`order_fact`, one row per order, all 99,441 orders)
- `n_items` = item rows; `n_sellers` = distinct sellers; `seller_id` = the seller when
  `n_sellers = 1`, else NULL (multi-seller orders never enter seller metrics).
- `shipping_limit_ts` = **max** `shipping_limit_date` over the order's items (the seller's
  deadline to hand the order to the carrier).
- `est_date` = `date(order_estimated_delivery_date)` (the promised date shown to the buyer).
- `days_late` = `date_diff('day', est_date, date(order_delivered_customer_date))`, NULL when not
  delivered. 0 = delivered on the promised day (on time). Late means `days_late >= 1`.
- `promised_days` = `date_diff('day', date(purchase), est_date)`; `actual_days` =
  `date_diff('day', date(purchase), date(delivered))`.
- `price_total`, `freight_total` = sums over items; `main_category` = the English category of the
  item with the highest price (ties: lowest `order_item_id`), NULL if unknown.
- `distance_km` = haversine distance between the customer's and the seller's zip-prefix centroid
  (`geo_zip`: median lat and median lng per prefix over `raw_geolocation`, keeping only points
  inside Brazil's bounding box lat −34..6, lng −74..−34). NULL for multi-seller orders or a
  missing prefix. Earth radius 6371.0 km.

## D3. Analysis sample (`analysis_orders`)
`order_fact` rows with `order_status = 'delivered'` and a non-NULL delivered timestamp, inner-joined
to `review_one`. **95,824 orders, 6.66 % late.** Every headline number is on this sample unless a
definition below narrows it.

## D4. Survey-send rule (`survey_rule`)
`rule_date = least(date(delivered) + 1, est_date + 2)`; `diff_days = date_diff('day', rule_date,
sent_date)`. On D3: exact match 92.60 %, |diff| ≤ 1 for 97.46 %.

## D5. Written before arrival (`review_timing`)
`answered_before_arrival = answer_ts < delivered_ts` (timestamps, strict). On D3: 70.10 % of late
orders, 0.20 % of on-time orders.

## D6. Whose fault (`late_fault`)
Rows: D3 orders with `days_late >= 1` and a non-NULL carrier handover timestamp (6,380). The
handover is `order_delivered_carrier_date`. The late order is **carrier-side** when the seller
handed over by its deadline, under three definitions:
- strict: `carrier_ts <= shipping_limit_ts - INTERVAL 1 DAY`
- default: `carrier_ts <= shipping_limit_ts`
- lenient: `carrier_ts <= shipping_limit_ts + INTERVAL 1 DAY`
Otherwise `'seller'`. Carrier-side share: 61.85 % / 72.30 % / 79.89 %. Mean review default:
carrier-side 2.272, seller-side 2.266 (buyers do not distinguish).

## D7. Seller ratings recomputed (`seller_rating_recompute`)
Sample: D3 orders with `n_sellers = 1` and non-NULL `carrier_ts`. Per seller with **n ≥ 30** such
reviewed orders (614 sellers): `raw_mean` = mean score; `adj_<def>` = mean score after dropping that
seller's carrier-side late orders under definition `<def>`. 121 sellers have `raw_mean < 4.0`; of
them 44 / 48 / 53 reach ≥ 4.0 under strict / default / lenient. At 3.8: 51 below, 13 / 15 / 16
cross. Share of this sample's 1-star reviews that sit on carrier-side late orders: 24.2 % /
27.7 % / 30.5 %.

## D8. Damage curve (`damage_curve`)
On D3: `d = greatest(least(days_late, 20), -30)`; per d: `n`, `mean_score`, `one_star_share`.
Mean score: day 0 4.034, +1 3.732, +2 3.179, +3 2.683. 1-star share day 0 8.5 %, +1 13.0 %,
+2 27.4 %, +3 42.5 %, +5 55.3 %. OLS slope of score on days_late (order level): days −10..0:
−0.0253; days +1..+7: −0.3218.

## D9. Padding what-if (`padding_whatif`)
For k = 0..7 extra promised days, every D3 order's days late becomes `days_late − k`; predicted
score = `damage_curve.mean_score` at `greatest(least(days_late − k, 20), −30)`. Columns per
(k, customer_state, high_late_month): `n`, `mean_pred_score`, `mean_pred_score_cap7` (same but the
curve is held at its d = 7 value for every d > 7, the "credible part" rule),
`exp_days_late` = mean of `greatest(days_late − k, 0)`, `late_share` = share with
`days_late − k >= 1`. `high_late_month` = purchase month in {2017-11, 2018-02, 2018-03} (the
months the data shows at 12-19 % late; named for what they are, not "peak season"). Over all
rows (n-weighted), k = 0..3: mean_pred_score 4.1559 / 4.1751 / 4.1916 / 4.2060, exp_days_late
0.7004 / 0.6338 / 0.5758 / 0.5234, late_share 0.0666 / 0.0580 / 0.0524 / 0.0473. This is
descriptive: it treats the curve as causal, and the memo says so.

(On the D7 seller sample the same figures are 4.173 / 4.194 / 4.212 / 4.228. D9 uses the full
D3 sample: padding is a decision about all orders.)

## D10. Data-quality exceptions (`dq_exceptions`)
Columns `check_name`, `n`. Required checks, on all 99,441 orders unless stated:
`carrier_before_purchase` 166, `delivered_before_carrier` 23, `duplicate_review_id` 789 (review ids
used on more than one row), `orders_with_multiple_reviews` (orders with `n_reviews > 1`),
`delivered_without_date` (status delivered, NULL delivered timestamp), `multi_seller_orders` (1.30 %
of orders with items), `multi_item_orders` (9.94 %). Add others freely.

## D11. Kink estimator (`olist/kink.py`; tests/acceptance/test_kink.py is the contract)
Running variable r = days_late (integer). Cutoff c = 0.5 (between the promised day and the day
after). Bandwidth h (days): left support r ∈ {−h+1, …, 0}, right r ∈ {1, …, h}; donut drops
r ∈ {0, 1}. Triangular weights w = 1 − |r − c| / h. Weighted least squares of y on
[1, x, D, D·x] with x = r − c and D = 1[r ≥ 1]. jump = coef on D; kink = coef on D·x;
slope_left = coef on x; slope_right = slope_left + kink. Each estimate is a linear combination
a'y; se = sqrt(Σ a_i² e_i²) (EHW, residuals from the same fit). Honest CI (Armstrong-Kolesár
style, bounded second derivative |f''| ≤ M on each side): worst-case bias B = (M/2) Σ |a_i| x_i²
(B = 0 for slope_left); CI = est ± cv(B/se)·se, cv(t) = the 0.95 quantile of |N(t, 1)|.
M by rule of thumb: on each side fit a global quadratic of y on x (left r ∈ [−14, 0], right
r ∈ [1, 14]); M = max over sides of 2·|quadratic coefficient|; sensitivity at 0.5·M and 2·M.
Real data (M = 0.04831): kink at h = 3 / 5 / 7 = −0.467 / −0.412 / −0.353, honest CIs exclude 0;
donut kinks −0.530 / −0.359 / −0.295 with honest CIs that **include 0**. That is a real result,
not a bug to tune away.

## D12. What may be published (`tests/acceptance/test_publish.py`)
Demo files in `demo/data/` are aggregates or a minimal-column order table. Allowed columns for
any `.parquet` there: days_late, review_score, customer_state, purchase_month, high_late_month,
answered_before_arrival, fault_strict, fault_default, fault_lenient, seller_key, promised_days,
actual_days, main_category, distance_band. `seller_key` is a dense integer re-key (1..N, in order
of first appearance after sorting by a salted hash), never the Olist id. Never: any id, zip prefix,
city, lat/lng, timestamp, review title or comment text. Every page and data folder carries the
attribution in `reference/licence.md`. `demo/data/` total < 5 MB.

## Required views and columns (extra columns are fine; names and types are not negotiable)

| File | View | Required columns |
|---|---|---|
| `sql/10_geo_zip.sql` | `geo_zip` | zip_prefix, lat, lng |
| `sql/11_review_one.sql` | `review_one` | order_id, review_id, review_score, sent_date (DATE), answer_ts (TIMESTAMP), n_reviews |
| `sql/12_order_fact.sql` | `order_fact` | order_id, customer_unique_id, customer_state, seller_id, n_sellers, n_items, order_status, purchase_ts, carrier_ts, delivered_ts, est_date (DATE), shipping_limit_ts, promised_days, actual_days, days_late, price_total, freight_total, distance_km, main_category |
| `sql/13_analysis_orders.sql` | `analysis_orders` | every order_fact column + review_id, review_score, sent_date, answer_ts, n_reviews, is_late (BOOLEAN), purchase_month (VARCHAR 'YYYY-MM') |
| `sql/20_survey_rule.sql` | `survey_rule` | order_id, days_late, rule_date, sent_date, diff_days |
| `sql/21_review_timing.sql` | `review_timing` | order_id, days_late, is_late, answered_before_arrival |
| `sql/22_damage_curve.sql` | `damage_curve` | d, n, mean_score, one_star_share |
| `sql/23_dq_exceptions.sql` | `dq_exceptions` | check_name, n |
| `sql/30_late_fault.sql` | `late_fault` | order_id, seller_id, days_late, review_score, fault_strict, fault_default, fault_lenient ('carrier' or 'seller') |
| `sql/31_seller_rating_recompute.sql` | `seller_rating_recompute` | seller_id, n, raw_mean, adj_strict, adj_default, adj_lenient |
| `sql/40_padding_whatif.sql` | `padding_whatif` | k, customer_state, high_late_month, n, mean_pred_score, mean_pred_score_cap7, exp_days_late, late_share |

Further views (heterogeneity, demo exports) take numbers 50-89. Every view in `sql/` must be
named in at least one test file (`tests/unit/test_sql_views_named.py`).
