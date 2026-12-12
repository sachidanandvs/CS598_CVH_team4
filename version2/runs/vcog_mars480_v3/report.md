# vcog_mars480_v3: 480 items

## Overall (accuracy %)

| Rule | All | dev-100 part | held-out part |
|---|---|---|---|
| direct | 25.2 (n=480) | nan (n=0) | 25.2 (n=480) |
| v3 | 27.9 (n=480) | nan (n=0) | 27.9 (n=480) |
| v3_no_round2 | 27.9 (n=480) | nan (n=0) | 27.9 (n=480) |

## By dimension

| Dimension | N | paper greedy | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| Fluid Intelligence | 480 | - | 25.2 | 27.9 | 27.9 |
| Overall | 480 | - | 25.2 | 27.9 | 27.9 |

## By source

| Source | Family | N | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| MarsVQA | matrix | 480 | 25.2 | 27.9 | 27.9 |

## v3 behaviour (agents only)

- v3 vs direct: fixes 88, breaks 75, exact McNemar p = 0.347
- v3_no_round2 vs direct: fixes 88, breaks 75, exact McNemar p = 0.347

| Family | N | direct | v3 | v3 no round 2 | theories alone (stage 1) | shortlist size | gold in shortlist % | resolved % | round 2 ran / decided / changed answer | calls/q | prompt tok/q | sec/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| matrix | 480 | 25.2 | 27.9 | 27.9 | - | 4.0 | 100 | 58 | 0 / 0 / 0 | 24 | 40.1k | 16 |
| ALL | 480 | 25.2 | 27.9 | 27.9 | - | 4.0 | 100 | 58 | 0 / 0 / 0 | 24 | 40.1k | 16 |
