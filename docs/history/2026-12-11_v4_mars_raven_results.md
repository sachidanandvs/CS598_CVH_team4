# Plan v4 on MaRs-VQA and RAVEN-140: whole-benchmark results (2026-12-11)

Status: **both whole-benchmark runs done. MaRs-VQA: a large win over direct. RAVEN-140: better than v3, still well below direct. Issues and next steps in §5–§6, awaiting the user.**

How we got here: [2026-12-11_matrix_probes_and_plan_v4.md](2026-12-11_matrix_probes_and_plan_v4.md) (probes, plan v4/v4b, steps 1–2, perception fixes). The user approved fixes A and B on 2026-12-11 and asked for one whole-benchmark evaluation on MaRs-VQA and RAVEN against direct.

Standing rules respected: every conclusion comes from an agent; no direct fallback; no answer-set ("option analyst") agent; code only prepares images and does bookkeeping (parsing descriptions into a table; tallying pairwise answers into levels, approved by the user).

## 1. Headline

| Benchmark | n | direct (CogSense prompt) | direct (team prompt) | options-only direct | frozen v3 | **v4** | v4 vs direct (fixes / breaks, exact McNemar) |
|---|---|---|---|---|---|---|---|
| **MaRs-VQA, untouched test items** | 384 | 25.5 | 29.9 | 36.2 | 27.6 | **60.4** | 172 / 38, p = 1.5e-21 |
| MaRs-VQA, all | 480 | 25.2 | 30.2 | 36.5 | 27.9 | **59.4** | 208 / 44, p = 1.1e-26 |
| **RAVEN-140** | 140 | 42.9 | 51.4 | 48.6 | 22.9 | **27.1** | 16 / 38, p = 0.004 (v4 lower) |

Chance: 25% on MaRs-VQA, 12.5% on RAVEN.

## 2. MaRs-VQA ("v4m": describe → table → check candidates → select)

Code: `version2/probes/matrix_2026-12-11/mars_v4m_frozen_2026-12-11.py`, run with `SLOTS=order USE_SIZE=0`. Outputs: `out/mars_v4m_test_order_0.jsonl`, `out/mars_v4m_dev_order_0.jsonl`. About 22 calls per puzzle (12 with an image); the 384-item run took 4 minutes.

| Agent | Job |
|---|---|
| Describer | One call per panel (8 cells, 4 options) at 3×: every object as "position: colour size shape", with fixed word lists for position, colour and size and a suggested list of shape names. |
| bookkeeping (code) | Parses the lines into a table. Objects are numbered in reading order (top first, then left to right), one column per object and attribute (colour, shape). |
| Verifier | For every column in which the options differ: each option value is put into row 3 and an independent call says whether all three rows follow one rule (P(yes)). The best-supported value is the prediction. It sees one value at a time, never how often a value occurs among the options. |
| Selector | Picks the option that matches the predicted values. |
| Judge (frozen v3) | Only separates options whose described values are identical (60 of 384 test puzzles). |

**Development and test split.** By source puzzle: 16 of the 80 source puzzles (96 items, seed 0) were development; the other 64 (384 items) were not touched before the frozen run. Three variants were compared on the development items and one was frozen:

| Variant (development, n = 96) | v4m | frozen v3 | direct |
|---|---|---|---|
| slots named by the reported position word, sizes used | 49.0 | 29.2 | 24.0 |
| slots numbered in reading order, sizes used | 52.1 | | |
| **slots numbered in reading order, sizes left out (frozen)** | **55.2** | | |

An earlier Describer that saw a strip of three or four panels per call copied its earlier lines instead of looking; one panel per call fixed that.

**Results by split and distractor type**

| | n | direct | team direct | options-only | v3 | **v4m** | vs direct | vs team direct |
|---|---|---|---|---|---|---|---|---|
| test, all | 384 | 25.5 | 29.9 | 36.2 | 27.6 | **60.4** | 172 / 38 | 154 / 37, p = 3.6e-18 |
| test, `pd` (built to defeat answer-set shortcuts) | 192 | 25.0 | 24.5 | 26.6 | 28.1 | **66.7** | 94 / 14 | 92 / 11 |
| test, `md` | 192 | 26.0 | 35.4 | 45.8 | 27.1 | **54.2** | 78 / 24 | 62 / 26, p = 1.6e-4 |
| development | 96 | 24.0 | 31.2 | 37.5 | 29.2 | 55.2 | 36 / 6 | 36 / 13 |
| all | 480 | 25.2 | 30.2 | 36.5 | 27.9 | **59.4** | 208 / 44 | 190 / 50, p = 2.1e-20 |

Checks on the test run:
- When exactly one option matches every predicted value (168 puzzles), it is the correct one 88% of the time (148).
- Untied puzzles: 204 of 324 right (63%). Tied puzzles sent to the Judge: 28 of 60 right (47%).
- Answer letters are balanced (A 102, B 93, C 92, D 97; gold A 101, B 97, C 92, D 94).
- 5.7 attributes checked per puzzle on average.

For reference, the proposal cites GPT-4o at 33.96% and o1 at 52.29% on MaRs-VQA; their protocol differs from ours.

## 3. RAVEN-140 ("v4r": single-shape route + Judge)

Code: `version2/probes/matrix_2026-12-11/raven_v4_frozen_2026-12-11.py`, run with `MULTI=judge`. Output: `out/raven_v4_test140.jsonl`.

- A Describer lists the shapes in each panel. If every panel has exactly one shape, the puzzle takes the **single-shape route** (plan v4b): Comparer v2 on all pairs of the 16 panels (size by forced choice on side-by-side panels; shade by forced choice on the two centre patches placed edge to edge; both display orders), code tally into levels, per-attribute Verifier on type / size / shade, Selector, Judge for ties.
- Otherwise every option goes to the frozen v3 Judge. A describer-based table for multi-shape puzzles (number, positions, types) was tried on development items and was no better than the Judge (28.7 vs 29.7), so it is not used.

| RAVEN-140 | n | direct | team direct | options-only | v3 | **v4r** | v4r vs v3 | v4r vs direct |
|---|---|---|---|---|---|---|---|---|
| all | 140 | 42.9 | 51.4 | 48.6 | 22.9 | **27.1** | 6 / 0, p = 0.031 | 16 / 38, p = 0.004 |
| single-shape route | 14 | 35.7 | 57.1 | 64.3 | 0.0 | **42.9** | 6 / 0 | 4 / 3 |
| multi-shape (Judge) | 126 | 43.7 | 50.8 | 46.8 | 25.4 | 25.4 | – | 12 / 35 |

Development results for the single-shape route (after fixes A and B):

| Single-shape puzzles | n | direct | v3 | v4b before the fixes | **v4b with Comparer v2** | vs direct |
|---|---|---|---|---|---|---|
| VCog RAVEN development items | 75 | 17.3 | 18.7 | 28.0 | **30.7** | 14 / 4, p = 0.031 |
| CogSense RAVEN center_single | 58 | 27.6 | 29.3 | 24.1 | **43.1** | 18 / 9, p = 0.12 |

Perception after the fixes (58 CogSense puzzles, measured truth): shade answers right 98.1% (one level apart 94.6%), whole shade table right 74.1% (was 12.1%); size answers right 72.2%, whole size table right 0%. Fix B: two more wordings for size across different shape types ("smallest circle around the shape", "reaches further edge to edge") did not help; equal-size shapes of different types are still called different about half the time or more. Leaving size out when shape types differ was worse than using the noisy size levels (31.0 vs 43.1 on CogSense), so the frozen run uses all pairs.

## 4. What the three benchmarks now look like

| Benchmark | best agents-only method | agents | direct | difference |
|---|---|---|---|---|
| CogSense-Bench, held-out 900 | v3 | 39.0 | 35.0 | +4.0 (p = 0.024) |
| MaRs-VQA, test 384 | v4m | 60.4 | 25.5 (team prompt 29.9) | +34.9 (p ≈ 1e-21) |
| RAVEN-140 | v4r | 27.1 | 42.9 (team prompt 51.4) | −15.8 |

These are three different pipelines (v3, v4m, v4r). They are reported per benchmark; a single system that routes between them has not been frozen or run.

## 5. Issues

1. **RAVEN multi-shape layouts** (126 of 140 puzzles) still go to the v3 Judge, which scores 25.4% against 43.7% for direct. Direct's score there comes mostly from the answer set (options-only 46.8%), which the method is not allowed to use.
2. **Size across different shape types** is not perceived reliably, so size tables are wrong and the single-shape route tops out around 30–43%.
3. **Sum and difference rules** cannot be read from rank levels (about a third of shade rules and a fifth of size rules in single-shape puzzles).
4. **MaRs `md` items** (54.2%) are weaker than `pd` (66.7%): their distractors differ in fine detail that the Describer's words do not capture, so more options tie and go to the Judge (38 of 192, against 22).
5. **MaRs sizes are ignored** (the Describer's size words were inconsistent). Puzzles whose rule is about size are left to the Judge.
6. **Three variants were chosen on 96 MaRs development items.** The 384-item test number is clean; the all-480 number includes those 96.
7. **The MaRs pipeline has not been run on CogSense's 13 MaRs items or its other families**, and v4r not on CogSense RAVEN as a whole (only the 58 single-shape puzzles, as development).
8. **Controls from the proposal are still missing**: the one-conversation control with the same steps, the structured chain-of-thought prompt, and a compute-matched vote.
9. **Probe-style code.** v4m and v4r live in `probes/matrix_2026-12-11/` and read the Judge's answers from earlier v3 runs; they are not yet part of `run.py`.

## 6. Proposed next steps (not started)

| # | Step | Why |
|---|---|---|
| A | Move v4m and v4r into the harness (`run.py --method v4`), with the Judge called directly, and rerun both benchmarks to confirm the same numbers. | Makes the results reproducible from one command and removes the dependence on earlier runs. |
| B | Run the proposal's comparisons on MaRs-VQA: one-conversation control with the same steps, structured chain-of-thought, vote with the same number of calls. | The proposal's question is whether independent agents beat one model doing the same steps; the 60.4 needs those controls beside it. |
| C | MaRs `md` items: let the Comparer look at tied options side by side and state the difference, then verify that attribute. | 60 tied test puzzles are only 47% right. |
| D | RAVEN multi-shape: crop each component (left / right, top / bottom, inner / outer, grid slots) and apply the single-shape route per component. | 126 of 140 puzzles; this decides RAVEN. Larger piece of work with uncertain payoff. |
| E | Apply the describe → table → Verifier idea to the CogSense families where it fits (MaRs, PGM, possibly KiVA). | Could raise the CogSense number beyond v3's 39.0. |

## 7. How to reproduce

```
cd CS598_cvh/version2/probes/matrix_2026-12-11
# MaRs-VQA (dev = 96 items, test = 384)
SLOTS=order USE_SIZE=0 python mars_v4m_frozen_2026-12-11.py dev  out/mars_v4m_dev_order_0.jsonl  h100a
SLOTS=order USE_SIZE=0 python mars_v4m_frozen_2026-12-11.py test out/mars_v4m_test_order_0.jsonl h100a
# RAVEN-140 (needs the v3 run for the Judge's answers)
MULTI=judge python raven_v4_frozen_2026-12-11.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 out/raven_v4_test140.jsonl h100a
# single-shape development checks
python step3_perception_v2.py cogsense out/step3_cogsense.jsonl h100a && python step3_end2end.py cogsense all
python step3_perception_v2.py vcog     out/step3_vcog.jsonl     v2h100 && python step3_end2end.py vcog all
```

Long runs go through `probe.sbatch` (`CMD="<script and arguments>" sbatch --export=ALL probe.sbatch`). All calls are cached in `version2/cache/`.
