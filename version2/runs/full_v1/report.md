# full_v1: 1000 items

## Overall (accuracy %)

| Rule | All | dev-100 part | held-out part |
|---|---|---|---|
| direct | 35.3 (n=1000) | 38.0 (n=100) | 35.0 (n=900) |
| loop | 35.9 (n=1000) | 37.0 (n=100) | 35.8 (n=900) |
| gated | 36.9 (n=1000) | 42.0 (n=100) | 36.3 (n=900) |
| fusion | 38.0 (n=1000) | 41.0 (n=100) | 37.7 (n=900) |
| filter | 37.5 (n=1000) | 46.0 (n=100) | 36.6 (n=900) |

## By dimension

| Dimension | N | paper greedy | direct | loop | gated | fusion | filter |
|---|---|---|---|---|---|---|---|
| Fluid Intelligence | 276 | 31.2 | 25.7 | 15.2 | 23.6 | 27.5 | 26.1 |
| Crystallized Intelligence | 368 | 34.8 | 38.6 | 45.1 | 44.0 | 42.4 | 42.1 |
| Visuospatial Cognition | 113 | 31.0 | 27.4 | 29.2 | 26.5 | 33.6 | 31.9 |
| Mental Simulation | 150 | 45.3 | 50.7 | 55.3 | 51.3 | 52.7 | 52.7 |
| Visual Routines | 93 | 40.9 | 35.5 | 37.6 | 37.6 | 33.3 | 35.5 |
| Overall | 1000 | 35.5 | 35.3 | 35.9 | 36.9 | 38.0 | 37.5 |

## By source

| Source | Family | N | direct | loop | gated | fusion | filter |
|---|---|---|---|---|---|---|---|
| ARC-AGI | arc | 31 | 58.1 | 51.6 | 58.1 | 58.1 | 58.1 |
| ARC-AGI-2 | arc | 80 | 47.5 | 50.0 | 46.2 | 46.2 | 48.8 |
| Bongard-HOI | concept | 216 | 44.4 | 49.1 | 48.6 | 48.6 | 46.8 |
| Bongard-LOGO | concept | 113 | 27.4 | 29.2 | 26.5 | 33.6 | 31.9 |
| Bongard-RWR+ | concept | 152 | 30.3 | 39.5 | 37.5 | 33.6 | 35.5 |
| STARE | generic | 26 | 46.2 | 61.5 | 46.2 | 53.8 | 50.0 |
| KiVA | kiva | 13 | 61.5 | 84.6 | 76.9 | 76.9 | 69.2 |
| MarsVQA | matrix | 13 | 0.0 | 30.8 | 7.7 | 0.0 | 0.0 |
| PGM | matrix | 94 | 13.8 | 14.9 | 14.9 | 19.1 | 18.1 |
| RAVEN/center_single | matrix | 58 | 27.6 | 10.3 | 22.4 | 27.6 | 25.9 |
| RAVEN/distribute_four | matrix | 60 | 31.7 | 15.0 | 30.0 | 38.3 | 36.7 |
| RAVEN/distribute_nine | matrix | 51 | 45.1 | 17.6 | 37.3 | 37.3 | 35.3 |
| CVR | odd | 93 | 35.5 | 37.6 | 37.6 | 33.3 | 35.5 |

## Loop behaviour

- confident stop: 351/1000 (35%); loop accuracy when confident 51.9, direct accuracy on the same items 47.3
- not confident: 649; loop accuracy 27.3, direct 28.8
- no surviving theory (fell back to direct): 126
- stop round histogram: {1: 226, 'budget': 649, 2: 86, 3: 39}

| Family | N | confident % | conf. loop acc | theories/q | valid/q | calls/q | prompt tok/q | gen tok/q | sec/q |
|---|---|---|---|---|---|---|---|---|---|
| arc | 111 | 46 | 70.6 | 7.6 | 3.6 | 37 | 42.9k | 288 | 168 |
| concept | 481 | 28 | 65.9 | 9.6 | 2.4 | 75 | 25.8k | 181 | 99 |
| generic | 26 | 46 | 66.7 | 7.9 | 3.6 | 20 | 62.1k | 175 | 120 |
| kiva | 13 | 62 | 87.5 | 6.2 | 2.1 | 14 | 3.4k | 89 | 49 |
| matrix | 276 | 28 | 20.5 | 8.1 | 3.1 | 40 | 7.6k | 240 | 63 |
| odd | 93 | 72 | 38.8 | 6.9 | 1.2 | 34 | 4.3k | 132 | 44 |
| ALL | 1000 | 35 | 51.9 | 8.6 | 2.6 | 55 | 21.3k | 203 | 92 |
- loop vs direct: fixes 140, breaks 134
- gated vs direct: fixes 58, breaks 42
- fusion vs direct: fixes 54, breaks 27
- filter vs direct: fixes 54, breaks 32
