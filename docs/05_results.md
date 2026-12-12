# 5. Results

Every number here can be recomputed from the stored outputs with the commands in `03_reproduce.md` §3.2.

## 5.1 How to read the numbers

- Accuracy in percent. One model throughout: Qwen3-VL-8B-Instruct, greedy decoding, no training.
- Every system was frozen as a script before its single run on test items.
- **Paired tests.** Systems are compared on the same items with the exact McNemar test. "Fixes / breaks" = items the baseline gets wrong and the system right / the reverse.
- **Two direct baselines.** *Benchmark prompt*: the zero-shot multiple-choice prompt of the CogSense-Bench evaluation code, letter only. *Team prompt*: the team's own direct prompt with separately labelled option images. The prompt alone moves direct by 5–8 points, so every comparison names which one it uses.
- **Never merge rows.** Each benchmark and each variant is its own row. No number combines two methods.
- **Names in the course report.** The report uses other names for the same things: benchmark prompt = "Direct-G", team prompt = "Direct-T", fixes / breaks = n+ / n−, options-only = "candidates-only control", Judge = "Pairwise Judge", tuned / untuned marks = "calibrated / uniform references", confirmation set = "hold-out split", the final systems of §5.2–5.4 = "candidate verification", and §5.9's variant = "predict-then-match".

### Splits

| Benchmark | Development (choices were made here) | Reported on |
|---|---|---|
| MaRs-VQA (480 items from 80 source puzzles) | 16 source puzzles = 96 items | the other **384 items** |
| RAVEN (560 items) | 173 of the 420 pool items (`raven_devA` 120 + `raven_devS` 53) | **RAVEN-140**, a fixed seeded sample; plus a confirmation set of the other 247 pool items (`raven_devC`), run once per frozen system |

## 5.2 Headline

| System | MaRs-VQA, 384 (chance 25) | RAVEN-140 (chance 12.5) |
|---|---|---|
| direct, benchmark prompt | 25.5 | 42.9 |
| direct, team prompt | 29.9 | 51.4 |
| options-only: benchmark prompt with the grid image removed (diagnostic) | 36.2 | 48.6 |
| Judge alone (pairwise duels, no table) | 27.6 | 22.9 |
| 42 sampled team-prompt direct answers, majority vote (§5.9) | 30.5 | not run |
| the proposal's five-agent loop, with / without rule memory (§5.9) | 35.7 / 35.9 | not run |
| agents, predict-then-match (§5.9) | 48.4 | 55.7 (tuned marks), 54.3 (untuned marks) |
| **agents, final system** | **65.9** | **63.6** (tuned reference marks) |
| agents, untuned evenly spaced marks | – | 52.9 |
| agents, no drawn marks | – | 46.4 |

| Comparison | fixes / breaks | p |
|---|---|---|
| MaRs-VQA: agents vs direct (benchmark prompt) | 182 / 27 | 2e-29 |
| MaRs-VQA: agents vs direct (team prompt) | 167 / 29 | 9e-25 |
| RAVEN tuned vs direct (benchmark prompt) | 46 / 17 | 0.00034 |
| RAVEN tuned vs direct (team prompt) | 36 / 19 | 0.030 |
| RAVEN tuned vs options-only | 38 / 17 | 0.0065 |
| RAVEN untuned vs direct (benchmark prompt) | 35 / 21 | 0.081 |
| RAVEN untuned vs direct (team prompt) | 29 / 27 | 0.89 |
| RAVEN untuned vs tuned | 7 / 22 | 0.0081 |
| RAVEN no marks vs direct (benchmark prompt) | 30 / 25 | 0.59 |
| RAVEN no marks vs direct (team prompt) | 23 / 30 | 0.41 |
| RAVEN no marks vs tuned | 7 / 31 | 0.00012 |

For context only (all 480 MaRs-VQA and 560 RAVEN items, different protocol, from Table 2 of the benchmark paper, arXiv 2406.10424v2): GPT-4o 33.96, o1 52.29, a Qwen2-VL-7B model fine-tuned on MaRs-VQA training items ("Qwen2-VCog") 72.71 on MaRs-VQA and 31.96 on RAVEN, human 81.00 on MaRs-VQA and 84.41 on RAVEN. The human figures are not new measurements of that paper: 81.00 is the adult group of the original MaRs-IB study, 84.41 comes from the original RAVEN paper (college students). The paper is ambiguous about the 31.96 (a table footnote says "CoT performance without finetuning"; the text describes it as the fine-tuned model's out-of-domain result).

**Direct answering mostly reads the answer set.** Removing the grid raises its score on both benchmarks. On the MaRs-VQA items whose distractors are built to defeat that (`pd`, below), every direct variant is at chance. Over all 480 MaRs-VQA items the benchmark-prompt direct call answers "A" 5 times and "B" 248 times.

## 5.3 MaRs-VQA in detail (384 test items)

| Subset | n | direct | team direct | earlier pipeline | **final** |
|---|---|---|---|---|---|
| all | 384 | 25.5 | 29.9 | 60.4 | **65.9** |
| `pd` distractors (cannot be solved from the options alone) | 192 | 25.0 | 24.5 | 66.7 | **74.0** |
| `md` distractors (differ from the answer in one small detail) | 192 | 26.0 | 35.4 | 54.2 | **57.8** |
| free objects | 111 | 24.3 | 30.6 | 81.1 | **83.8** |
| three sectors (Y dividers) | 158 | 26.6 | 29.1 | 57.0 | **65.8** |
| 3×3 sub-blocks | 115 | 25.2 | 30.4 | 45.2 | **48.7** |
| read place by place (Layout agent said Y) | 134 | 29.1 | 30.6 | 56.7 | **64.9** |
| read panel by panel | 250 | 23.6 | 29.6 | 62.4 | **66.4** |

- Final vs earlier pipeline: 46 fixes / 25 breaks, p = 0.017.
- Exactly one option has the best value in every checked column: 160 puzzles, 151 right (94 %).
- Tied options, decided by the Judge: 53 puzzles, 23 right (43 %). Untied: 230 of 331 right (69 %).
- Layout agent against the benchmark's own layout labels: 129 of 158 Y puzzles read place by place; 5 of 226 other puzzles wrongly so.
- Answer letters are balanced (A 90, B 92, C 99, D 103).

Development items (96; eleven variants were compared here, so these are optimistic):

| Variant | all 96 | Y-panel puzzles (51) |
|---|---|---|
| earlier pipeline | 55.2 | 43.1 |
| + grey dividers dropped from the table | 60.4 | – |
| Y panels: one call with one field per place | 60.4 | 52.9 |
| Y panels: red circle drawn round the place | 65.6 | 62.7 |
| Y panels: one blanked-out view per place | 66.7 | 64.7 |
| + answer by adding up the Verifier's supports (**frozen**) | **72.9** | 74.5 |

## 5.4 RAVEN in detail

RAVEN-140 by layout (chosen from the Describer's output):

| Layout | n | direct | team direct | tuned marks | untuned marks | no marks |
|---|---|---|---|---|---|---|
| one centred shape | 14 | 35.7 | 57.1 | **85.7** | 64.3 | 50.0 |
| top + bottom | 21 | 42.9 | 57.1 | **85.7** | 71.4 | 57.1 |
| left + right | 22 | 45.5 | 45.5 | **86.4** | 59.1 | 54.5 |
| outer + inner | 17 | 35.3 | 47.1 | **70.6** | 52.9 | 35.3 |
| the four covered layouts | 74 | 40.5 | 51.4 | **82.4** | 62.2 | 50.0 |
| grid layouts (answered by the Judge in all variants) | 66 | 45.5 | 51.5 | 42.4 | 42.4 | 42.4 |
| **all** | 140 | 42.9 | 51.4 | **63.6** | **52.9** | **46.4** |

Confirmation set (247 pool items never used for development; team-prompt direct was added on 2026-12-12, one run):

| | n | direct | team direct | tuned | untuned | none |
|---|---|---|---|---|---|---|
| all | 247 | 35.6 | 41.7 | 66.0 | 55.1 | 44.9 |
| the four covered layouts | 131 | 35.1 | 39.7 | 86.3 | 65.6 | 46.6 |
| grid layouts (Judge) | 116 | 36.2 | 44.0 | 43.1 | 43.1 | 43.1 |

Against direct on the confirmation set: tuned 88 / 13 (p = 7.5e-15), untuned 73 / 25 (p = 1.3e-06), none 57 / 34 (p = 0.021). Against team direct: tuned 81 / 21 (p = 1.7e-09), untuned 66 / 33 (p = 0.0012), none 52 / 44 (p = 0.48).

**How much the reference marks contribute.** On the covered layouts the gain over direct is 41.9 points with tuned marks, 21.7 with untuned marks and 9.5 with none.

**The code-mark variant** (code writes "holds / does not hold" after the Calculator; not the reported system): 65.7 on RAVEN-140, 86.5 on the covered layouts.

**Other systems on RAVEN-140:** Judge alone 22.9; the first table pipeline (single-shape puzzles by pairwise comparison, the rest to the Judge) 27.1.

### Why the reduced variants lose (115 covered development puzzles, against offline measurements)

| Two panels of one puzzle put in the right order (smaller / same / larger) | tuned | untuned | none |
|---|---|---|---|
| size, panels of the same level | 98.0 | 84.1 | 50.2 |
| size, one level apart | 98.0 | 98.7 | 82.4 |
| shade, panels of the same level | 100.0 | 97.6 | 99.7 |
| shade, one level apart | 99.6 | 99.6 | 98.9 |
| whole size column right | 152 / 169 | 52 / 169 | 3 / 169 |
| whole shade column right | 150 / 151 | 127 / 151 | 142 / 151 |
| puzzles solved | 85.2 | 68.7 | 38.3 |

Shade needs no reference. Size does: without one, same-size shapes of different types are read as different. An untuned ladder shifted by half a step gives the same development score (68.7), so the loss is not one unlucky placement.

Development variants (115 covered puzzles): untuned ladder 68.7; values renumbered by rank 63.5; general Verifier only 61.7; no marks 38.3 with either Verifier setting; tuned marks 85.2 (88.7 with the code mark; 74.2 with the general Verifier only, on the 66 covered puzzles of `raven_devA`).

## 5.5 Measurements behind the design (development items)

58 single-shape RAVEN-style puzzles with exactly measured attribute values (from the RAVEN part of CogSense-Bench: 6 sizes, 10 greys). The reasoning steps are identical in every row but the first.

| How size and shade are obtained | size right per panel | shade right per panel | puzzles solved |
|---|---|---|---|
| direct, one call | – | – | 27.6 |
| model numbers all 16 panels from one image, its own scale | 20.9 | 13.7 | 19.0 |
| the same, scale told (size 1–6, shade 0–9) | 28.7 | 30.5 | 27.6 |
| panels compared in pairs | 28.3 | 88.0 (rank) | 43.1 |
| compared with drawn marks | 96.0 | 89.2 | 63.8–69.0 (two runs that handled ties differently) |
| true values given | 100 | 100 | 79.3 |

| Other measurements | value |
|---|---|
| true values as text, whole puzzle in one call | 27.6 |
| plain Verifier on true tables: sum columns / difference columns right | 48 / 21 |
| model names a panel's size / shade level directly | 14–33 / 17–38 |
| shade, two patches edge to edge, one level apart | 93 |
| size, forced choice, same shape type, one level apart | 77 |
| size, forced choice, different shape types: equal sizes called equal | 20 |

## 5.6 Earlier designs

| Design | Benchmark | direct | agents |
|---|---|---|---|
| proposal's loop, with rule memory | 276 matrix items of CogSense-Bench | 30.4 (team prompt) | 19.6 (p = 0.001) |
| proposal's loop, no rule memory | same | 30.4 | 22.1 (p = 0.015) |
| proposal's loop, with rule memory | MaRs-VQA, 384 test items (§5.9) | 29.9 (team prompt) | 35.7 (73 / 51, p = 0.059) |
| proposal's loop, no rule memory | same | 29.9 | 35.9 (86 / 63, p = 0.071) |
| same steps in one conversation | same | 30.4 | 24.6 |
| free-form chain of thought | same | 30.4 | 6–7 |
| v1 theory loop, agents alone | CogSense-Bench, all 1000 | 35.3 | 32.4 |
| v3 eliminate + duels | CogSense-Bench, 900 held-out | 35.0 | 39.0 (139 / 103, p = 0.024) |
| v3 | MaRs-VQA, 480 | 25.2 | 27.9 |
| v3 | RAVEN-140 | 42.9 | 22.9 |

v3 on CogSense-Bench by family (direct → v3, held-out): Bongard-type 35.1 → 42.7, matrices 24.9 → 26.1, ARC 53.0 → 55.0, CVR 36.9 → 29.8, STARE 47.8 → 60.9, KiVA 54.5 → 63.6.

## 5.7 One generic system for both benchmarks

One script and one set of prompts; no marks, routes, crops, places, vocabularies, rule lists or Calculator.

| Set | n | direct | team direct | Judge alone | tuned system | **generic** | generic vs direct (fixes / breaks) | generic vs tuned |
|---|---|---|---|---|---|---|---|---|
| MaRs-VQA test | 384 | 25.5 | 29.9 | 27.6 | 65.9 | **56.0** | 155 / 38, p = 5.7e-18 | 35 / 73, p = 0.00033 |
| MaRs-VQA, `pd` / `md` | 192 / 192 | 25.0 / 26.0 | 24.5 / 35.4 | – | 74.0 / 57.8 | 65.1 / 46.9 | | |
| RAVEN-140 | 140 | 42.9 | 51.4 | 22.9 | 63.6 | **24.3** | 18 / 44, p = 0.0013 | 6 / 61, p = 1.5e-12 |
| RAVEN-140, covered layouts | 74 | 40.5 | 51.4 | 5.4 | 82.4 | 23.0 | 10 / 23, p = 0.035 | 1 / 45 |
| RAVEN-140, grid layouts | 66 | 45.5 | 51.5 | 42.4 | 42.4 | 25.8 | 8 / 21, p = 0.024 | 5 / 16 |
| RAVEN confirmation set | 247 | 35.6 | – | 25.1 | 66.0 | 26.3 | 38 / 61, p = 0.027 | 14 / 112 |

MaRs-VQA generic vs team direct: 144 / 44, p = 1.3e-13; vs the earlier per-benchmark pipeline (60.4): 44 / 61, p = 0.12. RAVEN-140 generic vs team direct: 12 / 50; vs Judge alone: 20 / 18, p = 0.87. On RAVEN-140 the correct option's table row is identical to another option's in 69 of 140 puzzles.

Development (MaRs dev 96 + `raven_devA` 120 + `raven_devS` 53, pooled 269): size and shade as words, basic rule sentence 39.4 (frozen); plus a sum/difference sentence 37.2; numbers instead of words 32.0; numbers plus Calculator 32.0.

## 5.8 Reasoning on true attribute tables (text only)

1,050 RAVEN puzzles (150 per layout, puzzles 20–169 of each layout's test file; puzzles 0–19 were used for development), written out from the generator's attribute values. Chance 12.5.

Conditions: **A0** options only; **A** one call; **Acot** one call with free step-by-step reasoning (2,500 tokens); **D** the model writes the rules, a second call applies them; **C** columns given, rule written by the model, candidates checked against that sentence; **C0** columns given, no rule named, one candidate per call; **E** the model names the attributes and builds its own table, then C0's checks plus the Calculator on numeric columns; **B** columns, rule families listed, Calculator.

**Balanced answer sets** (rebuilt so every value occurs in half of the options; 44 puzzles skipped; only type, size and shade vary):

| Layout | n | A0 | A | Acot | D | C | C0 | E | B without Calculator | B |
|---|---|---|---|---|---|---|---|---|---|---|
| one centred shape | 150 | 13.3 | 24.0 | 80.0 | 52.7 | 59.3 | 78.7 | 88.0 | 77.3 | 94.7 |
| 2×2 grid | 131 | 7.6 | 21.4 | 35.9 | 34.4 | 53.4 | 77.9 | 91.6 | 77.9 | 96.9 |
| 3×3 grid | 125 | 12.0 | 19.2 | 23.2 | 30.4 | 60.8 | 79.2 | 84.8 | 80.0 | 96.0 |
| left + right | 150 | 15.3 | 22.0 | 11.3 | 20.7 | 66.0 | 82.0 | 94.7 | 85.3 | 97.3 |
| top + bottom | 150 | 11.3 | 26.7 | 10.7 | 25.3 | 60.7 | 86.0 | 73.3 | 84.0 | 96.7 |
| outer + inner | 150 | 10.0 | 30.0 | 40.7 | 45.3 | 71.3 | 92.7 | 93.3 | 94.0 | 100.0 |
| outer + inner 2×2 grid | 150 | 12.7 | 33.3 | 20.0 | 32.7 | 74.0 | 88.0 | 90.7 | 95.3 | 98.7 |
| **all** | 1006 | **11.8** | **25.4** | **31.8** | **34.6** | **63.9** | **83.7** | **88.1** | **85.1** | **97.2** |

Fixes / breaks: B vs A 724 / 2; C0 vs A 604 / 18; E vs A 646 / 16; E vs D 570 / 32; C0 vs C 240 / 41; B vs C0 148 / 12; B with vs without Calculator 132 / 10 (all p < 1e-20). D vs A 200 / 108 (p = 2e-07); Acot vs A 222 / 158 (p = 0.001); **rule families listed vs not listed 69 / 55 (p = 0.24)**. E without the Calculator: 78.3.

**Original RAVEN answer sets** (1,050 puzzles; each distractor changes one attribute of the answer):

| | A0 | A | Acot | D | C | C0 | E | B without Calculator | B |
|---|---|---|---|---|---|---|---|---|---|
| all | 69.1 | 73.4 | 28.1 | 67.9 | 49.1 | 77.8 | 81.6 | 78.0 | 90.8 |

A vs A0 155 / 110 (p = 0.007); B vs A 237 / 55 (p = 4e-28).

Best-supported value is the correct one, by the generator's rule for the column (balanced sets):

| | constant (813) | progression (816) | distribute three (842) | arithmetic (457) |
|---|---|---|---|---|
| C | 92.9 | 89.1 | 88.7 | 68.1 |
| C0 | 100.0 | 94.6 | 99.9 | 73.3 |
| B without Calculator | 100.0 | 98.4 | 99.5 | 71.1 |
| B | 100.0 | 98.0 | 99.2 | 97.6 |

- **Acot** gives no final answer within 2,500 tokens in 662 of 1,006 puzzles (balanced) and 739 of 1,050 (original); among those that finish it is right 93.0 % and 94.9 % of the time. With 8,000 tokens on the 126 development puzzles: 60 finish (93.3 % right), 44.4 % overall.
- **E**: 6.1 attributes named per puzzle (5.6 true columns); 87.1 % of true columns reproduced exactly; every true column in 78.7 % of puzzles.
- Caveats: the balanced answer sets are this project's re-implementation in the style of I-RAVEN, not the official files; candidates come from the options (two per column in most puzzles); number and position rules are tested only by the original sets; RAVEN only; text only.

## 5.9 Predict-then-match, a same-budget vote, and the proposal's loop on MaRs-VQA (added 2026-12-12, afternoon)

Each system below was frozen before its single run on test items. They were added after the results of §5.2–5.8 were known; none of them was tuned on test items.

### Predict-then-match

Same perception and the same attribute tables as the final systems. Only the reasoning step differs: for every column in which the options differ, a **Predictor** is shown the eight known values with "?" in the empty cell and writes the missing value itself (no candidate values are shown, no probabilities are read, no Calculator). A **Selector** call then picks the option that matches the predicted values; options with the same table row as the pick go to the Judge. "Verifier" below is the final system of §5.2.

| Set | n | direct | team direct | **predict-then-match** | Verifier | predict vs direct | predict vs team direct | Verifier vs predict |
|---|---|---|---|---|---|---|---|---|
| MaRs-VQA test | 384 | 25.5 | 29.9 | **48.4** | 65.9 | 136 / 48, p = 6e-11 | 118 / 47, p = 3e-08 | 83 / 16, p = 4e-12 |
| RAVEN-140, tuned marks | 140 | 42.9 | 51.4 | **55.7** | 63.6 | 41 / 23, p = 0.033 | 31 / 25, p = 0.50 | 18 / 7, p = 0.043 |
| RAVEN-140, untuned marks | 140 | 42.9 | 51.4 | **54.3** | 52.9 | 40 / 24, p = 0.060 | 31 / 27, p = 0.69 | 12 / 14, p = 0.85 |
| RAVEN confirmation set, tuned marks | 247 | 35.6 | 41.7 | **57.1** | 66.0 | 74 / 21, p = 4e-08 | 67 / 29, p = 1e-04 | 26 / 4, p = 6e-05 |
| RAVEN confirmation set, untuned marks | 247 | 35.6 | 41.7 | **55.1** | 55.1 | 71 / 23, p = 7e-07 | 64 / 31, p = 9e-04 | 20 / 20, p = 1.0 |

| Subset | n | predict-then-match | Verifier |
|---|---|---|---|
| MaRs-VQA `pd` / `md` | 192 / 192 | 50.0 / 46.9 | 74.0 / 57.8 |
| MaRs-VQA free objects / three sectors / 3×3 sub-blocks | 111 / 158 / 115 | 73.0 / 43.0 / 32.2 | 83.8 / 65.8 / 48.7 |
| RAVEN-140 tuned: one shape / top + bottom / left + right / outer + inner | 14 / 21 / 22 / 17 | 57.1 / 76.2 / 81.8 / 47.1 | 85.7 / 85.7 / 86.4 / 70.6 |
| RAVEN-140 tuned: covered layouts / grid layouts | 74 / 66 | 67.6 / 42.4 | 82.4 / 42.4 |
| RAVEN-140 untuned: covered layouts | 74 | 64.9 | 62.2 |
| RAVEN confirmation set: covered layouts, tuned / untuned | 131 | 69.5 / 65.6 | 86.3 / 65.6 |

- Covered layouts of RAVEN-140, tuned marks, predict-then-match vs direct: 30 / 10, p = 0.002; vs team direct: 25 / 13, p = 0.073.
- **The Predictor often writes a value that no option has:** 18 % of 2,317 columns on MaRs-VQA test, 15 % of 291 columns on RAVEN-140 with tuned marks, 27 % of 302 with untuned marks. The Selector then has to guess.
- Predicted value equals the correct option's table value, RAVEN-140 tuned marks: type 70 %, size 78 %, shade 81 % of the columns (untuned: 70 / 48 / 69).
- MaRs-VQA test: exactly one option matches every predicted value in 99 puzzles (82 right); 45 puzzles go to the Judge.
- On true tables the two reasoning steps are close: 75.9 % (model writes the missing value) against 81.0 % (candidate scoring) on the 58 single-shape puzzles of §5.5 (designs R2 and R5 in the working notes). The gap on images (17.5 points on MaRs-VQA) is therefore mostly tolerance to errors in the table.
- Sanity runs on development items, no tuning: MaRs-VQA development 47.9 (96 items); the first 20 items of `raven_devS` 70.0.

### Same-budget vote (MaRs-VQA test, 384 items)

The team-prompt direct call sampled 42 times per puzzle (one request with `n = 42`, max 16 tokens), majority vote; 42 is about the number of calls the final MaRs-VQA system makes per puzzle.

| | accuracy | vs direct | vs team direct (one greedy call, 29.9) | final system vs vote |
|---|---|---|---|---|
| temperature 0.7 | 30.5 | 45 / 26, p = 0.032 | 2 / 0, p = 0.50 | 165 / 29, p = 3e-24 |
| temperature 1.0 | 30.2 | 45 / 27, p = 0.044 | 2 / 1, p = 1.0 | 166 / 29, p = 2e-24 |

The vote gives the same answer as the greedy call on 378 of 384 puzzles (375 at temperature 1.0). `pd` 24.5, `md` 36.5. It is a weak control: a letter-only answer barely varies under sampling. Not run on RAVEN; no chain-of-thought vote.

### The proposal's five-agent loop on MaRs-VQA test (384 items)

The team code's `full` and `full_no_history` methods (Proposer, Verifier, Predictor, Matcher, Final check; up to three rounds; 1,536 output tokens), the same settings as the CogSense-Bench run of §5.6.

| | accuracy | vs direct (25.5) | vs team direct (29.9) | predict-then-match vs loop | final system vs loop |
|---|---|---|---|---|---|
| with rule memory | 35.7 | 98 / 59, p = 0.002 | 73 / 51, p = 0.059 | 107 / 58, p = 2e-04 | 161 / 45, p = 2e-16 |
| without rule memory | 35.9 | 104 / 64, p = 0.003 | 86 / 63, p = 0.071 | 108 / 60, p = 3e-04 | 160 / 45, p = 3e-16 |

- About 11 calls per puzzle with memory, 13 without. `pd` 34.9 / 35.9, `md` 36.5 / 35.9.
- How puzzles ended (with / without memory): a tie that a direct-style call broke 52 % / 84 %; no rule survived 22 % / 4 %. The Proposer's output was cut off at the token limit in 22 % / 9 % of its calls.
- So on MaRs-VQA the loop is modestly **above** direct answering, unlike on the CogSense-Bench matrix items (§5.6), and far below both table pipelines.

### Direct, team prompt, paired against the benchmark prompt

MaRs-VQA test 44 / 27 (p = 0.057); RAVEN-140 19 / 7 (p = 0.029). By MaRs-VQA layout the team prompt scores 30.6 / 29.1 / 30.4 (free objects / three sectors / sub-blocks; the values are also in the table of §5.3).

## 5.10 Where each number is stored

| Numbers | Files (under `version2/`) |
|---|---|
| MaRs-VQA final / earlier | `probes/improve_2026-12-11/out/mars_v5m_test.jsonl`, `probes/matrix_2026-12-11/out/mars_v4m_test_order_0.jsonl` |
| RAVEN tuned / code mark | `probes/improve_2026-12-11/out/raven_v5b_test140.jsonl`, `raven_v5b_devC.jsonl`, `raven_v5mark_test140.jsonl` |
| RAVEN untuned / none | `probes/improve_2026-12-12/out/uniform_test140.jsonl`, `pairs_test140.jsonl`, `uniform_devC.jsonl`, `pairs_devC.jsonl` |
| direct (benchmark prompt), Judge | `runs/vcog_*_v3/records.jsonl` |
| direct (team prompt) | `../cs598_cvh/runs/vcog_*_direct/preds_direct.jsonl` |
| options-only | `probes/matrix_2026-12-11/out/blind_raven140.json`, `blind_mars480.json` |
| development runs | `probes/improve_2026-12-11/out/mars_v5_dev_*.jsonl`, `raven_v5_dev*`, `probes/improve_2026-12-12/out/*_dev[AS].jsonl` |
| measured values | `probes/improve_2026-12-11/out/truth_cogsense_single.json`, `raven_v5_truth_dev.json` |
| generic system | `probes/generic_2026-12-12/out/generic_mars_test.jsonl`, `generic_test140.jsonl`, `generic_devC.jsonl`, development `{A,B,C,D}_*.jsonl` |
| text-only reasoning study | `probes/reasoning_2026-12-12/out/test_balanced.jsonl`, `test_original.jsonl`, `testE_*.jsonl`, development `dev*.jsonl` |
| CogSense-Bench runs | `runs/full_v1`, `runs/full_v3`, `../cs598_cvh/runs/cogsense_fluid_t1536/scores.json` |
| predict-then-match | `probes/improve_2026-12-12/out/mars_v7_predict_test.jsonl`, `mars_v7_predict_dev.jsonl`, `raven_v7_predict_{calibrated,uniform}_{test140,devC}.jsonl` |
| same-budget vote | `probes/improve_2026-12-12/out/mars_vote_test_n42_t07.jsonl`, `mars_vote_test_n42_t10.jsonl` |
| proposal's loop on MaRs-VQA test | `../cs598_cvh/runs/vcog_mars384_loop_t1536/preds_full.jsonl`, `preds_full_no_history.jsonl`; item list `../cs598_cvh/data/processed/mars_test384_ids.json` |
| direct (team prompt) on the confirmation set | `../cs598_cvh/runs/vcog_ravendevC_direct/preds_direct.jsonl`; item list `probes/improve_2026-12-12/out/raven_devC_ids.json` |
