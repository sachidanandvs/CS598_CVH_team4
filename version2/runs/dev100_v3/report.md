# dev100_v3: 100 items

## Overall (accuracy %)

| Rule | All | dev-100 part | held-out part |
|---|---|---|---|
| direct | 38.0 (n=100) | 38.0 (n=100) | nan (n=0) |
| v3 | 55.0 (n=100) | 55.0 (n=100) | nan (n=0) |
| v3_no_round2 | 55.0 (n=100) | 55.0 (n=100) | nan (n=0) |

## By dimension

| Dimension | N | paper greedy | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| Fluid Intelligence | 27 | 31.2 | 33.3 | 37.0 | 37.0 |
| Crystallized Intelligence | 37 | 34.8 | 43.2 | 59.5 | 59.5 |
| Visuospatial Cognition | 11 | 31.0 | 45.5 | 72.7 | 72.7 |
| Mental Simulation | 16 | 45.3 | 37.5 | 62.5 | 62.5 |
| Visual Routines | 9 | 40.9 | 22.2 | 55.6 | 55.6 |
| Overall | 100 | 35.5 | 38.0 | 55.0 | 55.0 |

## By source

| Source | Family | N | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| ARC-AGI | arc | 3 | 66.7 | 100.0 | 100.0 |
| ARC-AGI-2 | arc | 8 | 12.5 | 25.0 | 25.0 |
| Bongard-HOI | concept | 22 | 54.5 | 63.6 | 63.6 |
| Bongard-LOGO | concept | 11 | 45.5 | 72.7 | 72.7 |
| Bongard-RWR+ | concept | 15 | 26.7 | 53.3 | 53.3 |
| STARE | generic | 3 | 33.3 | 100.0 | 100.0 |
| KiVA | kiva | 2 | 100.0 | 100.0 | 100.0 |
| MarsVQA | matrix | 1 | 0.0 | 0.0 | 0.0 |
| PGM | matrix | 9 | 11.1 | 33.3 | 33.3 |
| RAVEN/center_single | matrix | 6 | 50.0 | 33.3 | 33.3 |
| RAVEN/distribute_four | matrix | 6 | 16.7 | 33.3 | 33.3 |
| RAVEN/distribute_nine | matrix | 5 | 80.0 | 60.0 | 60.0 |
| CVR | odd | 9 | 22.2 | 55.6 | 55.6 |

## v3 behaviour (agents only)

- v3 vs direct: fixes 25, breaks 8, exact McNemar p = 0.005
- v3_no_round2 vs direct: fixes 25, breaks 8, exact McNemar p = 0.005

| Family | N | direct | v3 | v3 no round 2 | theories alone (stage 1) | shortlist size | gold in shortlist % | resolved % | round 2 ran / decided / changed answer | calls/q | prompt tok/q | sec/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | 11 | 27.3 | 45.5 | 45.5 | 45.5 | 3.5 | 100 | 64 | 4 / 0 / 0 | 57 | 81.1k | 16 |
| concept | 48 | 43.8 | 62.5 | 62.5 | 39.6 | 4.4 | 92 | 69 | 15 / 1 / 0 | 105 | 70.7k | 58 |
| generic | 3 | 33.3 | 100.0 | 100.0 | 100.0 | 1.0 | 100 | 100 | 0 / 0 / 0 | 20 | 27.1k | 0 |
| kiva | 2 | 100.0 | 100.0 | 100.0 | 100.0 | 1.5 | 100 | 50 | 0 / 0 / 0 | 14 | 3.5k | 0 |
| matrix | 27 | 33.3 | 37.0 | 37.0 | - | 7.9 | 100 | 26 | 0 / 0 / 0 | 109 | 104.4k | 2 |
| odd | 9 | 22.2 | 55.6 | 55.6 | - | 4.0 | 100 | 11 | 0 / 0 / 0 | 12 | 7.0k | 11 |
| ALL | 100 | 38.0 | 55.0 | 55.0 | 29.0 | 5.1 | 96 | 52 | 19 / 1 / 0 | 88 | 72.6k | 31 |
