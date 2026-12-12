# One generic system for both benchmarks ("v7"): development and the frozen test runs (2026-12-12, afternoon)

Status: **frozen and run once on MaRs-VQA test 384, RAVEN-140 and the 247-item confirmation set (raven_devC). MaRs-VQA 56.0% (direct 25.5%); RAVEN-140 24.3% (direct 42.9%). Issues in §6; nothing was changed after the test runs.**

This is step 2 of the three steps the user approved on 2026-12-12 at 13:25 (steps 1 and 3, reasoning on true attribute tables, are written up separately by the main session).

**Purpose.** The reported systems (MaRs-VQA "v5m" 65.9%; RAVEN "v5b" 63.6%, untuned marks 52.9%, no marks 46.4%) use prompts, views and bookkeeping written per benchmark. This run measures what the same idea gives with **no benchmark-specific help**: one script, one code path, one set of prompts for any 3×3 matrix file. The tuned systems are upper bounds next to it.

Code: `version2/probes/generic_2026-12-12/generic_v7.py` (development, three switches), `generic_v7_frozen_2026-12-12.py` (read-only, frozen at 13:48 before any test item), `generic_report.py` (scoring). Outputs in `out/`. Server: v2h100 only.

## 1. Headline

| Test set | n | direct, benchmark prompt | direct, team prompt | Judge alone (v3) | tuned system | **generic** | generic vs direct (fixes / breaks) | generic vs tuned |
|---|---|---|---|---|---|---|---|---|
| **MaRs-VQA, test** | 384 | 25.5 | 29.9 | 27.6 | 65.9 (v5m) | **56.0** | 155 / 38, p = 5.7e-18 | 35 / 73, p = 0.00033 |
| **RAVEN-140** | 140 | 42.9 | 51.4 | 22.9 | 63.6 (v5b) | **24.3** | 18 / 44, p = 0.0013 | 6 / 61, p = 1.5e-12 |
| RAVEN confirmation set (devC) | 247 | 35.6 | not run | 25.1 | 66.0 (v5b) | **26.3** | 38 / 61, p = 0.027 | 14 / 112, p = 3.7e-20 |

Exact McNemar tests, paired on the same items. One run of the frozen script per set.

**In one sentence:** without benchmark-specific help the method keeps most of its gain on MaRs-VQA (56.0 against 65.9 tuned, 25.5 direct) and is clearly **worse than direct answering** on RAVEN (24.3 against 42.9), at the level of the Judge alone.

## 2. What the generic system is

Nothing in the script depends on the benchmark. From an item it reads the grid image, the option images and how many options there are.

| Step | Who | What |
|---|---|---|
| Describer | model, one call per panel (8 cells + every option), panel enlarged 3× | every object as `<position>: <shape>, <colour>, <size>` |
| Table | code (bookkeeping) | objects in reading order (top row first, left to right); one column per object and attribute (shape, colour, size), plus a column with the number of objects listed. Missing objects are `none`. No vocabulary, no filtering. |
| Verifier | model, one call per candidate value | for every column in which the options differ, each option value is put into row 3: "do all three rows follow one common rule?", P(yes) |
| Selection | code tally fixed in advance | per option, the sum over the checked columns of log P(yes) of the option's own value (floor 0.001); best total wins |
| Judge | frozen v3 duels, read from the v3 run on the same items | options with equal totals |

Not used: drawn rings or greys, layout routes, crop boxes, fixed places, shape vocabularies, RAVEN's rule list, the Calculator, a Selector call, divider filtering.

**Describer prompt (frozen):**

```
One panel of a visual puzzle.
<image>
List every object in this panel, one after another, in exactly this form:
<position>: <shape>, <colour>, <size>; <position>: <shape>, <colour>, <size>
- position: where the object sits in the panel, one of: top-left, top, top-right, left, center, right, bottom-left, bottom, bottom-right. If one object is inside another, list the outer one first.
- shape: a short name with its distinguishing detail if it has one (for example: triangle, hollow circle, star with five points)
- colour: the colour of its fill, one of: red, orange, yellow, green, blue, purple, pink, brown, white, light grey, grey, dark grey, black
- size: small, medium or large
Thin lines that only frame or divide the panel are not objects. If the panel is empty, answer 'empty'. Answer with the one line only.
```

**Verifier prompt (frozen), one wording for every column and benchmark:**

```
A 3x3 puzzle. The values below are the <attribute> of object <i> (objects counted from the top-left, row by row) of each panel ('none' = no such object). One rule must hold along every row, the same rule in all three rows (for example: the same value across the row; the same three values in every row, in the same or a different order; a steady change from left to right).
Row 1: a | b | c
Row 2: d | e | f
Row 3: g | h | <candidate>
Do all three rows follow one common rule? Answer yes or no.
```

For the count column the first sentence reads "The values below are the number of objects in each panel."

## 3. Development (variants chosen on development items only, applied identically to both benchmarks)

Development items: MaRs-VQA dev 96 (the 16 development source puzzles, seed 0), raven_devA 120, raven_devS 53. Four variants were run; no others.

| Variant | Size and shade | Verifier rule sentence | Calculator | MaRs dev (96) | raven_devA (120) | raven_devS (53) | pooled (269) |
|---|---|---|---|---|---|---|---|
| **A (frozen)** | words | basic | no | **56.2** | **30.8** | 28.3 | **39.4** (106) |
| B | words | + "the third value is the sum or the difference of the first two" | no | 51.0 | 29.2 | 30.2 | 37.2 (100) |
| C | numbers 1–5 inside the three-field form | + sum or difference | no | 47.9 | 25.0 | 18.9 | 32.0 (86) |
| D | numbers 1–5, four-field form with its own darkness column | + sum or difference | yes, on numeric columns (no code mark) | 50.0 | 25.0 | 15.1 | 32.0 (86) |

- A was chosen on the pooled count. The differences between A and B are within noise; C and D are clearly worse.
- In variant C the model dropped a field in two thirds of the objects (707 of 1065 on devS: "center: circle, 4; 5"), which is why D used a four-field form. D follows the form but its numbers are not consistent between panels.
- Reference points on the same development items: direct 24.0 / 40.8 / 22.6; Judge alone 29.2 / 29.2 / 17.0; tuned systems 72.9 (MaRs v5m) and 69.9 on devA + devS (RAVEN v5b).
- RAVEN development items by the tuned system's layout route: covered layouts (115) 26.1%, grid layouts (58) 37.9%.

## 4. Test runs

### 4.1 MaRs-VQA, 384 test items

| Subset | n | direct | team direct | Judge alone | earlier pipeline (v4m) | tuned (v5m) | **generic** | generic vs direct | generic vs v5m | generic vs v4m |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 384 | 25.5 | 29.9 | 27.6 | 60.4 | 65.9 | **56.0** | 155 / 38, p = 5.7e-18 | 35 / 73, p = 0.00033 | 44 / 61, p = 0.12 |
| pd | 192 | 25.0 | 24.5 | 28.1 | 66.7 | 74.0 | **65.1** | 96 / 19, p = 1.4e-13 | 17 / 34, p = 0.024 | 25 / 28, p = 0.78 |
| md | 192 | 26.0 | 35.4 | 27.1 | 54.2 | 57.8 | **46.9** | 59 / 19, p = 6.4e-06 | 18 / 39, p = 0.0075 | 19 / 33, p = 0.07 |

Against team-prompt direct: 144 / 44, p = 1.3e-13 (all); 93 / 15 (pd); 51 / 29, p = 0.018 (md).

- Tied puzzles 36 (15 right); untied 348 (200 right, 57%). Exactly one option has the best value in every checked column: 141 puzzles, 121 right (86%).
- 10.5 columns checked per puzzle; 3.5 objects listed per panel; about 37 calls per puzzle; 13 minutes for the 384 items (with two other jobs on the same server).
- The generic system is statistically indistinguishable from the earlier MaRs pipeline (v4m, 60.4), which is the same design with a MaRs shape vocabulary, a Selector call and code that drops the grey dividers.

### 4.2 RAVEN-140

| Layout (route of the tuned system) | n | direct | team direct | Judge alone | tuned marks | untuned marks | no marks | **generic** | generic vs direct | generic vs tuned |
|---|---|---|---|---|---|---|---|---|---|---|
| **all** | 140 | 42.9 | 51.4 | 22.9 | 63.6 | 52.9 | 46.4 | **24.3** | 18 / 44, p = 0.0013 | 6 / 61, p = 1.5e-12 |
| one centred shape | 14 | 35.7 | 57.1 | 0.0 | 85.7 | 64.3 | 50.0 | 14.3 | 1 / 4 | 0 / 10 |
| top + bottom | 21 | 42.9 | 57.1 | 4.8 | 85.7 | 71.4 | 57.1 | 28.6 | 5 / 8 | 0 / 12 |
| left + right | 22 | 45.5 | 45.5 | 4.5 | 86.4 | 59.1 | 54.5 | 36.4 | 3 / 5 | 1 / 12 |
| outer + inner | 17 | 35.3 | 47.1 | 11.8 | 70.6 | 52.9 | 35.3 | 5.9 | 1 / 6 | 0 / 11 |
| covered layouts | 74 | 40.5 | 51.4 | 5.4 | 82.4 | 62.2 | 50.0 | **23.0** | 10 / 23, p = 0.035 | 1 / 45, p = 1.3e-12 |
| grid layouts | 66 | 45.5 | 51.5 | 42.4 | 42.4 | 42.4 | 42.4 | **25.8** | 8 / 21, p = 0.024 | 5 / 16, p = 0.027 |

Against team-prompt direct: 12 / 50, p = 1.2e-06. Against untuned marks: 12 / 52. Against no marks: 14 / 45. Against the Judge alone: 20 / 18, p = 0.87.

- Tied puzzles 37 (10 right); untied 103 (24 right, 23%). Exactly one option matches: 32 puzzles, 7 right.
- 9.6 columns checked per puzzle; 2.6 objects listed per panel; about 45 calls per puzzle; 10 minutes.
- On the grid layouts, where the tuned systems only have the Judge, the generic table is worse than the Judge (25.8 against 42.4).

### 4.3 RAVEN confirmation set (raven_devC, 247)

| | n | direct | Judge alone | tuned marks | untuned marks | no marks | **generic** | generic vs direct | generic vs tuned |
|---|---|---|---|---|---|---|---|---|---|
| all | 247 | 35.6 | 25.1 | 66.0 | 55.1 | 44.9 | **26.3** | 38 / 61, p = 0.027 | 14 / 112, p = 3.7e-20 |
| covered layouts | 131 | 35.1 | 9.2 | 86.3 | 65.6 | 46.6 | **22.1** | 18 / 35, p = 0.027 | 1 / 85 |
| grid layouts | 116 | 36.2 | 43.1 | 43.1 | 43.1 | 43.1 | **31.0** | 20 / 26, p = 0.46 | 13 / 27, p = 0.038 |

Team-prompt direct was not run on this set. Same picture as RAVEN-140.

## 5. Reading of the result

- **MaRs-VQA.** A generic describe → table → verify → tally pipeline more than doubles direct answering (56.0 against 25.5) with nothing written for the benchmark. The tuned system adds 10 points (place-by-place reading of Y panels, divider handling, shape vocabulary).
- **RAVEN.** The same pipeline is 19 points below direct answering and 39 below the tuned system. Size and shade named in words (three size words, five grey words) cannot carry RAVEN's five size and five grey levels: the correct option's table row is identical to another option's row in 69 of 140 puzzles, and puzzles without a tie are right only 23% of the time. All of RAVEN's gain in the tuned systems comes from the comparison-based reading of size and shade and from the per-layout crops.
- Direct answering on RAVEN draws on the answer set (options-only direct 48.6), which the generic system by construction cannot use; that is part of why it falls below direct there.

## 6. Issues (not fixed; rule 8)

1. **RAVEN: the generic system loses to direct answering** on RAVEN-140 (p = 0.0013) and on the confirmation set (p = 0.027). It should be reported as it is.
2. **Named sizes and shades are too coarse and not consistent between panels** (2.8 distinct size words per RAVEN puzzle). Asking for numbers instead made things worse (variants C, D).
3. **The Describer lists the grey divider of MaRs panels as an object** although the prompt says dividing lines are not objects: 985 of 4608 test panels contain a grey or light-grey line or Y-shaped entry (21%). The generic table keeps them; the tuned system removes them by code.
4. **Object order is the only link between panels.** When a panel lists one object more or fewer, every later column shifts. In 142 of 384 MaRs test puzzles the options list different numbers of objects.
5. **Ties.** 36 MaRs and 37 RAVEN test puzzles end in a tie decided by the Judge (42% and 27% right).
6. **Choices that are generic but not neutral.** The colour list (eight colours plus five greys), the three size words, the nine positions, the three examples of shape names and the three example rules in the Verifier sentence were written by us with both benchmarks in mind. Variant choice used both development sets pooled.
7. **Variant A against B is not a reliable difference** (106 against 100 of 269). The Calculator was tried only together with numeric levels (variant D), not with words.
8. **Test sets reused.** RAVEN-140 has now been run with seven frozen systems (v3, v4r, v5b, the code-mark variant, untuned marks, no marks, generic), raven_devC with the same family except that it was a confirmation set only, and MaRs-VQA test with four (v3, v4m, v5m, generic). All are reported.
9. **Not done:** a MaRs-VQA breakdown by panel arrangement (sectors / sub-blocks / free), team-prompt direct on the confirmation set, the same-budget controls of the proposal.
10. **Probe-style code** as before: the Judge's answers are read from the stored v3 runs.

## 7. How to reproduce

```
cd CS598_cvh/version2
S=../generic_2026-12-12/generic_v7_frozen_2026-12-12.py; O=../generic_2026-12-12/out
CMD="$S benches/vcog/mars480.jsonl runs/vcog_mars480_v3 $O/generic_mars_test.jsonl v2h100" SUBSET=test LEVELS=words RULE=basic CALC=0 QWORKERS=6 CWORKERS=32 \
  sbatch --export=ALL probes/matrix_2026-12-11/probe.sbatch
CMD="$S benches/vcog/raven140.jsonl runs/vcog_raven140_v3 $O/generic_test140.jsonl v2h100" LEVELS=words RULE=basic CALC=0 QWORKERS=6 CWORKERS=32 \
  sbatch --export=ALL probes/matrix_2026-12-11/probe.sbatch
CMD="$S benches/vcog/raven_devC.jsonl runs/vcog_ravendevC_v3 $O/generic_devC.jsonl v2h100" LEVELS=words RULE=basic CALC=0 QWORKERS=6 CWORKERS=32 \
  sbatch --export=ALL probes/matrix_2026-12-11/probe.sbatch
cd probes/generic_2026-12-12
python generic_report.py mars_test out/generic_mars_test.jsonl
python generic_report.py raven140  out/generic_test140.jsonl
python generic_report.py devC      out/generic_devC.jsonl
```

Development variants: `generic_v7.py` with `LEVELS=words|numbers|numbers4`, `RULE=basic|combine`, `CALC=0|1`; outputs `out/{A,B,C,D}_{marsdev,devA,devS}.jsonl` (`SUBSET=dev` for the MaRs file). All calls are cached.

| File | Content |
|---|---|
| `generic_v7.py` | development script |
| `generic_v7_frozen_2026-12-12.py` | frozen copy (identical code; header records the freeze) |
| `generic_report.py` | paired scoring against direct, team direct, the Judge and the tuned systems |
| `out/generic_mars_test.jsonl`, `out/generic_test140.jsonl`, `out/generic_devC.jsonl` | the three test runs (per puzzle: Describer lines, table, supports, totals, ties) |
| `out/{A,B,C,D}_*.jsonl`, `out/smoke_*.jsonl` | development and smoke runs |
