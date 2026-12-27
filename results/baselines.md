# Baselines, covariate balance, density break, piecewise slopes

Descriptive of this data. Numbers: `results/baselines.json`, built by
`python -m olist.baselines build` from `analysis_orders` (contract D3).

## 1. Naive gap

On-time mean score 4.2904 (n=89,443); late mean score 2.2705 (n=6,381); gap 2.0199 stars. This is the Kaggle-notebook number: no adjustment of any kind.

## 2. OLS with distance, state and category fixed effects

| regressor | n | n dropped | coef on lateness | se (HC1) | distance_km | distance_km^2 | r2 |
|---|---:|---:|---:|---:|---:|---:|---:|
| is_late (0/1) | 92,746 | 3,078 | -2.0105 | 0.0200 | -0.000143 | 0.00000003 | 0.1710 |
| late_days (dose) | 92,746 | 3,078 | -0.0728 | 0.0044 | -0.000123 | 0.00000002 | 0.0849 |

Rows dropped for a NULL distance_km or main_category: 3,078 of 95,824. The dose regressor (late_days) is the one that matters for the per-day cost story; is_late is a single step and is reported next to it for comparison. Not causal: distance and the fixed effects are controls here, not an identification strategy (that is what the kink in `olist.kink` is for).

## 3. Covariate balance in the kink's support window

days_late in [-2, 3] (h = 3 support, contract D11). Top-5 categories by order count: bed_bath_table, health_beauty, sports_leisure, computers_accessories, furniture_decor.

| covariate | M_rot | kink est | kink 95% CI | jump est | jump 95% CI |
|---|---:|---:|:--|---:|:--|
| distance_km | 4.85699 | -35.2691 | [-90.7579, 20.2197] | 19.4295 | [-55.8224, 94.6814] |
| freight_total | 0.06005 | -0.8598 | [-2.5542, 0.8345] | 2.4051 | [-0.0688, 4.8790] |
| price_total | 0.43097 | -12.5908 | [-27.3116, 2.1301] | 7.7298 | [-15.2752, 30.7347] |
| promised_days | 0.09503 | -0.6849 | [-1.4956, 0.1257] | 1.6377 | [0.6237, 2.6517] |
| sp_share | 0.00422 | 0.0434 | [-0.0005, 0.0873] | -0.0510 | [-0.1087, 0.0067] |
| category_share_bed_bath_table | 0.00041 | -0.0106 | [-0.0333, 0.0121] | 0.0216 | [-0.0129, 0.0561] |
| category_share_health_beauty | 0.00130 | -0.0020 | [-0.0250, 0.0210] | -0.0185 | [-0.0514, 0.0143] |
| category_share_sports_leisure | 0.00020 | 0.0278 | [0.0087, 0.0468] | -0.0247 | [-0.0515, 0.0020] |
| category_share_computers_accessories | 0.00030 | 0.0096 | [-0.0095, 0.0287] | -0.0039 | [-0.0320, 0.0242] |
| category_share_furniture_decor | 0.00005 | -0.0116 | [-0.0307, 0.0075] | 0.0084 | [-0.0206, 0.0374] |

A kink design's balance check is "no kink, and no jump, in the covariates": if orders just before and just after the promise differ in distance, freight, price, promised length or composition, the change in slope at the cutoff could be picking up a difference in who is in each group rather than a day of waiting. Each covariate gets its own rule-of-thumb M (contract D11); every covariate is reported, none is used to filter the sample.

## 4. Density break across the cutoff

Ratio of orders at day +1 to day 0: 0.6406; the same-side ratio the day before, day 0 to day -1: 0.8828.

Hypotheses, not findings, for any drop in order counts across the cutoff: carrier due-date prioritisation (an order due "today" may get pushed to be delivered on day 0 rather than slip to day 1), or a recording effect once an order is already late (the delivered timestamp may be captured differently).

## 5. Piecewise slopes (stars per day, OLS)

| window | slope | n |
|---|---:|---:|
| days -10..0 | -0.0253 | 32,538 |
| days 1-3 | -0.5262 | 1,852 |
| days 4-6 | -0.3430 | 1,277 |
| days 7-14 | -0.0316 | 1,917 |

OLS slope of review_score on days_late (order level, DuckDB regr_slope). Contract D8: the damage curve is concave, so the headline uses days 1-3, where most of the money is.

## Limits

The naive gap and the OLS FE regressions are both descriptive: neither controls for why an order is late, so neither is a causal estimate of lateness's cost (that is the kink in `olist.kink`, contract D11). The balance check and the density break are both diagnostics for the kink design, not findings in their own right.

