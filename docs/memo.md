# What a late delivery costs, and who pays for it

Decision memo, two pages. The data is Olist's public Brazilian marketplace data, 2016-2018: 95,824
delivered and reviewed orders, 6.66 % of them late (`reference/contract.md` D3,
`results/headline.md`). Each number is followed by the file it comes from. Everything here
describes this data and nothing more.

A Canadian version of the same setup: a Shopify merchant sets the delivery promise, Canada Post
carries the parcel, and the merchant is the one who gets rated. The roles split the same way, with
one party promising, another shipping, and the first one getting scored.

## Recommendation

I recommend two decisions, and each comes with a guardrail that should go with it.

**1. Pad the promise where the routes are slow, and only there.** One extra promised day across
every order moves the average predicted review by about +0.02 stars and takes the late share from
6.7 % to 5.8 % (`results/padding.json` `overall`, k = 0 → 1). The average hides where the gain is.
In RJ in a high-lateness month (Nov 2017, Feb-Mar 2018), one extra day is worth about 39 stars per
1,000 orders, against 17 in São Paulo in a normal month, and RJ's late share in those months is
30.9 % against SP's 3.5 % (`results/padding.json` `by_state`, `breakeven`). SP's promise is
already 19.8 days against 8.7 days of actual delivery, 2.3× (`results/headline.md`), so there is
little reason to pad it further. Lateness is concentrated in the north-east: AL 20.8 %, MA 17.1 %,
SE 15.0 %, CE 13.7 % late (`results/headline.md`).

- Guardrail: pad one day at a time, in the slow states and the high-lateness months, and nowhere
  else. The decision depends on a number this data does not contain, which is what a longer
  promise costs in sales. Even on the most favourable row in the whole table, one extra day pays
  only if one star of average review is worth more than 20.4 % of sales (ES, high-lateness months,
  assuming an extra promised day costs 1 % of sales, an illustrative US-apparel figure never
  measured here; `results/padding.json` `breakeven`, `assumption_band`). Padding is a
  cheap stopgap. The routes are what need fixing.

**2. Stop charging sellers for the carrier.** In 72.3 % of late orders the seller had handed the
parcel to the carrier by its own deadline, and the review was the same either way: 2.272 against
2.266 stars (`results/fault.json` `carrier_share`, `mean_score_by_fault`). Buyers don't separate
whose fault the wait was. If those reviews are set aside (or flagged) when computing the rating
buyers see, 48 of the 121 sellers below 4.0 clear it, or between 44 and 53 depending on how much
grace the handover deadline gets (`results/fault.json` `crossings`). 27.7 % of all 1-star reviews
in that sample are on orders the seller shipped on time. eBay already does something similar: it
removes negative feedback when the carrier scan shows the seller shipped within its handling time,
even if the parcel arrives late (ebay.com/help id=4345, checked 2026-12-26).

- Guardrail: only a carrier-scanned handover counts. The handover timestamp decides fault, so a
  seller who could write its own scan could move its own rating. A seller-entered or missing scan
  stays seller-side (`results/fault.json` `guardrail_note`). Publish the three rules together
  (44 / 48 / 53) rather than one, so it's clear the 1-day grace is the only free parameter.

## What a day late costs

Reviews don't drop off a cliff on the promised date. They drop as the wait gets longer. The
average review by days late is 4.03 on the promised day, then 3.73 / 3.18 / 2.68 on days +1 / +2 /
+3. The 1-star share goes 8.5 % → 13.0 % → 27.4 % → 42.5 %, and reaches 55.3 % by day +5
(`results/timing.json` `by_days_late`). Fitted as a slope, that is −0.32 stars per late day over
days +1 to +7, against −0.025 stars per day on the early side (`reference/contract.md` D8,
`results/headline.md`), so arriving early earns almost nothing. The curve is concave: −0.53
stars/day over days 1-3, −0.34 over 4-6, −0.03 over 7-14 (`results/baselines.json` `piecewise`).
Most of the damage happens in the first few late days.

Estimated right at the promise as a change in slope, the cost is −0.41 stars/day with an honest
95 % interval of [−0.67, −0.15] at a 5-day window. The step at the promise itself is −0.15 with an
interval that includes zero (`results/kink.json` `grid`, `jump`, contract D11). As a stricter
check I dropped the two days closest to the cutoff, and the interval widened to include zero
(−0.36 [−0.79, 0.07]). That happens because this version has to extrapolate over the dropped days,
not because the estimate is noisy. Being late clearly costs stars, but this data cannot say
whether the very first late day already does (`results/kink.md`). A day-level slope at this cutoff
is not a new result either. A public regression-kink repo already reports about −0.29 stars/day
(github.com/jeffreyfan920-web/olist_delivery_delay_rdd), so I use it here as the cost measure and
don't claim it as a discovery.

For comparison, the number every Olist notebook reports is the raw gap, 4.29 against 2.27 stars
(`results/baselines.json` `naive`). With distance, state and category fixed effects, the dose
coefficient is −0.073 stars per late day (`results/baselines.json` `ols_fe`). That is much
smaller, because the controls absorb part of the raw gap. The three numbers answer different
questions, and reading them side by side only makes sense with that in mind.

## Whose fault

The survey goes out at `min(delivered + 1, promised + 2)`. I rebuilt that rule from the data, and
it is exact for 92.6 % of orders and within a day for 97.5 % (`results/timing.json` `survey_rule`,
contract D4). This means an order still undelivered two days past the promise gets surveyed before
it arrives. 70.1 % of late-order reviews were answered before the parcel landed, against 0.2 % of
on-time ones (`results/timing.json` `review_timing`). The share is far from uniform across late
orders: it is 85.6 % for orders three or more days late and 12.8 % for orders one or two days late
(`results/ab_sizing.json` `context`).

Most of those parcels were also late in the carrier's hands rather than the seller's (the 72.3 %
above), and the rating buyers see takes the hit anyway. The median seller's rating rises 0.078
stars when carrier-side late reviews are set aside, and the 90th percentile rises 0.207
(`results/fault.json` `adj_minus_raw`). Put together, a large share of the ratings that push small
sellers under 4.0 are about a parcel the buyer doesn't have yet, on a delivery the seller already
handed over on time.

## Padding the promise

The measured part is small, and `results/padding.json` reports it per state and month. One extra
promised day saves between about 6 and 49 stars per 1,000 orders, depending on the state and on
whether the month is a high-lateness one. This uses only the credible part of the damage curve
(the cap-at-day-7 column, contract D9). The decision part is a threshold, not a measured sales
effect: one more promised day pays only if one star of average review is worth more than B % of
sales. Across the table, B runs from 10.2 % (ES in a high-lateness month, assuming an extra
promised day costs 0.5 % of sales) to 323.2 % (MT in a normal month, assuming 2 %). Nothing in this
data measures what a star is worth or what a longer promise costs in sales, and the 0.5-2 % band is
a published US apparel figure brought in as an illustration (`results/padding.json`
`assumption_band`). For the decision, this means the promise is already long, and the
money is in the slow routes rather than in the promise.

## The survey

This is proposed and has not been run: for orders still undelivered at promise + 2, send the
satisfaction survey at delivery + 1 instead. The pre-registration is in
`plans/ab-survey-timing.md`. Eligible orders are 4.3 % of 2017 orders, about 155 a month at this
data's rate. Over 12 months of enrolment that gives 931 per arm, enough to detect a 0.19-star move in
the mean, and the ship bar is set at +0.20 stars (`results/ab_sizing.json`). The guardrails are
response rate and time to response. Both thresholds in the pre-registration (2 pp, 1 day) are placeholders
for the team to set, not numbers measured here, and the response rate can't be computed from this
data at all, because the public tables only hold surveys that were answered. A positive result
would show that *when* the question is asked changes the answer. It would not show that the
buyer's experience improved, because the parcel is just as late either way.

## What this does not show

- The fairness numbers are descriptive. There is no experiment and no counterfactual rating. The
  claim is about the metric, and it holds only if the rating buyers see is a raw mean. Olist may
  already adjust it, and this data cannot say.
- The curve beyond day 7 mixes dose with route. Orders eight or more days late are not the same
  orders as those one day late, since they come from different routes, states and sellers. So
  every padding figure here uses the curve capped at its day-7 value, and the padding what-if
  treats the damage curve as causal, which it is not (contract D9).
- It covers one marketplace, in Brazil, 2016-2018: 95,824 orders from one platform's public
  extract. The shape may carry over to other settings, but the levels shouldn't be assumed to.
- I cut repurchase for lack of power. The cleanest outcome (did the buyer come back?) can't be
  estimated here: about 3.1 % of customers are repeat buyers, which leaves nothing near the cutoff
  to measure.
- Nothing turns stars into money. The seller-demand stage was cut as weakly identified, so every
  money sentence in this memo is a threshold where the reader supplies the last input.
- One covariate is not clean. The promised lead time jumps at the cutoff by 1.64 days, 95 %
  interval [0.62, 2.65] (`results/baselines.json` `balance`). Its slope change includes zero, and
  the slope change is what the cost estimate rests on, but it still belongs in the limits.
- The state and category map is a description, not a set of tests. 25 groups clear the
  200-late-order bar and 10 of those have an interval including zero (`results/hetero.json`), so
  quoting only the steep ones would overstate it.
