# vcog_ravendevA_v3: 120 items

## Overall (accuracy %)

| Rule | All | dev-100 part | held-out part |
|---|---|---|---|
| direct | 40.8 (n=120) | nan (n=0) | 40.8 (n=120) |
| v3 | 29.2 (n=120) | nan (n=0) | 29.2 (n=120) |
| v3_no_round2 | 29.2 (n=120) | nan (n=0) | 29.2 (n=120) |

## By dimension

| Dimension | N | paper greedy | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| Fluid Intelligence | 120 | - | 40.8 | 29.2 | 29.2 |
| Overall | 120 | - | 40.8 | 29.2 | 29.2 |

## By source

| Source | Family | N | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| RAVEN/dev420 | matrix | 120 | 40.8 | 29.2 | 29.2 |

## v3 behaviour (agents only)

- v3 vs direct: fixes 15, breaks 29, exact McNemar p = 0.049
- v3_no_round2 vs direct: fixes 15, breaks 29, exact McNemar p = 0.049

| Family | N | direct | v3 | v3 no round 2 | theories alone (stage 1) | shortlist size | gold in shortlist % | resolved % | round 2 ran / decided / changed answer | calls/q | prompt tok/q | sec/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| matrix | 120 | 40.8 | 29.2 | 29.2 | - | 8.0 | 100 | 48 | 0 / 0 / 0 | 112 | 187.0k | 58 |
| ALL | 120 | 40.8 | 29.2 | 29.2 | - | 8.0 | 100 | 48 | 0 / 0 / 0 | 112 | 187.0k | 58 |
