# What a late delivery costs, and who pays for it

A marketplace sets a delivery promise and shows buyers each seller's star rating. I used Olist's
public Brazilian data (95,824 delivered and reviewed orders, 2016-2018) to measure how many stars
each day of lateness costs. Most reviews of late orders turn out to be written before the parcel
arrives, and in most of those orders the seller had handed the parcel to the carrier on time and
took the rating hit anyway. The analysis is a set of DuckDB SQL views, each with its own test, plus
a static demo that opens in one click and has an SQL panel that runs in the browser.

[Open the demo](demo/index.html) · [Read the memo](docs/memo.md) ·
[The A/B pre-registration](plans/ab-survey-timing.md)

## The problem

A small seller's sales depend on its rating. That rating gets pulled down by delays the seller did
not cause, and by reviews written before the parcel arrived. The team that sets the delivery
promise, meanwhile, has no number for what one day of lateness costs.

This is written for three groups: marketplace ops, who set the promised date; the trust and
seller-success teams, who own the rating buyers see; and the seller, who pays for both.

## What I found

All of this is descriptive and only covers this data.

- Arriving on time doesn't earn extra stars, but every day of waiting after the promise loses
  them. The average review is 4.03 on the promised day, then 3.73 / 3.18 / 2.68 on days +1 / +2 /
  +3, and the 1-star share rises 8.5 % → 42.5 % over the same three days
  ([results/timing.json](results/timing.json)). As a slope that is about −0.32 stars per late day
  over days +1 to +7, compared with −0.025 stars per day for arriving early
  ([results/headline.md](results/headline.md), [results/baselines.json](results/baselines.json)).
  Being late clearly costs stars. Whether the very first late day already costs anything, this
  data cannot say ([results/kink.md](results/kink.md)).
- 70.1 % of late-order reviews were answered before the parcel arrived, against 0.2 % of on-time
  ones ([results/timing.json](results/timing.json)). I found this by rebuilding the survey's send
  rule, `min(delivered + 1, promised + 2)`, which matches the data exactly for 92.6 % of orders.
- In 72.3 % of late orders the seller had handed the parcel to the carrier by its own deadline,
  and buyers reviewed those orders the same as the others: 2.272 against 2.266 stars. If you set
  those reviews aside, 48 of the 121 sellers below 4.0 move above it (44 to 53 across the three
  fault rules), and 27.7 % of all 1-star reviews in that sample are on orders the seller shipped
  on time ([results/fault.json](results/fault.json), [results/fault.md](results/fault.md)).
- Padding the promise doesn't buy much. One extra promised day moves the average predicted review
  by about +0.02 stars and the late share from 6.7 % to 5.8 %
  ([results/padding.json](results/padding.json)). São Paulo's promise is already 19.8 days against
  8.7 days of actual delivery, while the north-east runs 14-21 % late
  ([results/headline.md](results/headline.md)). The money is in fixing the slow routes rather than
  in the promise.
- I also wrote a pre-registered A/B proposal for the survey timing. It is sized but was never run:
  931 orders per arm over 12 months of enrolment to detect a 0.19-star move
  ([results/ab_sizing.json](results/ab_sizing.json),
  [plans/ab-survey-timing.md](plans/ab-survey-timing.md)).

## How we know

- The sample is one review per order (the latest answer), delivered orders only, inner-joined to
  that review: 95,824 orders, 6.66 % late. The definitions are pinned in
  [reference/contract.md](reference/contract.md) (D1-D12) and checked by the tests in
  `tests/acceptance/`.
- I estimate the cost of a day at the promise as a change in slope rather than a step. It comes
  out at −0.41 stars/day with an honest 95 % interval of [−0.67, −0.15] at a 5-day window, while
  the step at the cutoff is −0.15 with an interval that includes zero
  ([results/kink.json](results/kink.json), [results/kink.md](results/kink.md)). "Honest" here means
  the interval allows for bounded curvature, so it is wider than the kind that assumes the local
  fit is exactly right. A stricter version that drops the two days closest to the cutoff has an
  interval including zero, because it has to extrapolate over the dropped days. So the point
  estimate holds up, but the claim about day 1 on its own does not.
- I ran checks that could have failed. Three placebo cutoffs on the on-time side come out flat.
  The order count drops 36 % across the cutoff, and I report that break with its likely causes.
  Every covariate but one is balanced on both the step and the slope change
  ([results/baselines.json](results/baselines.json)).
- Two plainer baselines sit alongside it: the raw late-vs-on-time gap (4.29 vs 2.27 stars) and an
  OLS with distance, state and category fixed effects (−0.073 stars per late day)
  ([results/baselines.json](results/baselines.json)). They answer different questions from the
  slope-change estimate, so comparing them to it only makes sense with that said.
- I report sensitivity instead of picking one rule. The fault rule is reported under three
  handover deadlines and three seller-size thresholds ([results/fault.json](results/fault.json)).
  The padding what-if is reported both uncapped and with the damage curve capped at its day-7
  value ([results/padding.json](results/padding.json)). The slope is mapped by state, category and
  distance band ([results/hetero.md](results/hetero.md)).
- To reproduce it, run `python -m olist.db check`, then `python -m pytest -q`. Each module
  rebuilds its own results file (`python -m olist.timing build`, `olist.fault`, `olist.padding`,
  `olist.kink`, `olist.baselines`, `olist.hetero`, `olist.abplan`, `olist.export`,
  `olist.sqlpanel`, `olist.headline`). Raw data and caches live on E: via `olist/paths.py`, never in this repo.

## The SQL

There are twelve views in `sql/`, one `CREATE OR REPLACE VIEW` per file, and a test names each one.
The last column is what a prior-work search found on 2026-12-26 (recorded in
[results/headline.md](results/headline.md) section 2; the search was not exhaustive).

| View | What it does | In the public Olist work? |
|---|---|---|
| `geo_zip` | Median lat/lng per zip prefix inside Brazil's bounding box, used for order distance | Common |
| `review_one` | One review per order: the latest answer, with ties broken deterministically | Partly |
| `order_fact` | One row per order. Rolls item-level sellers and handover deadlines up to the order and keeps the 1.3 % multi-seller orders out of every seller metric | Partly (star schemas exist) |
| `analysis_orders` | The analysis sample: delivered, reviewed, with days late and the purchase month | Partly |
| `survey_rule` | Rebuilds the survey's send rule with a `CASE` and reports its match rate (92.6 % exact) as a test. This is how I found the hidden send logic | Not found |
| `review_timing` | Compares the answer timestamp with the delivery timestamp to flag reviews written before the parcel arrived | Not found |
| `damage_curve` | Average score and 1-star share per day late. The later numbers are all read from this dose-response table | The day-level curve exists (a public regression-kink repo reports about −0.29 stars/day), so I don't claim it as new |
| `dq_exceptions` | Anti-joins and impossible sequences: 166 handovers before purchase, 23 deliveries before handover, duplicate review ids, orders with no items | Rarely |
| `late_fault` | Checks the seller's handover against its own deadline to split late orders into carrier-side and seller-caused, under three deadlines | The split appears descriptively in one unconfirmed post; I didn't find anything on its effect on ratings |
| `seller_rating_recompute` | Raw against fault-adjusted seller means (n ≥ 30) and the crossings at 4.0 and 3.8 | Not found |
| `padding_whatif` | Orders × k extra promised days × state × high-lateness month, read against the damage curve: expected stars, expected days late, late share | Not found |
| `slope_inputs` | The two columns the slope map needs, by state, category and distance band | Supporting view |

The demo's "Run the SQL yourself" panel reruns five of these numbers in the browser, using
DuckDB-WASM over the shipped minimal-column Parquet ([results/sqlpanel.md](results/sqlpanel.md)).

## How this was built

Built with AI coding assistance (Claude). I chose the questions, made the design calls and
checked the results.

## Data and licence

Data: Brazilian E-Commerce Public Dataset by Olist (Kaggle, olistbr/brazilian-ecommerce),
CC BY-NC-SA 4.0 (https://creativecommons.org/licenses/by-nc-sa/4.0/). Derived tables are shared under the same licence.
Not affiliated with or endorsed by Olist.

Non-commercial use only; this is a portfolio project ([reference/licence.md](reference/licence.md)).
Nothing published here carries an id, zip prefix, city, coordinate, timestamp or review text. The
demo ships aggregates plus one minimal-column order table with sellers re-keyed to integers
(contract D12, enforced by `tests/acceptance/test_publish.py`). The raw CSVs are never
republished.

The code is MIT licensed ([LICENSE](LICENSE)).
The data and every derived table stay under CC BY-NC-SA 4.0.

## Limits

- This is descriptive work on one marketplace's 2016-2018 Brazilian data. There is no experiment
  anywhere in this repo, and the A/B design in `plans/` was never run.
- The fairness result is about the metric, and it holds only if the rating buyers see is a raw
  mean. Olist may already adjust it, and this data cannot say.
- The padding what-if treats the damage curve as causal. Beyond day 7 the curve mixes the dose
  with the route, so every padding figure uses the curve capped at its day-7 value.
- There is no sales effect. Nothing here turns stars into money. The padding output is a
  break-even threshold where the reader supplies the last input, with an illustrative 0.5-2 % band
  from a published US apparel study, labelled as such.
- I cut repurchase for lack of power: about 3.1 % of customers are repeat buyers.
- One covariate is not clean. The promised lead time steps up by 1.64 days at the cutoff, 95 %
  interval [0.62, 2.65] ([results/baselines.json](results/baselines.json)). Its slope change
  includes zero, and the slope change is what the estimate rests on, but it still belongs here.
- The slope map is a description, not a set of tests: 25 groups clear the 200-late-order bar, and
  10 of them have an interval including zero ([results/hetero.json](results/hetero.json)).
- The build itself never tests the browser SQL panel in a browser. The queries and their results
  are checked in Python DuckDB ([results/sqlpanel.md](results/sqlpanel.md)).

## Decisions

Every headline number and the file it comes from is in [results/headline.md](results/headline.md).
The A/B decision rule was written down before any test data in
[plans/ab-survey-timing.md](plans/ab-survey-timing.md).

What I considered and rejected, and why:

| Rejected | Why |
|---|---|
| A level jump at the promise as the headline | There is no jump. The estimate at the cutoff is −0.15 stars with an interval including zero ([results/kink.json](results/kink.json)), so the finding is a change in slope |
| A second cutoff design at promise + 2, where the survey timing switches | The switch sits on the steepest part of the damage curve, and the days around it hold only a few hundred orders each, so a null result would tell us nothing. The survey-timing question became a descriptive finding plus a pre-registered A/B instead |
| Repurchase as the outcome | With about 3.1 % repeat customers there is nothing near the cutoff to measure |
| An instrument for seller demand, to price stars in sales | It is weakly identified here, and the published elasticity it would have leaned on comes from a different setting. The padding output is a break-even threshold instead |
| Assuming a stars-to-sales elasticity | It is unmeasured in this data, and on the demo's slider it would look like a measured number |
| Shipping Olist's seller ids, or any raw CSV | No chart needs them, and minimal columns is the default for both the licence and privacy |
| Vendoring the DuckDB-WASM bundle | It would add about 35 MB to the repo. Instead it is imported from one pinned CDN URL when you click, and the panel falls back to recorded results if that fails |
