# vcog_ravendevC_v3: 247 items

## Overall (accuracy %)

| Rule | All | dev-100 part | held-out part |
|---|---|---|---|
| direct | 35.6 (n=247) | nan (n=0) | 35.6 (n=247) |
| v3 | 25.1 (n=247) | nan (n=0) | 25.1 (n=247) |
| v3_no_round2 | 25.1 (n=247) | nan (n=0) | 25.1 (n=247) |

## By dimension

| Dimension | N | paper greedy | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| Fluid Intelligence | 247 | - | 35.6 | 25.1 | 25.1 |
| Overall | 247 | - | 35.6 | 25.1 | 25.1 |

## By source

| Source | Family | N | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| RAVEN/dev420 | matrix | 247 | 35.6 | 25.1 | 25.1 |

## v3 behaviour (agents only)

- v3 vs direct: fixes 27, breaks 53, exact McNemar p = 0.005
- v3_no_round2 vs direct: fixes 27, breaks 53, exact McNemar p = 0.005

| Family | N | direct | v3 | v3 no round 2 | theories alone (stage 1) | shortlist size | gold in shortlist % | resolved % | round 2 ran / decided / changed answer | calls/q | prompt tok/q | sec/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| matrix | 247 | 35.6 | 25.1 | 25.1 | - | 8.0 | 100 | 56 | 0 / 0 / 0 | 112 | 187.0k | 91 |
| ALL | 247 | 35.6 | 25.1 | 25.1 | - | 8.0 | 100 | 56 | 0 / 0 / 0 | 112 | 187.0k | 91 |
