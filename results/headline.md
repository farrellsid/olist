# Headline numbers

Every number the README and the memo quote, with the file it comes from. Built by
`python -m olist.headline`; every value is read from the results file named beside it,
or from the SQL in `olist/headline.py` over `analysis_orders` (contract D3).
Descriptive of this data: Olist, Brazil, 2016-2018.

## 1. Numbers

| number | value | source | note |
|---|---|---|---|
| Analysis sample (contract D3) | 95,824 delivered, reviewed orders | `olist/headline.py SQL over analysis_orders; contract D3` |  |
| Late share | 6.66 % | `olist/headline.py SQL over analysis_orders; also padding.json overall k=0 late_share` |  |
| Mean score, days 0 / +1 / +2 / +3 | 4.034 / 3.732 / 3.179 / 2.683 | `results/timing.json by_days_late` |  |
| 1-star share, days 0 / +1 / +2 / +3 | 8.5 % / 13.0 % / 27.4 % / 42.5 % | `results/timing.json by_days_late` |  |
| 1-star share, day +5 | 55.3 % | `results/timing.json by_days_late` |  |
| Slope after the promise (OLS, days +1..+7) | -0.3218 stars/day (n = 3,600) | `olist/headline.py SQL over analysis_orders; contract D8` |  |
| Slope before the promise (OLS, days -10..0) | -0.0253 stars/day (n = 32,538) | `olist/headline.py SQL over analysis_orders; also baselines.json piecewise.days_neg10_0 and padding.json left_side` |  |
| Piecewise slopes, days 1-3 / 4-6 / 7-14 | -0.5262 / -0.3430 / -0.0316 | `results/baselines.json piecewise` | most of the damage is in the first few late days, then it flattens |
| Reviews answered before the parcel arrived (late orders) | 70.10 % | `results/timing.json review_timing` |  |
| Same, on-time orders | 0.20 % | `results/timing.json review_timing` |  |
| Survey-send rule min(delivered+1, promise+2): exact / within 1 day | 92.60 % / 97.46 % | `results/timing.json survey_rule` |  |
| Carrier-side share of late orders, strict / default / lenient | 61.85 % / 72.30 % / 79.89 % | `results/fault.json carrier_share` |  |
| Mean review, carrier-side vs seller-side late (default) | 2.2716 vs 2.2660 | `results/fault.json mean_score_by_fault` |  |
| Sellers crossing 4.0 (of 121 below it, 614 sellers at n >= 30) | 44 / 48 / 53 | `results/fault.json crossings` | the range across the three fault rules is 44-53 |
| Sellers crossing 3.8 (of 51 below it) | 13 / 15 / 16 | `results/fault.json crossings` | so 4.0 is not the only line shown |
| Share of 1-star reviews sitting on carrier-side late orders | 24.2 % / 27.7 % / 30.5 % | `results/fault.json one_star_share_carrier_late` |  |
| Seller rating, adjusted minus raw: median / p90 (default) | +0.078 / +0.207 | `results/fault.json adj_minus_raw` |  |
| Padding what-if, mean predicted score k = 0 / 1 / 2 / 3 | 4.1559 / 4.1751 / 4.1916 / 4.2060 | `results/padding.json overall` | on the full D3 sample (contract D9), because padding is a decision about every order. On the seller sample the levels are higher; the gain per extra day is the same, about +0.02 stars |
| Padding what-if, expected days late k = 0 / 1 / 2 / 3 | 0.700 / 0.634 / 0.576 / 0.523 | `results/padding.json overall` |  |
| Where lateness lives: SP | SP: late 4.4 %, expected days late 0.37, promise 19.8 d vs actual 8.69 d (2.28x) | `olist/headline.py SQL over analysis_orders; late share also in padding.json by_state` | actual days are on the D3 sample (delivered orders with a review) |
| Where lateness lives: RJ | RJ: late 11.9 %, expected days late 1.61, promise 27.0 d vs actual 15.17 d (1.78x) | `olist/headline.py SQL over analysis_orders` |  |
| Where lateness lives: north-east (AL, MA, SE, CE) | AL 20.8 %; MA 17.1 %; SE 15.0 %; CE 13.7 % | `olist/headline.py SQL over analysis_orders` |  |
| Padding break-even, most favourable row in the table at c = 1 % of sales | 20.4 % of sales per star (ES, high-lateness months) | `results/padding.json breakeven` | the labelled 0.5-2 % band is Fisher/Gallino/Xu, illustrative, never measured here. Even the most favourable state needs an implausible value per star |
| Kink at the promise, h = 3 / 5 / 7, no donut (honest 95 % CI at M = 0.04831) | -0.4672 [-0.7027, -0.2316] ; -0.4115 [-0.6711, -0.1520] ; -0.3533 [-0.6818, -0.0248] | `results/kink.json grid` | all three exclude 0 |
| Donut kink (days 0 and +1 dropped), h = 3 / 5 / 7, same M | -0.5302 [-1.1234, 0.0630] ; -0.3588 [-0.7869, 0.0693] ; -0.2953 [-0.7642, 0.1735] | `results/kink.json grid` | all three INCLUDE 0. At h = 5 the half-width is driven by the worst-case bias bound (0.359) and not by noise (se 0.042), because the donut extrapolates over the two dropped days. The point estimates hold (contract D11) |
| Jump at the promise, h = 5 | -0.1515 [-0.4866, 0.1836] | `results/kink.json jump` | includes 0 |
| Placebo kinks at -7 / -5 / -3 | -0.0389 [-0.2208, 0.1429] ; 0.0184 [-0.1769, 0.2138] ; 0.0166 [-0.1862, 0.2194] | `results/kink.json placebo` | all three are within 0.04 of zero and all three CIs include 0, at this M and at the on-time side's own M |
| Density break across the cutoff: day +1 / day 0 count ratio | 0.641 (the same-side day 0 / day -1 ratio is 0.883) | `results/baselines.json density` |  |
| Naive late vs on-time gap (the Kaggle-notebook number) | 4.2904 vs 2.2705 = 2.0199 stars | `results/baselines.json naive` |  |
| OLS with distance + state + category fixed effects, per late day | -0.0728 stars/day (HC1 se 0.0044) | `results/baselines.json ols_fe.late_days` | much smaller in magnitude than the kink because the FE and distance absorb part of the naive gap; the two are not comparable side by side without that sentence |
| Covariate balance: promised_days jump in the +-3-day window | 1.6377 [0.6237, 2.6517] | `results/baselines.json balance.covariates` | CAVEAT: this is the one covariate whose jump CI excludes 0. Its kink CI (-0.6849 [-1.4956, 0.1257]) includes 0, and the slope change is what the estimate rests on, so it does not undo the design, but it belongs in the limits |

## 2. Outside checks (2026-12-26)

**What does the Kaggle data dictionary say about shipping_limit_date and review_creation_date?**

- why it matters: The fairness finding rests on shipping_limit_date being the seller's deadline to hand the order to the carrier (contract D6), and the survey-timing finding rests on review_creation_date being when the survey was sent rather than when the buyer wrote (contract D1).
- answer: Kaggle dataset metadata, checked 2026-12-26: shipping_limit_date "Shows the seller shipping limit date for handling the order over to the logistic partner"; review_creation_date "Shows the date in which the satisfaction survey was sent to the customer". Both read as the contract assumes.

**Does prior public work already report any of these findings?**

- searches: "olist seller rating carrier fault"; "olist survey before delivery"; the ucazin.github.io Olist DuckDB portfolio
- answer: A regression kink at the promise date already exists (github.com/jeffreyfan920-web/olist_delivery_delay_rdd, about -0.287/day, level jump fragile), so the kink is not new and I do not claim it as new. The carrier-vs-seller late share appears descriptively in a Medium post (unconfirmed); nothing was found on its effect on seller ratings or threshold crossings. Reviews answered before delivery: not found. Not read: Research Square preprint rs-12143157. The search was not exhaustive.

**Does a large marketplace already set aside delivery-related feedback when the seller shipped on time?**

- answer: eBay's seller protection page says negative feedback is removed when "the carrier scan shows you shipped within your handling time, even if it arrives late" (ebay.com/help, id=4345). Amazon's and Mercado Livre's equivalents could only be sourced second-hand, so the memo cites eBay only.

