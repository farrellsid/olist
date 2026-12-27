<!-- DRAFT TEXT: Farrell rewrites -->
# Pre-registration draft: delay the satisfaction survey for orders past promise + 2

**Status: not run, and not runnable here.** This is a design, written before any experimental
data exists. Olist's public dataset is observational and ends in 2018; it holds no experiment,
no survey-send log and no way to assign an arm. Nothing below reports a result. The sizing
numbers describe how large a test would have to be, using 2017 Olist volumes as the enrolment
rate.

`plans/` is Farrell's: he edits and commits the final wording at gate G2. This draft is the
scaffolding.

Numbers cite their source file: `results/ab_sizing.json` (built by `python -m olist.abplan
build`), `results/timing.json` (T2), `reference/contract.md` (definitions D3-D5, D8).

## Why this is a proposal and not a finding

In this data the survey goes out at `min(delivered + 1, promised + 2)` — reconstructed from
`review_creation_date` and exact for 92.6 % of orders, within a day for 97.5 %
(`reference/contract.md` D4, `results/timing.json` `survey_rule`). So an order that is still
undelivered two days after the promise is surveyed **before the parcel arrives**. Among those
orders 85.4 % of reviews were answered before the parcel landed, against 12.8 % of orders one or
two days late and 0.2 % of on-time orders (`results/ab_sizing.json` `context`,
`sizing_year.answered_before_arrival_share`; D5 puts the figure over all late orders at 70.1 %).

Those same orders average 2.00 stars against 4.29 for on-time orders
(`results/ab_sizing.json` `sizing_year.mean_score`, `context.mean_score_on_time`). That gap is
descriptive and cannot be split here: the buyers surveyed early are exactly the buyers whose
parcels are furthest behind, so "surveyed before arrival" and "very late" are the same orders.
An experiment is the clean way to separate them (adversary finding A9-C2). Olist itself would
have to run it; this draft is the design.

## Hypothesis

Holding the satisfaction survey until the parcel arrives raises the mean review score on orders
that are still undelivered at promise + 2 days, because the buyer answers about a delivery that
has happened rather than one that has not.

Direction is pre-specified as an increase, but the test is two-sided: a fall in the score is a
real possibility (a buyer who has waited longer before being asked may be angrier, not calmer)
and would be reported as such.

## Unit of randomisation

The **order**. Assignment is made when the order is placed, before anyone knows whether it will
be late, and only orders that later cross promise + 2 days undelivered are analysed.

Pre-registered as intention-to-treat on that eligible set: an order is analysed in the arm it was
assigned to, whatever the send job actually did.

Known weakness, stated before launch: a buyer with several orders can be assigned to both arms.
About 3 % of customers in this data are repeat buyers, so the contamination is small, but a live
test should randomise by customer and analyse by order with customer-clustered standard errors.
The sizing below assumes independent orders and would need inflating by the design effect if
clustering is used.

## Arms (50/50)

| Arm | Survey send rule |
|---|---|
| Control | `min(delivered + 1, promised + 2)` — the rule this data already shows (D4) |
| Treatment | Orders past promise + 2 still undelivered: send at `delivered + 1`. Everything else unchanged |

Treatment and control are identical for every order delivered by promise + 2: the trigger that
fires is `delivered + 1` in both arms. The arms only differ for the eligible orders.

Backstop, pre-specified: an order that is never delivered would never fire the treatment
trigger, so the treatment arm sends at `promised + 30 days` if the parcel has not arrived by
then. Those orders stay in the analysis under intention-to-treat.

## Eligible population and enrolment rate

Eligible = still undelivered when the current rule would fire at promise + 2, which in this data
is `days_late >= 3` (`results/ab_sizing.json` `eligibility`). An order delivered on day +2 is
already in the buyer's hands before that trigger, so it is not eligible.

| Year (purchase) | Orders | Eligible | Eligible share | Full year |
|---|---|---|---|---|
| 2016 (3 sparse months) | 264 | 2 | 0.8 % | no |
| **2017** | **43,098** | **1,863** | **4.3 %** | **yes** |
| 2018 (Jan-Aug) | 52,462 | 3,160 | 6.0 % | no |

**2017 is the only full twelve months of orders in this data, so every duration below is in 2017
months** (`results/ab_sizing.json` `sizing_year.why`): **155 eligible orders a month**. The 2018
part-year runs at 395 a month — Olist grew, and two of the three high-lateness months
(`reference/contract.md` D9) sit in it — so sizing on 2017 gives the longer, more cautious
duration. A live test would re-derive this rate on current volume before committing to a date.

Baseline on the 2017 eligible orders (`results/ab_sizing.json` `sizing_year`):
mean score **2.00**, SD **1.47**, 1-star share **61.6 %**, answered before arrival **85.4 %**.
Over every month in the data the same figures are 1.94 / 1.42 / 63.2 % / 85.6 %
(`all_months`), so 2017 is not an unusual year for them.

## Primary metric

**Mean review score** on eligible orders, treatment minus control. Two-sided two-sample z test on
means, equal arms, alpha 0.05, power 0.80 (`olist/power.py`, `results/ab_sizing.json` `design`).
Scores are integers 1-5, so this is a normal approximation to the mean; with hundreds of orders
per arm that is the standard approximation, and the 1-star share below is the exact-in-the-same-
sense proportion version.

## Secondary metric

**Share of 1-star reviews** on eligible orders. This is the metric the seller-fairness work turns
on: 61.6 % of eligible-order reviews are 1-star, and 1-stars on late orders are what pull sellers
below 4.0 (`results/fault.json`). It is secondary, not co-primary: the study is powered on the
mean, and the 1-star share needs more orders for the same read.

## Guardrails

1. **Response rate** (surveys answered / surveys sent), per arm. Breach: the treatment arm's rate
   is more than 2 percentage points below control's.
   **This data cannot estimate it.** Olist's public tables hold only surveys that were answered,
   so there is no denominator of surveys sent (`results/ab_sizing.json`
   `guardrails.response_rate`). The 2 pp figure is a placeholder; the team sets it from its own
   response-rate history before launch, and the experiment must log every send.
2. **Time to response** (survey sent → answered), median and p90 per arm. Breach: the treatment
   median is more than one day longer than control's. Measured from send, not from purchase: the
   treatment arm sends later by construction, so time from purchase rises mechanically and is not
   the guardrail. This data gives send date only to the day (`review_creation_date` is
   date-only), so the experiment must log send timestamps.
3. **Time to signal** (purchase → review answered), reported, not gated. Delaying the survey
   delays the signal operations uses to catch a bad delivery. If the mean score rises but the
   signal arrives a week later, that trade-off is the decision, and it belongs in the readout.

A breach on guardrail 1 or 2 stops the ship regardless of the primary metric.

## Duration from the sizing

All rows from `results/ab_sizing.json`, at 155 eligible orders a month (2017 rate), 50/50 split,
alpha 0.05, power 0.80.

**What a fixed run can see** (`mde_by_duration`):

| Enrolment | Eligible orders | Per arm | Smallest detectable effect |
|---|---|---|---|
| 6 months | 932 | 465 | 0.27 stars |
| 12 months | 1,863 | 931 | **0.19 stars** |

**What a target effect costs** (`n_per_arm_by_effect`):

| Effect on mean score | Per arm | Total | Months of eligible orders |
|---|---|---|---|
| 0.2 stars | 845 | 1,690 | 10.9 |
| 0.3 stars | 376 | 752 | 4.8 |

**Secondary metric, 1-star share from a 61.6 % baseline** (`one_star_share_sizing`):

| Effect | Target share | Per arm | Months |
|---|---|---|---|
| −3 pp | 58.6 % | 4,181 | 53.9 |
| −5 pp | 56.6 % | 1,517 | 19.5 |
| −10 % relative | 55.5 % | 1,003 | 12.9 |

**Pre-registered run: 12 months of enrolment** (931 per arm), powered for 0.2 stars and above.
The secondary metric is reported at that length with its wider interval, not powered: 12 months
reaches a 10 % relative fall in the 1-star share and no smaller.

At current Olist volume the same 1,863 orders would arrive in roughly five months
(`sizing_year.rate_check`), so the twelve months is a floor set by this data's rate, not a fixed
calendar.

## Decision rule, written before the data

Analysis happens once, at the end of the 12-month enrolment (plus the delivery and response tail).
One interim look is allowed, at six months, for guardrails only — the primary metric is not read
at the interim, so no alpha is spent on it.

- **Ship** the new trigger if the 95 % interval on the difference in mean score excludes zero,
  its point estimate is at least **+0.20 stars** (the smallest effect the run is powered for), and
  neither guardrail 1 nor 2 is breached.
- **Stop** and keep the current trigger if the interval's upper bound is below +0.20 stars (the
  run has ruled out an effect worth shipping), or either guardrail is breached, or the point
  estimate is negative.
- **Inconclusive** if the interval straddles +0.20 stars: do not ship. One pre-specified extension
  to 18 months of enrolment is allowed, analysed once more with the alpha split 0.03 / 0.02 across
  the two looks; after that, stop.

"Ship" means the trigger change, not a claim about satisfaction. See the next section.

## What a positive result would and would not mean

A higher mean score in the treatment arm would show that **when** the question is asked changes
the answer. It would not show that the buyer's experience improved: the parcel is just as late
either way. The decision it supports is about the metric — what a review score is measuring and
how sellers are rated on it — and the readout should say so in those words.

That also sets the ceiling on the business case. Moving the eligible orders' mean by 0.2 stars
moves the whole-sample mean by about 0.01 stars, because eligible orders are 4-6 % of orders. The
value is concentrated in seller ratings and in what the score is allowed to mean, not in the
marketplace average.

## What would make this invalid

- **No send log.** Without surveys-sent per arm there is no response-rate denominator, so
  guardrail 1 cannot be evaluated and a score change cannot be separated from a change in who
  answers. This is the single biggest risk, and it is an instrumentation decision taken before
  launch, not an analysis decision taken after.
- **Differential response.** If the treatment arm's late-order buyers answer at a different rate
  — plausible, since being asked after the parcel arrives may feel more worth answering — the mean
  score moves through composition rather than through satisfaction. Guardrail 1 is the detector;
  if it moves at all, the primary estimate is read as a joint effect of timing and response, and
  the readout says so.
- **Leakage between arms.** Any batch job, support macro or retry that re-sends on the old rule;
  a buyer with orders in both arms; a support agent reading the arm. Each needs a check before
  launch and a count in the readout.
- **Trigger misfires.** The treatment trigger depends on the delivery timestamp. In this data 23
  orders have a delivery timestamp before the carrier handover and 166 a handover before purchase
  (`reference/contract.md` D10, `dq_exceptions`). Orders whose timestamps fail a sanity check are
  pre-specified as a reported exception count, analysed in their assigned arm.
- **Anything else changing mid-run**: the promise itself, the carrier mix, the survey wording, the
  rating formula shown to buyers. Randomisation protects the comparison, but any of these changes
  what the result generalises to, and a promise change would move the eligible set itself.
- **Peeking.** The sizing assumes one primary analysis. More looks at the primary metric than the
  rule above allows invalidates the stated alpha.
- **Season.** A run that spans the high-lateness months (2017-11, 2018-02, 2018-03 in this data;
  `reference/contract.md` D9, P15) enrols faster and against a lower baseline score. The
  comparison still holds, but the duration estimate and the baseline do not, so enrolment month
  is a pre-specified covariate in a secondary adjusted analysis.
- **The 2016-18 rate.** Every duration here is an Olist 2017 rate. If current eligible volume
  differs, the calendar changes; the per-arm sample sizes do not.

## Limits of the sizing itself

From `results/ab_sizing.json` `limits`:

- Not run. Nothing here reports an experimental result, and this public data cannot produce one.
- The eligible counts are 2016-2018 Olist volumes, not current volumes.
- Review scores are integers 1-5, so the mean-difference calculation is a normal approximation.
- Orders are treated as independent units; repeat customers (about 3 % of this data) and repeat
  sellers mean a live test should cluster, which raises the required sample.
- The 0.2 and 0.3-star effect sizes are design targets chosen to bracket a practically
  interesting move, not estimates of what the treatment would do. Nothing in this data predicts
  the treatment effect.
