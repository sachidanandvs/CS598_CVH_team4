# Plan v5 on RAVEN-140 ("v5b"): the frozen test run (2026-12-11, late night)

Status: **v5b frozen and run once on RAVEN-140: 63.6% (direct 42.9%, team-prompt direct 51.4%, v4r 27.1%). First agents-only method above direct on RAVEN. Issues and next steps in §4–§5, awaiting the user.**

How the routes were built and checked on development items: [2026-12-11_v5_raven_dev_results.md](2026-12-11_v5_raven_dev_results.md). Diagnosis and plan: [2026-12-11_improvement_diagnosis_and_plan_v5.md](2026-12-11_improvement_diagnosis_and_plan_v5.md).

Code: `version2/probes/improve_2026-12-11/raven_v5b_frozen_2026-12-11.py` with `raven_v5_views_frozen_2026-12-11.py` (both read-only). Outputs: `out/raven_v5b_test140.jsonl`, `out/raven_v5b_devC.jsonl`, `out/raven_v5mark_test140.jsonl`.

## 1. Headline (RAVEN-140, one run of the frozen script)

| Route (chosen from the Describer's output) | n | direct | team direct | options-only | frozen v3 | v4r | **v5b** | v5b vs direct (fixes / breaks) | v5b vs team direct |
|---|---|---|---|---|---|---|---|---|---|
| **all** | 140 | 42.9 | 51.4 | 48.6 | 22.9 | 27.1 | **63.6** | 46 / 17, p = 0.00034 | 36 / 19, p = 0.030 |
| single shape | 14 | 35.7 | 57.1 | 64.3 | 0.0 | 42.9 | **85.7** | 8 / 1 | 5 / 1 |
| top + bottom | 21 | 42.9 | 57.1 | 61.9 | 4.8 | 4.8 | **85.7** | 10 / 1 | 8 / 2 |
| left + right | 22 | 45.5 | 45.5 | 54.5 | 4.5 | 4.5 | **86.4** | 11 / 2 | 12 / 3 |
| outer + inner | 17 | 35.3 | 47.1 | 41.2 | 11.8 | 11.8 | **70.6** | 6 / 0 | 5 / 1 |
| the four routed layouts | 74 | 40.5 | 51.4 | 55.4 | 5.4 | 13.5 | **82.4** | 35 / 4, p = 3.4e-07 | 30 / 7, p = 0.00019 |
| Judge route (grids and the rest; unchanged from v3) | 66 | 45.5 | 51.5 | 40.9 | 42.4 | 42.4 | 42.4 | 11 / 13 | 6 / 12 |

Exact McNemar tests, paired on the same items. Against v4r on all 140: 51 fixes / 0 breaks. Against options-only direct: 38 / 17, p = 0.0065. Chance is 12.5%.

Clean check before the test run (`raven_devC`, 247 pool items never used for development, frozen v5b): **66.0%** against direct 35.6% (88 / 13, p = 7.5e-15); routed layouts 86.3% (131 puzzles), Judge route 43.1% (116).

## 2. What v5b does

Full description in the development write-up §2. In short:

| Step | Agent / bookkeeping |
|---|---|
| Route | The v4r Describer lists the shapes of each panel as "position: type". The position pattern found in at least 15 of 16 panels picks the route: centre → single; top + bottom; left + right; centre + centre or outer + inner; anything else → Judge. |
| Views | Code cuts one sub-panel per component by fixed geometry. |
| Type | Reader, one word. |
| Size | Fixed rings round the sub-panel centre. Circle: "which is larger, the red circle or the shape". Other shapes: the inside of the ring erased, two views, "is anything visible outside". Level = 1 + the largest ring passed. |
| Shade | Centre patch edge to edge with each of four reference greys, "which half is darker", both orders. Level = number of greys it is darker than. |
| Verifier | Per column in which the options differ, each option value is put into row 3: the v4r Verifier, plus two arithmetic Verifiers for size and shade (sum, difference) in which a Calculator agent works out first ± second of each row and the Verifier compares that number with the third value. The best-supported value is the prediction. |
| Selector, Judge | As v4r: Selector picks the matching option; the frozen v3 Judge breaks ties and answers every Judge-route puzzle. |

About 330 calls per single-shape puzzle, 650 per two-component puzzle, 450 per outer + inner puzzle, nearly all one-token answers; many repeat between puzzles and are cache hits. The 140-item run took 11 minutes.

## 3. The arithmetic check: two variants, both fixed before the test run

The development version had code compare the Calculator's number with the row's third value and write "holds / does not hold" on the line the Verifier reads. That is code stating whether a rule holds, so the primary frozen version (v5b) leaves the mark out: the Verifier reads the Calculator's number and the third value and judges it itself.

| | development, routed (115) | development, all (173) | devC, all (247) | **RAVEN-140, all** | RAVEN-140, routed (74) |
|---|---|---|---|---|---|
| **v5b: no code mark (primary)** | 85.2 | 69.9 | 66.0 | **63.6** | 82.4 |
| code mark (secondary) | 88.7 | 72.3 | 66.4 | 65.7 | 86.5 |
| general Verifier only (round 2 of development) | 74.2 (devA routed) | 60.0 (devA) | not run | not run | – |

The primary variant was chosen on principle before either test run, not on these numbers.

## 4. Issues

1. **Grid layouts are the whole remaining gap.** 66 of 140 puzzles (2 x 2, 3 x 3, outer shape with inner grid, off-centre shapes) still go to the v3 Judge at 42.4%, below direct (45.5%) and team direct (51.5%) on the same puzzles. Step R3 was not attempted.
2. **Outer + inner is the weakest routed layout** (70.6% here, 73.9% on devC, 88.9% on development): the outer fill is not read, inner shapes are small, and a few puzzles with an off-centre inner shape are routed there.
3. **References are specific to the VCog rendering** (5 sizes, 5 greys, its layout geometry). Ring radii, grey values and crop boxes were set from development panels with the measuring tool; nothing is measured at run time. Another rendering (CogSense RAVEN: 6 sizes, 10 greys) needs its own references.
4. **Drawn references are new under rule 2** (rings, reference greys, erased discs). The user delegated the decision ("go ahead with what you think is best"); it must be stated as part of the method.
5. **The Calculator.** The 8B model cannot check sums inside a yes/no call (sum columns 48%, difference columns 21% right with the general Verifier on measured tables), so a separate Calculator call does the arithmetic. It is an agent call, not code.
6. **Type progressions that wrap round** account for most Verifier errors left on development items.
7. **Development numbers are tuned** (ring positions, the largest-ring rule, outer + inner geometry, the 15-of-16 threshold, Verifier choice, all on devA / devS). devC and RAVEN-140 were each run with a frozen script.
8. **Two variants were run on RAVEN-140** (§3). Both were fixed beforehand and both are reported; the primary is the one without the code mark.
9. **Probe-style code**: the script reads the Judge's duels from the v3 run on the same items.
10. **Baselines on devC** are the paper-prompt direct, v3 and v4r only; team-prompt direct and options-only were not run there.

## 5. Proposed next steps (not started)

| # | Step | Why |
|---|---|---|
| A | Grid layouts (R3): per-slot "empty or shape", then the same type / size / shade questions per occupied slot, with count and position columns. Develop on the Judge-route puzzles of devA; devC's Judge-route puzzles (116) stay a clean check only if they are not looked at. | 47% of RAVEN-140 at 42.4%. |
| B | Outer + inner: read the outer fill, tighten the route for off-centre inner shapes. | 70.6% against 86% for the other routed layouts. |
| C | Carry the route to CogSense's RAVEN items with CogSense references (the single-shape probe there gave 63.8–69.0% against 27.6% direct). | Would lift the matrix family on CogSense-Bench. |
| D | Proposal controls on RAVEN (one-conversation control, chain-of-thought, vote with the same number of calls) and moving v5b into `run.py`. | Still missing. |

## 6. How to reproduce

```
cd CS598_cvh/version2
CMD="../improve_2026-12-11/raven_v5b_frozen_2026-12-11.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 ../improve_2026-12-11/out/raven_v5b_test140.jsonl v2h100" \
  VERIFIER=arith_plain QWORKERS=6 CWORKERS=48 sbatch --export=ALL probes/matrix_2026-12-11/probe.sbatch      # VERIFIER=arith = the code-mark variant
cd probes/improve_2026-12-11
python raven_v5_score.py "RAVEN-140" out/raven_v5b_test140.jsonl:runs/vcog_raven140_v3:../matrix_2026-12-11/out/raven_v4_test140.jsonl
python raven_v5_baselines.py out/raven_v5b_test140.jsonl        # against team direct and options-only direct
```

## 7. Addendum, 2026-12-12 morning: user decisions and the whole-grid reading probe

User decisions (2026-12-12):
- **The variant without the code mark (63.6%) stays the reported one.** The code-mark variant counts as code doing reasoning.
- **Concern raised, open:** drawing rings and reference greys looks like knowing the benchmark; a visual-reasoning method should be generic. The user asked whether the model can assign size and shade itself from the whole grid.

Note on the no-mark arithmetic Verifier: on the walkthrough puzzle (raven_d830edba25) it gave 0.977 / 0.998 / 1.000 / 0.999 / 0.500 to sizes 1–5 (correct: 3); the code-mark variant gave 0 / 0 / 1 / 0 / 0. On RAVEN-140 the two best-supported values of a size or shade column are within 0.05 in 31 of 189 columns without the mark, 9 with it.

Probe (`whole_grid_probe.py`; development items only: the 58 CogSense single-shape puzzles with measured truth). One call per puzzle: one image with the 3 x 3 grid and the 8 options, labels only, nothing else drawn; the model gives every panel a size number and a shade number. Scored end to end with the unchanged Verifier + Selector + Judge (`ruler_end2end.py` with SIZE_FILE / SHADE_FILE).

| How size and shade are read | Size, panel right | Shade, panel right | Two panels one level apart put in the right order (size / shade) | Puzzles solved |
|---|---|---|---|---|
| direct, one shot | – | – | – | 27.6% |
| whole grid, the model's own numbering (MODE=rank) | 20.9% | 13.7% | 30.7% / 23.4% | 19.0% |
| whole grid, scale told (size 1–6, shade 0–9; MODE=scale) | 28.7% | 30.5% | 37.3% / 40.5% | 27.6% |
| panels compared in pairs, no drawn reference (v4r) | 28.3% | 88.0% (rank) | – | 43.1% |
| rings and reference greys (v5) | 96.0% | 89.2% | – | 63.8 / 69.0% |
| measured truth (ceiling of the reasoning half) | 100% | 100% | – | 79.3% |

The whole-grid reading uses about 3 to 4 distinct levels per puzzle where 5 (size) and 6 (shade) occur, and no puzzle gets a fully right size table. It does not beat direct.

Outputs: `out/whole_grid_rank.jsonl`, `out/whole_grid_scale.jsonl`, `out/ruler_end2end_ruler_wg_rank.json`, `out/ruler_end2end_ruler_wg_scale.json`; example sheet and the walkthrough images in `out/walkthrough/`. Next step awaits the user's choice (keep references / one untuned reference ladder / no references).
