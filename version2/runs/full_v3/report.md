# full_v3: 1000 items

## Overall (accuracy %)

| Rule | All | dev-100 part | held-out part |
|---|---|---|---|
| direct | 35.3 (n=1000) | 38.0 (n=100) | 35.0 (n=900) |
| v3 | 40.6 (n=1000) | 55.0 (n=100) | 39.0 (n=900) |
| v3_no_round2 | 40.6 (n=1000) | 55.0 (n=100) | 39.0 (n=900) |

## By dimension

| Dimension | N | paper greedy | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| Fluid Intelligence | 276 | 31.2 | 25.7 | 27.2 | 27.2 |
| Crystallized Intelligence | 368 | 34.8 | 38.6 | 44.8 | 44.8 |
| Visuospatial Cognition | 113 | 31.0 | 27.4 | 44.2 | 44.2 |
| Mental Simulation | 150 | 45.3 | 50.7 | 57.3 | 57.3 |
| Visual Routines | 93 | 40.9 | 35.5 | 32.3 | 32.3 |
| Overall | 1000 | 35.5 | 35.3 | 40.6 | 40.6 |

## By source

| Source | Family | N | direct | v3 | v3_no_round2 |
|---|---|---|---|---|---|
| ARC-AGI | arc | 31 | 58.1 | 58.1 | 58.1 |
| ARC-AGI-2 | arc | 80 | 47.5 | 52.5 | 52.5 |
| Bongard-HOI | concept | 216 | 44.4 | 48.6 | 48.6 |
| Bongard-LOGO | concept | 113 | 27.4 | 44.2 | 44.2 |
| Bongard-RWR+ | concept | 152 | 30.3 | 39.5 | 39.5 |
| STARE | generic | 26 | 46.2 | 65.4 | 65.4 |
| KiVA | kiva | 13 | 61.5 | 69.2 | 69.2 |
| MarsVQA | matrix | 13 | 0.0 | 7.7 | 7.7 |
| PGM | matrix | 94 | 13.8 | 12.8 | 12.8 |
| RAVEN/center_single | matrix | 58 | 27.6 | 29.3 | 29.3 |
| RAVEN/distribute_four | matrix | 60 | 31.7 | 35.0 | 35.0 |
| RAVEN/distribute_nine | matrix | 51 | 45.1 | 47.1 | 47.1 |
| CVR | odd | 93 | 35.5 | 32.3 | 32.3 |

## v3 behaviour (agents only)

- v3 vs direct: fixes 164, breaks 111, exact McNemar p = 0.002
- v3_no_round2 vs direct: fixes 164, breaks 111, exact McNemar p = 0.002

| Family | N | direct | v3 | v3 no round 2 | theories alone (stage 1) | shortlist size | gold in shortlist % | resolved % | round 2 ran / decided / changed answer | calls/q | prompt tok/q | sec/q |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | 111 | 50.5 | 54.1 | 54.1 | 47.7 | 3.0 | 96 | 62 | 0 / 0 / 0 | 45 | 61.0k | 53 |
| concept | 481 | 36.0 | 44.7 | 44.7 | 39.9 | 4.4 | 83 | 70 | 0 / 0 / 0 | 99 | 72.7k | 169 |
| generic | 26 | 46.2 | 65.4 | 65.4 | 61.5 | 1.4 | 77 | 85 | 0 / 0 / 0 | 21 | 65.1k | 26 |
| kiva | 13 | 61.5 | 69.2 | 69.2 | 84.6 | 1.3 | 85 | 77 | 0 / 0 / 0 | 15 | 3.9k | 7 |
| matrix | 276 | 25.7 | 27.2 | 27.2 | - | 7.8 | 100 | 43 | 0 / 0 / 0 | 108 | 103.5k | 169 |
| odd | 93 | 35.5 | 32.3 | 32.3 | - | 4.0 | 100 | 8 | 0 / 0 / 0 | 12 | 7.0k | 52 |
| ALL | 1000 | 35.3 | 40.6 | 40.6 | 27.2 | 5.0 | 91 | 57 | 0 / 0 / 0 | 84 | 72.7k | 139 |
