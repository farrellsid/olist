# Whose fault was the delay, and what the seller ratings look like without it

Source: `results/fault.json`, built by `python -m olist.fault build` from `sql/30_late_fault.sql` and `sql/31_seller_rating_recompute.sql` (definitions D6 and D7 in `reference/contract.md`).

## What this is

Of the 6,381 late orders in the analysis sample, 6,380 have a carrier handover timestamp and can be split by whose deadline was missed; the remaining 1 order has no handover timestamp and is left out rather than given a fault with no evidence. A late order is **carrier-side** when the seller handed the parcel to the carrier by its own deadline (the order's latest `shipping_limit_date`) and the rest of the delay happened after that, and **seller-side** when it did not. The three definitions differ only in a one-day grace around the deadline.

This is descriptive. It says who was late against the deadline recorded in this data, not who caused the delay, and the handover timestamp is the only evidence behind it.

## Carrier-side share, and the review either way

| Definition | Handover rule | Carrier-side share | Mean review, carrier-side | Mean review, seller-side |
|---|---|---|---|---|
| strict | handover at least a day before the deadline | 61.8 % (3,946 orders) | 2.221 | 2.350 |
| default | handover by the deadline | 72.3 % (4,613 orders) | 2.272 | 2.266 |
| lenient | handover up to a day after the deadline | 79.9 % (5,097 orders) | 2.283 | 2.219 |

The two means are the point. Under the default definition they are the same to within 0.006 stars (2.272 against 2.266); under the other two the gap is at most 0.13 stars, and it does not run the way a buyer who knew whose fault it was would make it run. Compare that with the gap between on-time and late orders overall: 4.29 against 2.27 stars (`results/fault.json`, `sample`). In this data the review does not distinguish whose deadline was missed, so the rating a buyer sees carries the carrier's delay as if it were the seller's.

## Seller ratings recomputed

Sample: 94,562 single-seller orders with a handover timestamp; 614 sellers have at least 30 of them. `raw_mean` is the mean review score as it stands; `adj_<definition>` drops that seller's carrier-side late orders and keeps everything else.

| Definition | Sellers below 4.0 | Reach 4.0 | Sellers below 3.8 | Reach 3.8 | Median adj − raw | p90 adj − raw | Share of 1-star reviews on carrier-side late orders |
|---|---|---|---|---|---|---|---|
| strict | 121 | 44 | 51 | 13 | +0.066 | +0.192 | 24.2 % (2,156 of 8,902) |
| default | 121 | 48 | 51 | 15 | +0.078 | +0.207 | 27.7 % (2,468 of 8,902) |
| lenient | 121 | 53 | 51 | 16 | +0.088 | +0.230 | 30.5 % (2,712 of 8,902) |

Under the default definition 48 of the 121 sellers below 4.0 reach 4.0 or above, and 15 of the 51 below 3.8 reach 3.8. The range across the three definitions is 44-53 at 4.0 and 13-16 at 3.8. Most sellers barely move: the median seller gains +0.08 stars and the 90th percentile +0.21.

## Sensitivity: the minimum-reviews threshold

D7 fixes the threshold at 30 reviews. At 20 and 50 the counts below are reported, not picked: a lower threshold adds small sellers whose mean moves on a few reviews, a higher one keeps only well-measured sellers.

| Minimum reviews | Sellers | Below 4.0 | Reach 4.0 (strict / default / lenient) | Below 3.8 | Reach 3.8 (strict / default / lenient) |
|---|---|---|---|---|---|
| 20 | 784 | 158 | 62 / 66 / 72 | 65 | 17 / 21 / 23 |
| 30 (D7) | 614 | 121 | 44 / 48 / 53 | 51 | 13 / 15 / 16 |
| 50 | 411 | 77 | 29 / 31 / 33 | 30 | 9 / 9 / 9 |

## Guardrail for the memo

Counter-risk if a marketplace acts on this: the handover timestamp is the thing that decides fault, so a seller that can write its own handover scan can move its own rating. Guardrail: only a carrier-scanned handover counts; a seller-entered or missing scan is treated as seller-side (in this data 1 late order has no handover timestamp at all and is left out entirely). This is also why the three definitions are reported together: the 1-day grace is the only parameter, and the crossings move 44 -> 48 -> 53 across it.

## Limits

- Descriptive. Nothing here estimates what a delay does to a review; it only re-counts the reviews a seller is charged for.
- `shipping_limit_date` is read as the seller's handover deadline. That reading is the whole fairness argument; it matches the Kaggle data dictionary's wording (checked 2026-12-26, `results/headline.md`).
- Multi-seller orders (about 1.3 % of orders) are out of the seller recompute by definition, and orders with no handover timestamp are out of the fault split.
- A rating a marketplace actually shows may already be adjusted; the claim here is about a raw mean of review scores.

Histogram of seller counts per 0.1-star bin, raw and adjusted, is in `results/fault.json` under `histogram` (for the demo's on/off toggle).
