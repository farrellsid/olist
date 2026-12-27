# The kink at the promise date, with honest confidence intervals

Descriptive of this data. Numbers: `results/kink.json`, built by
`python -m olist.kink build` from `analysis_orders` (contract D3,
95,824 delivered and reviewed orders). Method: contract D11.

## What is being estimated

The running variable is days late: 0 is the promised day, 1 the day after it. The cutoff
sits at 0.5, between them. The estimate is the change in slope of the review score at
that cutoff, in stars per day, with the step at the cutoff (the jump) reported next to
it. Each side gets its own line, fitted with triangular weights over a window of h days.

The confidence intervals are honest in the sense of Armstrong and Kolesar: with about
seven daily support points per side, instead of assuming the straight line is the truth
we bound the curvature of the underlying curve by M on each side, work out the largest
bias that bound allows, and widen the interval by it. M comes from a rule of thumb (a
quadratic fitted to each side over 14 days). The late side sets it at
0.04831; the on-time side is far flatter at 0.00237, so M is
0.04831. The table shows 0.5 M and 2 M as well, because the interval depends on M
and the reader should be able to see how much.

## Kink estimates (stars per day)

| h (days) | donut | M | estimate | se | worst-case bias | honest 95% CI | n |
|---:|:--|---:|---:|---:|---:|:--|---:|
| 3 | no | 0.02415 | -0.4672 | 0.0550 | 0.0725 | [-0.6302, -0.3041] | 6,122 |
| 3 | no | 0.04831 | -0.4672 | 0.0550 | 0.1451 | [-0.7027, -0.2316] | 6,122 |
| 3 | no | 0.09661 | -0.4672 | 0.0550 | 0.2901 | [-0.8478, -0.0865] | 6,122 |
| 3 | yes | 0.02415 | -0.5302 | 0.1110 | 0.2053 | [-0.9181, -0.1423] | 4,022 |
| 3 | yes | 0.04831 | -0.5302 | 0.1110 | 0.4106 | [-1.1234, 0.0630] | 4,022 |
| 3 | yes | 0.09661 | -0.5302 | 0.1110 | 0.8212 | [-1.5339, 0.4736] | 4,022 |
| 5 | no | 0.02415 | -0.4115 | 0.0269 | 0.1076 | [-0.5634, -0.2596] | 10,610 |
| 5 | no | 0.04831 | -0.4115 | 0.0269 | 0.2152 | [-0.6711, -0.1520] | 10,610 |
| 5 | no | 0.09661 | -0.4115 | 0.0269 | 0.4305 | [-0.8863, 0.0633] | 10,610 |
| 5 | yes | 0.02415 | -0.3588 | 0.0422 | 0.1794 | [-0.6075, -0.1101] | 8,510 |
| 5 | yes | 0.04831 | -0.3588 | 0.0422 | 0.3587 | [-0.7869, 0.0693] | 8,510 |
| 5 | yes | 0.09661 | -0.3588 | 0.0422 | 0.7175 | [-1.1456, 0.4280] | 8,510 |
| 7 | no | 0.02415 | -0.3533 | 0.0158 | 0.1512 | [-0.5306, -0.1760] | 17,299 |
| 7 | no | 0.04831 | -0.3533 | 0.0158 | 0.3025 | [-0.6818, -0.0248] | 17,299 |
| 7 | no | 0.09661 | -0.3533 | 0.0158 | 0.6050 | [-0.9843, 0.2777] | 17,299 |
| 7 | yes | 0.02415 | -0.2953 | 0.0223 | 0.2161 | [-0.5481, -0.0425] | 15,199 |
| 7 | yes | 0.04831 | -0.2953 | 0.0223 | 0.4321 | [-0.7642, 0.1735] | 15,199 |
| 7 | yes | 0.09661 | -0.2953 | 0.0223 | 0.8642 | [-1.1963, 0.6056] | 15,199 |

## What the table says

The point estimates are stable in sign and size: between -0.53
and -0.30 stars per day across every cell of the grid. Each
extra day past the promise costs about a third of a star in this data.

Without the donut, at the rule-of-thumb M, the honest interval excludes zero at all three
bandwidths. **With the donut, which drops the promised day and the first late day, the
honest interval includes zero at all three bandwidths.** That is the result as it came
out; nothing here was tuned to move it (contract D11 says so in as many words). It is a
finding, not a bug.

What that does mean: on the honest standard, this data does not rule out a curve whose
slope does not change at the promise date once the two days either side of it are set
aside. The donut has to reach across two missing days, so the curvature bound allows a
large bias (0.36 stars per day at h = 5), and a wide
interval follows from that bound, not from noisy data (the standard errors barely move).

What it does not mean: it is not evidence that lateness is free, and it does not touch the
damage curve itself, which is a description rather than an estimate. In this data the mean
score is 4.03 on the promised day, 3.73 one day later, 3.18 two days later and 2.68 three
days later (contract D8, `results/timing.json`). The reading the donut is consistent with
is that the cost starts on the second late day rather than the first, which is itself a
decision about how much grace a promise can carry.

## The jump, the placebos, and the cross-check

At h = 5 the step at the cutoff is -0.1515 stars, with an honest CI of
[-0.4866, 0.1836] on 10,610 orders: the interval includes zero. Next to
the 2-star raw gap between on-time and late orders, and next to a third of a star per day
of lateness, a step of this size is small and this data does not separate it from zero.
The damage is in the change of slope, not in a step. A headline built on the step would
have had to report a number its own interval cannot sign.

Placebo kinks, on the on-time side only (so no placebo window touches the real cutoff),
at fake cutoffs -7, -5, -3 days and h = 3:

| fake cutoff | estimate | se | honest 95% CI (same M) | honest 95% CI (left-side M) | n |
|---:|---:|---:|:--|:--|---:|
| -7 | -0.0389 | 0.0231 | [-0.2208, 0.1429] | [-0.0862, 0.0083] | 21,935 |
| -5 | 0.0184 | 0.0292 | [-0.1769, 0.2138] | [-0.0405, 0.0773] | 15,784 |
| -3 | 0.0166 | 0.0347 | [-0.1862, 0.2194] | [-0.0528, 0.0860] | 10,096 |

The on-time side is close to flat, so a placebo break there should be small, and it is.
The left-side M column is the sharper test of the two: it uses the curvature bound that
actually applies where these windows sit, instead of the bound set by the late side.

Cross-check: rdrobust (deriv = 1, p = 1, triangular, h = 5, c = 0.5) gives a kink of -0.4115 with a conventional interval of [-0.4642, -0.3588]. Conventional, not honest: it assumes the straight line is unbiased.

## Limits

Day-level running variable, about seven support points per side; the count of orders
drops sharply across the cutoff, which is why the donut is the main
check rather than a footnote. These are estimates on observational data: the window is
narrow and the two sides look similar, but nothing here was randomised.

