# vcog_ravendevS_v3: 53 items

## Overall (accuracy %)

| Rule | All | dev-100 part | held-out part |
|---|---|---|---|
| direct | 22.6 (n=53) | nan (n=0) | 22.6 (n=53) |
| v3 | 17.0 (n=53) | nan (n=0) | 17.0 (n=53) |
| v3_no_round2 | 17.0 (n=53) | nan (n=0) | 17.0 (n=53) |

## By dimension

| Dimension | N | paper greedy | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| Fluid Intelligence | 53 | - | 22.6 | 17.0 | 17.0 |
| Overall | 53 | - | 22.6 | 17.0 | 17.0 |

## By source

| Source | Family | N | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| RAVEN/dev420 | matrix | 53 | 22.6 | 17.0 | 17.0 |

## v3 behaviour (agents only)

- v3 vs direct: fixes 3, breaks 6, exact McNemar p = 0.508
- v3_no_round2 vs direct: fixes 3, breaks 6, exact McNemar p = 0.508

| Family | N | direct | v3 | v3 no round 2 | theories alone (stage 1) | shortlist size | gold in shortlist % | resolved % | round 2 ran / decided / changed answer | calls/q | prompt tok/q | sec/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| matrix | 53 | 22.6 | 17.0 | 17.0 | - | 8.0 | 100 | 49 | 0 / 0 / 0 | 112 | 186.8k | 154 |
| ALL | 53 | 22.6 | 17.0 | 17.0 | - | 8.0 | 100 | 49 | 0 / 0 / 0 | 112 | 186.8k | 154 |
