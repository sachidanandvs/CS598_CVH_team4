# Plan v5 on RAVEN (VCog rendering): routes R1 and R2, development results and the clean devC check (2026-12-11, night)

Status: **R1 (single shape) and R2 (two-component layouts) built, frozen and checked once on 247 untouched pool items (devC). R3 (grid layouts) was not attempted; those puzzles still go to the frozen v3 Judge. Nothing was run on RAVEN-140.**

Background: [2026-12-11_improvement_diagnosis_and_plan_v5.md](2026-12-11_improvement_diagnosis_and_plan_v5.md) (plan v5; the user approved drawn references and per-benchmark reference positions with "go ahead with what you think is best").

Code: `version2/probes/improve_2026-12-11/`. Frozen pipeline: `raven_v5_frozen_2026-12-11.py` with `raven_v5_views_frozen_2026-12-11.py` (working copies `raven_v5.py`, `raven_v5_views.py`). Outputs in `out/`.

Standing rules: every answer comes from an agent; no direct call; no answer-set agent; code only cuts, masks and enlarges panels by fixed geometry, draws fixed references, and does bookkeeping fixed in advance (listed in §2.4).

## 1. Headline

| Set | n | direct | frozen v3 | v4r | **v5** | v5 vs direct (fixes / breaks, exact McNemar) |
|---|---|---|---|---|---|---|
| **devC, clean (247 pool items never used before; frozen script, one run)** | 247 | 35.6 | 25.1 | 25.5 | **66.4** | 88 / 12, p = 1.9e-15 |
| devC, the four routed layouts | 131 | 35.1 | 9.2 | 9.9 | **87.0** | 70 / 2, p = 1.1e-18 |
| devC, Judge route (grids and the rest; unchanged from v3) | 116 | 36.2 | 43.1 | 43.1 | 43.1 | 18 / 10, p = 0.18 |
| devA + devS, development (tuned here) | 173 | 35.3 | 25.4 | 31.2 | 72.3 | 77 / 13, p = 3.2e-12 |
| devA alone (a random 120 of the pool) | 120 | 40.8 | 29.2 | 30.0 | 69.2 | 47 / 13, p = 1.2e-05 |

Chance is 12.5%. Direct = the CogSense paper prompt (the B0 of the v3 runs on the same items). The team-prompt direct and options-only direct were not run on these sets.

The routed layouts hold up on clean items (87.0% against 88.7% on the development items). Everything still lost is on the Judge route: 47% of devC, and 66 of the 140 test puzzles by the Describer lines the v4r test run saved (routes counted only, no answers read: 14 single, 21 up_down, 22 left_right, 17 in_center, 66 judge).

## 2. The pipeline (`raven_v5`)

### 2.1 Route, from the Describer's own output

The v4r Describer lists the shapes of each of the 16 panels as "position: type". The route is the position pattern it gives in at least 15 of the 16 panels:

| Pattern | Route | Components (sub-panels cut by fixed geometry) |
|---|---|---|
| center | single | the whole panel |
| top + bottom | up_down | the square of half the side round the centre of the upper half; the same for the lower half |
| left + right | left_right | the same for the left and right halves |
| center + center, or outer + inner | in_center | outer: the panel with the central disc (radius 18% of the side) erased; inner: that disc alone, cropped and enlarged |
| anything else (2x2 and 3x3 grids, outer shape with an inner grid, off-centre shapes) | judge | none: every option goes to the frozen v3 Judge, as in v4r |

A white frame (3–5% of the side) is painted over the edge of each sub-panel to hide grid lines and layout dividers.

### 2.2 Perception, per component (every answer is the model's)

| Agent | View | Question | Bookkeeping |
|---|---|---|---|
| Reader | sub-panel, 2x | "What is the shape?" | – |
| Size, circles (by the Reader) | a thin red ring drawn on the sub-panel | "Which is larger: the red circle or the shape with the black outline?" | level = 1 + the number of the largest ring the shape is said to reach beyond |
| Size, other shapes | the inside of the ring erased, two views (white; solid red disc) | "Is any part of a shape visible outside the red circle?" / "Is anything else drawn outside the red disc?"; beyond if either says yes | same |
| Shade | the sub-panel's centre patch edge to edge with a reference grey, both display orders | "Which half is darker?" | level = number of reference greys the patch is darker than |

- Rings sit midway between the size levels the VCog rendering uses in each layout (5 levels; 2 for the outer shape of in_center); reference greys 224 / 160 / 96 / 32 sit between its 5 greys. The levels were found on development panels with the diagnostic measuring tool (`raven_v5_calib.py`); the tool is not used at run time.
- The outer shape of in_center is read for type and size only (its centre is erased).
- Tie rule, fixed before the runs: supports are rounded to 4 decimals and count as yes only if above 0.5. Exactly 0.5 (the two display orders cancel) counts as no.

### 2.3 Reasoning, one table column at a time

For every column in which the options differ (for example "top size"), each option value is put into row 3 and checked:

| Agent | Job |
|---|---|
| Verifier (as in v4r) | "Do all three rows follow one common rule?" → P(yes) |
| Arithmetic Verifier, sum (size and shade columns) | A Calculator agent writes first + second for each row. A row is marked "holds" when that number is the row's third value. A Verifier reads the three marked rows and says whether the rule holds in all three → P(yes) |
| Arithmetic Verifier, difference | the same with first − second |
| Selector | picks the option that matches the predicted values (the value with the highest support in each column) |
| Judge (frozen v3) | separates options with identical table rows |

### 2.4 What code does with the agents' answers (for the user's review)

1. Counts ring and reference-grey answers into a level (rule in §2.2).
2. Takes, per candidate value, the highest P(yes) among its Verifiers, and per column the candidate with the highest support (v4r already did the second).
3. **New:** compares the Calculator's number with the row's third value (string equality) to write "holds" or "does not hold" on the line the arithmetic Verifier reads. The yes/no conclusion is still the Verifier's, but the mark it reads is decided by that comparison. If this is not acceptable under rule 2, run with `VERIFIER=general` (numbers in §4.3).
4. Finds options whose table rows are identical (ties for the Judge), as in v4r.

## 3. Perception checks (development items, against measured values)

Round 3 tables of the 115 routed puzzles of devA + devS (`raven_v5_check.py`):

| Route | Puzzles | Type right | Size level right | Shade level right | Whole table right |
|---|---|---|---|---|---|
| single | 61 | 100% | 99.3% | 100% | 55 |
| up_down | 20 | 99.4% | 100% | 100% | 17 |
| left_right | 16 | 99.0% | 100% | 100% | 12 |
| in_center | 18 | 97.2% | 94.3% | 95.5% | 4 |

What it took (each tried on development items):

| Change | Effect |
|---|---|
| Shade: centre patch of 8% of the side (was 16%) and greys matched to VCog's 5 levels | shade level 100% outside in_center |
| Size level = count of rings said to be passed (round 1) | 94% of panels; squares 76–90%, hexagons 83–93% |
| Size level = largest ring said to be passed (round 2) | 99–100%. The erased views never say "beyond" for a shape inside the ring, but miss a large square or hexagon against a small ring (white view 8–62% right when the shape is two or more levels beyond, red view 58–100%) |
| Same-type red reference outline instead of rings | worse: 68.9% vs 94.0% on single shapes (good only for circles) |
| in_center: outer shape as its own component (type, size), inner mask reduced from 21% to 18% of the side, separate rings for small circles | the outer shape has two sizes in 16 of 18 puzzles; a small outer triangle cut into the old inner mask |

## 4. Development results (devA 120 random pool items + devS 53 single-shape items)

### 4.1 Final development round (round 3 = the frozen pipeline)

| Route | n | direct | frozen v3 | v4r | **v5** | v5 vs direct (fixes / breaks) | v5 vs v3 | v5 vs v4r |
|---|---|---|---|---|---|---|---|---|
| single | 61 | 21.3 | 23.0 | 39.3 | **86.9** | 40 / 0, p = 1.8e-12 | 39 / 0 | 30 / 1 |
| up_down | 20 | 45.0 | 5.0 | 5.0 | **95.0** | 10 / 0, p = 0.002 | 18 / 0 | 18 / 0 |
| left_right | 16 | 62.5 | 6.2 | 6.2 | **87.5** | 6 / 2, p = 0.29 | 13 / 0 | 13 / 0 |
| in_center | 18 | 11.1 | 27.8 | 27.8 | **88.9** | 14 / 0, p = 0.00012 | 11 / 0 | 11 / 0 |
| routed (the four above) | 115 | 29.6 | 18.3 | 27.0 | **88.7** | 70 / 2, p = 1.1e-18 | 81 / 0 | 72 / 1 |
| judge | 58 | 46.6 | 39.7 | 39.7 | 39.7 | 7 / 11, p = 0.48 | – | – |
| all | 173 | 35.3 | 25.4 | 31.2 | **72.3** | 77 / 13, p = 3.2e-12 | 81 / 0, p = 8.3e-25 | 72 / 1, p = 1.6e-20 |

Routed puzzles: exactly one option matches every predicted value in 113 of 115 (the correct one in 102); 1 tie went to the Judge. The frozen script reproduces these numbers (devA 69.2, devS 79.2).

v4r = `raven_v4_frozen_2026-12-11.py` with `MULTI=judge` on the same items.

### 4.2 Rounds

| Round | Change | devA, all 120 | devA, routed 66 | devS, routed 49 |
|---|---|---|---|---|
| direct / frozen v3 / v4r | – | 40.8 / 29.2 / 30.0 | 33.3 / 18.2 / 19.7 | 24.5 / 18.4 / 36.7 |
| 1 | routes, reference levels, count rule | 50.8 | 57.6 | 53.1 |
| 2 | largest-ring rule; in_center reworked | 60.0 | 74.2 | 61.2 |
| 3 | + arithmetic Verifiers | **69.2** | **90.9** | **85.7** |

### 4.3 The Verifier on measured tables (text only, `raven_v5_verifier_probe.py`, 270 size and shade columns of the routed development puzzles)

| Verifier | Best-supported value = correct value |
|---|---|
| general (v4r) | 87.8% (constant 100%, same three values 100%, progression 97%, sum 48%, difference 21%) |
| one Verifier per rule family, highest support | 87.8% (they reject true progression / sum / difference statements: 13–16% accepted) |
| general + arithmetic Verifiers whose rows are judged by a yes/no Row Checker | 86.0% (the Row Checker says yes to "0, 0, 1: third = first + second") |
| **general + arithmetic Verifiers with a Calculator** (frozen) | **98.9%** (size 100%, shade 97.7%) |

In the measured tables the correct value is the only candidate that satisfies one of RAVEN's five rule families in 254 of 258 columns, so the reasoning ceiling is about 98%.

Round 2 is the pipeline with `VERIFIER=general`: 60.0% on devA (routed 74.2%).

### 4.4 Remaining errors on the 115 routed development puzzles (round 3)

| | Puzzles |
|---|---|
| right | 102 |
| wrong, table right, Verifier picked the wrong value | 7 (5 are shape-type progressions such as "hexagon, pentagon, square / circle, hexagon, pentagon / pentagon, square, ?"; 2 are shade progressions shifted by one) |
| wrong, a table value wrong | 6 |

## 5. Clean check on devC

`benches/vcog/raven_devC.jsonl` = the 247 pool items in neither devA nor devS (`raven_v5_make_devC.py`); none was looked at before. The frozen v3 run on them (`runs/vcog_ravendevC_v3`, needed for the Judge's duel answers and the direct / v3 baselines) and the v4r run were made without changing anything in v5. The frozen script then ran once (`out/raven_v5_devC_frozen.jsonl`).

| Route | n | direct | frozen v3 | v4r | **v5** | v5 vs direct (fixes / breaks) | v5 vs v3 | v5 vs v4r |
|---|---|---|---|---|---|---|---|---|
| single | 5 | 0.0 | 40.0 | 60.0 | **100.0** | 5 / 0, p = 0.062 | 3 / 0, p = 0.25 | 2 / 0, p = 0.5 |
| up_down | 38 | 42.1 | 0.0 | 0.0 | **97.4** | 21 / 0, p = 9.5e-07 | 37 / 0, p = 1.5e-11 | 37 / 0, p = 1.5e-11 |
| left_right | 42 | 42.9 | 14.3 | 14.3 | **90.5** | 21 / 1, p = 1.1e-05 | 32 / 0, p = 4.7e-10 | 32 / 0, p = 4.7e-10 |
| in_center | 46 | 26.1 | 8.7 | 8.7 | **73.9** | 23 / 1, p = 3e-06 | 31 / 1, p = 1.5e-08 | 31 / 1, p = 1.5e-08 |
| routed (the four above) | 131 | 35.1 | 9.2 | 9.9 | **87.0** | 70 / 2, p = 1.1e-18 | 103 / 1, p = 1e-29 | 102 / 1, p = 2.1e-29 |
| judge | 116 | 36.2 | 43.1 | 43.1 | 43.1 | 18 / 10, p = 0.18 | – | – |
| all | 247 | 35.6 | 25.1 | 25.5 | **66.4** | 88 / 12, p = 1.9e-15 | 103 / 1, p = 1e-29 | 102 / 1, p = 2.1e-29 |

- Routed puzzles: exactly one option matches every predicted value in 122 of 131 (the correct one in 111); 5 ties went to the Judge.
- devC has only 5 single-shape puzzles because devS had taken the other single-shape pool items.
- Cost: 69.7k calls for 247 puzzles (62k of them cache hits, mostly identical grey patches and repeated Calculator sums), 21 minutes on one server with `QWORKERS=6 CWORKERS=48`. Per puzzle, before caching: about 330 calls on the single route, about 650 on the two-component routes, about 450 on in_center, 16 on the Judge route; nearly all are one-token answers. The Judge's duels come from the v3 run (112 calls per puzzle, about an hour for 247 puzzles on a shared server).

## 6. Issues and caveats

1. **R3 (grid layouts) was not attempted.** 2x2 and 3x3 grids, an outer shape with an inner grid, and off-centre shapes stay with the frozen v3 Judge: 116 of 247 clean items (43.1%), and 66 of the 140 test puzzles by route count. This is now the whole remaining gap. Since R1 and R2 worked, per-slot reading of grids is the obvious next step.
2. **The Calculator comparison is a new kind of bookkeeping** (§2.4 point 3): code compares the Calculator's number with the table value and writes "holds" on the line the Verifier reads. Without it (`VERIFIER=general`) the development numbers are 60.0% on devA and 74.2% on its routed puzzles, against 69.2% and 90.9%. The user has not ruled on this.
3. **Development numbers are tuned.** Ring positions, the largest-ring rule, the in_center geometry, the route threshold (15 of 16 panels) and the choice of Verifier were all set on devA and devS (the Verifier on their measured tables). devC is clean and was run once.
4. **The references are specific to the VCog rendering** (5 sizes, 5 greys, its layout geometry and polygon sizes). CogSense's RAVEN uses 6 sizes and 10 greys and would need its own reference positions.
5. **in_center is the weakest route** (73.9% on devC against 88.9% on development items). Known causes: the outer shape's fill is not read; inner shapes are small (type 97%, size 94%, shade 96% of panels right on development items); a few outer-shape-with-one-off-centre-inner puzzles are routed here although the rings assume a centred shape.
6. **Type progressions with a wrap** ("hexagon, pentagon, square / circle, hexagon, pentagon / pentagon, square, ?") are 5 of the 7 Verifier errors left on development items. No fix was tried.
7. **The script is still probe-style**: it reads the Judge's duel answers from a v3 run on the same items (as v4r does), so a v3 run must exist first.
8. **Baselines on these sets are the paper-prompt direct and frozen v3 only.** Team-prompt direct and options-only direct were not run on devA, devS or devC.
9. Failed attempts, kept as switches or probes: same-type reference outlines for size (`SIZE=ref`), one Verifier per rule family (`VERIFIER=specific`), a yes/no Row Checker for sums.
10. The session restarted once during the work (about 21:22); no output was lost, some scratch analysis scripts were. The numbers above were all recomputed from files in `out/` after the restart.

## 7. How to run

```
cd CS598_cvh/version2
# frozen v5 on a bench file (needs the v3 run on the same items for the Judge's duel answers)
CMD="../improve_2026-12-11/raven_v5_frozen_2026-12-11.py benches/vcog/raven_devC.jsonl runs/vcog_ravendevC_v3 ../improve_2026-12-11/out/raven_v5_devC_frozen.jsonl v2h100" \
  QWORKERS=6 CWORKERS=48 sbatch --export=ALL probes/matrix_2026-12-11/probe.sbatch
# RAVEN-140 (NOT run yet)
CMD="../improve_2026-12-11/raven_v5_frozen_2026-12-11.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 ../improve_2026-12-11/out/raven_v5_test140.jsonl v2h100" \
  QWORKERS=6 CWORKERS=48 sbatch --export=ALL probes/matrix_2026-12-11/probe.sbatch
# scores by route against direct / v3 / v4r
python probes/improve_2026-12-11/raven_v5_score.py "label" out/raven_v5_test140.jsonl:runs/vcog_raven140_v3:../matrix_2026-12-11/out/raven_v4_test140.jsonl
```

Environment switches (development only; the frozen defaults are `VERIFIER=arith`, `SIZE=rings`): `VERIFIER=general`, `ONLY=<route>`, `LIMIT=n`.

| File (`version2/probes/improve_2026-12-11/`) | What |
|---|---|
| `raven_v5_frozen_2026-12-11.py`, `raven_v5_views_frozen_2026-12-11.py` | the frozen pipeline and its fixed-geometry views |
| `raven_v5_make_devC.py` | builds `benches/vcog/raven_devC.jsonl` (the 247 pool items in neither devA nor devS) |
| `raven_v5_calib.py` | diagnostic: measured sizes and greys per layout on development panels → `out/raven_v5_truth_dev.json` |
| `raven_v5_check.py`, `raven_v5_size_diag.py` | diagnostics: perception against the measured values |
| `raven_v5_verifier_probe.py`, `raven_v5_refshape_probe.py` | probes: Verifier designs on measured tables; same-type reference outlines |
| `raven_v5_score.py` | by-route scores with exact McNemar tests |
| `out/raven_v5_dev{A,S}_r{1,2,3}.jsonl`, `out/raven_v5_devC_frozen.jsonl`, `out/raven_v4r_dev{A,S,C}.jsonl` | runs |
