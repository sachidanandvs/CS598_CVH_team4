# dev100_v1: 100 items

## Overall (accuracy %)

| Rule | All | dev-100 part | held-out part |
|---|---|---|---|
| direct | 38.0 (n=100) | 38.0 (n=100) | nan (n=0) |
| loop | 37.0 (n=100) | 37.0 (n=100) | nan (n=0) |
| gated | 42.0 (n=100) | 42.0 (n=100) | nan (n=0) |
| fusion | 41.0 (n=100) | 41.0 (n=100) | nan (n=0) |
| filter | 46.0 (n=100) | 46.0 (n=100) | nan (n=0) |

## By dimension

| Dimension | N | paper greedy | direct | loop | gated | fusion | filter |
|---|---|---|---|---|---|---|---|
| Fluid Intelligence | 27 | 31.2 | 33.3 | 7.4 | 29.6 | 33.3 | 29.6 |
| Crystallized Intelligence | 37 | 34.8 | 43.2 | 48.6 | 48.6 | 48.6 | 56.8 |
| Visuospatial Cognition | 11 | 31.0 | 45.5 | 27.3 | 45.5 | 45.5 | 63.6 |
| Mental Simulation | 16 | 45.3 | 37.5 | 62.5 | 50.0 | 50.0 | 43.8 |
| Visual Routines | 9 | 40.9 | 22.2 | 44.4 | 33.3 | 11.1 | 33.3 |
| Overall | 100 | 35.5 | 38.0 | 37.0 | 42.0 | 41.0 | 46.0 |

## By source

| Source | Family | N | direct | loop | gated | fusion | filter |
|---|---|---|---|---|---|---|---|
| ARC-AGI | arc | 3 | 66.7 | 66.7 | 66.7 | 66.7 | 66.7 |
| ARC-AGI-2 | arc | 8 | 12.5 | 37.5 | 25.0 | 12.5 | 12.5 |
| Bongard-HOI | concept | 22 | 54.5 | 54.5 | 59.1 | 54.5 | 63.6 |
| Bongard-LOGO | concept | 11 | 45.5 | 27.3 | 45.5 | 45.5 | 63.6 |
| Bongard-RWR+ | concept | 15 | 26.7 | 40.0 | 33.3 | 40.0 | 46.7 |
| STARE | generic | 3 | 33.3 | 100.0 | 66.7 | 100.0 | 66.7 |
| KiVA | kiva | 2 | 100.0 | 100.0 | 100.0 | 100.0 | 100.0 |
| MarsVQA | matrix | 1 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| PGM | matrix | 9 | 11.1 | 11.1 | 11.1 | 22.2 | 11.1 |
| RAVEN/center_single | matrix | 6 | 50.0 | 16.7 | 50.0 | 50.0 | 50.0 |
| RAVEN/distribute_four | matrix | 6 | 16.7 | 0.0 | 16.7 | 16.7 | 16.7 |
| RAVEN/distribute_nine | matrix | 5 | 80.0 | 0.0 | 60.0 | 60.0 | 60.0 |
| CVR | odd | 9 | 22.2 | 44.4 | 33.3 | 11.1 | 33.3 |

## Loop behaviour

- confident stop: 27/100 (27%); loop accuracy when confident 59.3, direct accuracy on the same items 44.4
- not confident: 73; loop accuracy 28.8, direct 35.6
- no surviving theory (fell back to direct): 14
- stop round histogram: {1: 19, 'budget': 73, 2: 5, 3: 3}

| Family | N | confident % | conf. loop acc | theories/q | valid/q | calls/q | prompt tok/q | gen tok/q | sec/q |
|---|---|---|---|---|---|---|---|---|---|
| arc | 11 | 36 | 75.0 | 8.6 | 3.6 | 41 | 48.5k | 318 | 11 |
| concept | 48 | 23 | 72.7 | 9.8 | 2.0 | 74 | 24.7k | 184 | 29 |
| generic | 3 | 33 | 100.0 | 7.0 | 4.7 | 20 | 27.1k | 141 | 5 |
| kiva | 2 | 50 | 100.0 | 6.0 | 1.5 | 12 | 3.0k | 90 | 2 |
| matrix | 27 | 11 | 0.0 | 8.1 | 3.0 | 40 | 7.7k | 262 | 25 |
| odd | 9 | 78 | 42.9 | 6.8 | 1.6 | 35 | 4.4k | 124 | 11 |
| ALL | 100 | 27 | 59.3 | 8.8 | 2.5 | 55 | 20.6k | 211 | 23 |
- loop vs direct: fixes 17, breaks 18
- gated vs direct: fixes 7, breaks 3
- fusion vs direct: fixes 7, breaks 4
- filter vs direct: fixes 10, breaks 2
