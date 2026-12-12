# Predict-then-match, a same-budget vote, the proposal's loop on MaRs-VQA, and the remaining direct cells (2026-12-12, 13:30–17:15)

Written the same afternoon, while the course report was being revised. All numbers are in `../05_results.md` §5.9; this note records what was run, in what order, and what is wrong or open.

## 1. What was run

| # | Run | Frozen before the test run? | Model calls |
|---|---|---|---|
| 1 | Team-prompt direct on the 247-item RAVEN confirmation set (`cs598_cvh/runs/vcog_ravendevC_direct`) | existing method, no change | 247 |
| 2 | Same-budget vote on the 384 MaRs-VQA test items: 42 sampled team-prompt direct answers, majority; temperature 0.7 and 1.0 (`vote_control_2026-12-12.py`) | yes; smoke test on development items with n = 4 | 2 × 384 requests with n = 42 |
| 3 | The proposal's loop on the 384 MaRs-VQA test items, with and without rule memory (`cs598_cvh/src/run.py --method full|full_no_history`, 1,536 tokens, 16 workers, two Slurm jobs) | existing method and settings, no change | about 4,150 and 5,000 |
| 4 | Predict-then-match on MaRs-VQA test (`mars_v7_predict_2026-12-12.py`) | yes; one sanity run on the 96 development items (47.9), no tuning | Predictor and Selector calls only; perception from the cache |
| 5 | Predict-then-match on RAVEN-140 and the confirmation set, tuned and untuned marks (`raven_v7_predict_2026-12-12.py`) | yes; sanity run on the first 20 items of `raven_devS` (70.0) | same |

Scored with `score_controls_2026-12-12.py` (1–2) and `score_predict_2026-12-12.py` (4–5); run 3 was scored inline against the stored predictions (the numbers are in §5.9).

## 2. Results in one table

| | MaRs-VQA test (384) | RAVEN-140 | RAVEN confirmation set (247) |
|---|---|---|---|
| direct, benchmark prompt / team prompt | 25.5 / 29.9 | 42.9 / 51.4 | 35.6 / 41.7 (new) |
| vote over 42 direct answers | 30.5 (T = 0.7), 30.2 (T = 1.0) | not run | not run |
| proposal's loop, with / without memory | 35.7 / 35.9 | not run | not run |
| predict-then-match, tuned / untuned marks | 48.4 (no marks on MaRs-VQA) | 55.7 / 54.3 | 57.1 / 55.1 |
| Verifier system, tuned / untuned marks | 65.9 | 63.6 / 52.9 | 66.0 / 55.1 |

## 3. Issues

1. **Predict-then-match was designed after the Verifier systems' test results were known.** Its prompt is the R2 design of the development study on true tables (`step2a_reasoning.py`), with the attribute description and rule list of the Verifier prompt, and it was frozen before its own test runs, but the decision to run it was made with the test numbers of everything else in view.
2. **RAVEN-140 has now been run with nine frozen systems, the confirmation set with six.** Each further run weakens them as test sets.
3. **The vote is a weak control.** Letter-only answers barely vary under sampling (378 of 384 puzzles keep the greedy answer). It does not test a chain-of-thought vote or a single-conversation version of the table pipeline.
4. **The earlier statement "the proposal's loop is worse than one call" was wrong for MaRs-VQA.** It holds on the 276 CogSense-Bench matrix items only. On MaRs-VQA the loop is 6 to 10 points above the direct prompts.
5. **The proposal's loop was not run on RAVEN.**
6. **Predict-then-match on RAVEN-140 is not distinguishable from team-prompt direct** (31 / 25 with tuned marks, 31 / 27 with untuned); it is on the confirmation set (67 / 29 and 64 / 31). The grid layouts (66 of 140) are answered by the Judge in every variant and hide the gain on the covered layouts (67.6 against 40.5 / 51.4).
7. **With untuned marks the Verifier brings nothing over the Predictor on RAVEN** (52.9 against 54.3 on RAVEN-140; 55.1 against 55.1 on the confirmation set). The Calculator-based arithmetic check seems to need clean level values; this was not analysed further.
8. **The Predictor is weakest on type columns on RAVEN** (70 % of predicted values equal the correct option's value, against 78 % for size and 81 % for shade with tuned marks). Not analysed; type progressions that wrap round are a known Verifier problem too.
9. **Label clash:** the predict-then-match files carry "v7" like the generic system and are unrelated to it.
10. **The stored temperature-1.0 vote file was written by two processes** that overlapped for a few seconds; duplicate rows were removed when it was copied here (first row per puzzle kept). The numbers are unaffected.

## 4. Not done

- Predict-then-match with no marks (`PERC=pairs`), and on the generic system.
- A paired analysis of which columns the Predictor gets wrong and the Verifier right.
- The remaining proposal controls (see `../06_open_problems_and_next_steps.md` §6.4, item 11).
- The text-only reasoning study (`2026-12-12_reasoning_on_true_tables.md`) has a "model writes the rules, a second call applies them" condition (D) but no condition in which the model writes the missing value of one given column; that would be the true-table counterpart of predict-then-match across all seven layouts.
