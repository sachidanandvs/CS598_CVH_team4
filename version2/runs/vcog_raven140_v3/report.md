# vcog_raven140_v3: 140 items

## Overall (accuracy %)

| Rule | All | dev-100 part | held-out part |
|---|---|---|---|
| direct | 42.9 (n=140) | nan (n=0) | 42.9 (n=140) |
| v3 | 22.9 (n=140) | nan (n=0) | 22.9 (n=140) |
| v3_no_round2 | 22.9 (n=140) | nan (n=0) | 22.9 (n=140) |

## By dimension

| Dimension | N | paper greedy | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| Fluid Intelligence | 140 | - | 42.9 | 22.9 | 22.9 |
| Overall | 140 | - | 42.9 | 22.9 | 22.9 |

## By source

| Source | Family | N | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| RAVEN/vcog140 | matrix | 140 | 42.9 | 22.9 | 22.9 |

## v3 behaviour (agents only)

- v3 vs direct: fixes 12, breaks 40, exact McNemar p = 0.000
- v3_no_round2 vs direct: fixes 12, breaks 40, exact McNemar p = 0.000

| Family | N | direct | v3 | v3 no round 2 | theories alone (stage 1) | shortlist size | gold in shortlist % | resolved % | round 2 ran / decided / changed answer | calls/q | prompt tok/q | sec/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| matrix | 140 | 42.9 | 22.9 | 22.9 | - | 8.0 | 100 | 55 | 0 / 0 / 0 | 112 | 187.0k | 359 |
| ALL | 140 | 42.9 | 22.9 | 22.9 | - | 8.0 | 100 | 55 | 0 / 0 / 0 | 112 | 187.0k | 359 |
