# Results: Qwen3-VL-8B-Instruct on CogSense-Bench

Date: 2026-12-10 · Plan: [2026-12-10_cogsense_qwen3vl8b_eval_plan.md](2026-12-10_cogsense_qwen3vl8b_eval_plan.md)

## Summary

The baseline reproduces the paper. Overall accuracy is **36.6** with greedy decoding (Run B), against **35.5** reported. Every dimension is within ±4 points.

> **Correction (later the same day):** the paper's appendix table *Sample Strategies* labels the 35.5 baseline as **Greedy Decoding**. So **Run B is the protocol that matches the paper**, and Run A uses the upstream script's default temperature 0.1. The two differ by only 0.3 points. The ARC "missing test input" is also part of the paper's protocol: training prompts are built with the same code. Do not change it for the benchmark. Full explanation: [2026-12-10_cogsense_eval_explained.md](2026-12-10_cogsense_eval_explained.md).

## What was run

| Job | Run | Settings | Output dir (`cogsense/Code/outputs/eval/`) | Wall time |
|---|---|---|---|---|
| 13139878 | Smoke | 5 items | `qwen3-vl-8b_smoke` | 5:51 |
| 13139881 | **A, paper protocol** | default res (min 65536 / max 16777216 px), temp 0.1 sampling, rule-based extraction, seed 42 | `qwen3-vl-8b_A_paper` | 9:19 |
| 13139882 | **B, greedy** | same as A, `TEMPERATURE=0` | `qwen3-vl-8b_B_greedy` | 9:19 |

All runs used 1×H200 (ccc0481), `envs/cogsense`, sdpa attention, and the uncommitted local `eval_lvip.py` / `run_eval_lvip.sh`. The pixel limits were passed as environment variables; no code was edited. Job 13121411, which was held, was cancelled. The eval loop takes about 8:46 for 1000 items (≈0.5 s per item), plus about 30 s to load the model.

Reproduce:
```bash
cd CS598_cvh/Cognition-MLLM/cogsense/Code
MIN_PIXELS=65536 MAX_PIXELS=16777216 OUTPUT_DIR=../outputs/eval/qwen3-vl-8b_A_paper \
  sbatch --export=ALL scripts_slurm/eval_cogbench.sbatch                       # Run A
TEMPERATURE=0 MIN_PIXELS=65536 MAX_PIXELS=16777216 OUTPUT_DIR=../outputs/eval/qwen3-vl-8b_B_greedy \
  sbatch --export=ALL scripts_slurm/eval_cogbench.sbatch                       # Run B
python3 -I ../../../session_logs/analyze_cogsense.py data/CogSense-Bench/CogSense-Bench.jsonl \
  outputs/eval/qwen3-vl-8b_A_paper/result_lvip_*.json                          # tables below
```

## Accuracy by dimension (%)

| Dimension | N | Run A | Run B (greedy) | Paper (base) | Chance |
|---|---|---|---|---|---|
| Fluid Intelligence | 276 | 30.1 | 29.7 | 31.2 | 13.1 |
| Crystallized Intelligence | 368 | 38.0 | 38.3 | 34.8 | 12.5 |
| Visuospatial Cognition | 113 | 31.9 | 30.1 | 31.0 | 12.5 |
| Mental Simulation | 150 | 49.3 | 48.7 | 45.3 | 26.2 |
| Visual Routines | 93 | 38.7 | 38.7 | 40.9 | 25.0 |
| **Overall** | **1000** | **36.9** | **36.6** | **35.5** | 15.9 |

## Accuracy by source (Run A; Run B differs by at most 2.5 points per row)

| Source | Dimension | N | Acc | Chance |
|---|---|---|---|---|
| MaRs-VQA | Fluid | 13 | **0.0** | 25.0 |
| PGM | Fluid | 94 | **13.8** | 12.5 |
| RAVEN center_single | Fluid | 58 | 27.6 | 12.5 |
| RAVEN distribute_four | Fluid | 60 | 45.0 | 12.5 |
| RAVEN distribute_nine | Fluid | 51 | 52.9 | 12.5 |
| Bongard-HOI | Crystallized | 216 | 44.0 | 12.5 |
| Bongard-RWR+ | Crystallized | 152 | 29.6 | 12.5 |
| Bongard-LOGO | Visuospatial | 113 | 31.9 | 12.5 |
| ARC-AGI | Mental Sim. | 31 | 45.2 | 25.0 |
| ARC-AGI-2 | Mental Sim. | 80 | 50.0 | 25.0 |
| KiVA | Mental Sim. | 13 | 61.5 | 33.3 |
| STARE | Mental Sim. | 26 | 46.2 | 27.6 |
| CVR | Visual Routines | 93 | 38.7 | 25.0 |

## Sanity checks

- Errors: 0. Answers extracted: 1000/1000. Every reply in both runs was a bare letter or an `<answer>X</answer>` tag, so the rule-based extraction is exact and the last-letter fallback was never used. LLM extraction would change nothing.
- The default resolution was applied: the log shows `Image processor size: {'longest_edge': 16777216, 'shortest_edge': 65536}`.

## Observations and open issues (no fixes made)

1. **The model avoids answer A on 4-option questions.** On 235 four-option items it picks A 24 times; A is correct 81 times. The predictions lean towards C and D (76 / 81 picks against 46 / 51 correct).
2. **MaRs-VQA scores 0/13 because of answer position.** All 13 MaRs items have answer A: the options come from the original MaRs-IB files `T1..T4`, and `T1` is always the target, never shuffled. Together with the A-avoidance in item 1, this gives 0%. It is only 13 items (≈1.3 points overall), but the MaRs number measures position bias, not reasoning. Possible fix: report shuffled options as a separate variant.
3. **PGM is at chance** (13.8 against 12.5), while RAVEN is 2–4× chance. Most of the Fluid Intelligence signal comes from RAVEN distribute_four and distribute_nine.
4. **ARC items score about 2× chance without the test input.** Because of the upstream prompt bug (`question.png` is never shown, see plan §2.3), the model sees only the example pairs and the options, yet scores 45–50% against 25% chance. The options themselves probably give away the answer, for example the correct output resembles the example outputs. Run C (show the test input) would measure how much the input actually adds.
5. **The low-resolution cap was not tested.** The local script's old default (`MAX_PIXELS=50176`) was not run, so its effect is unknown. It is only worth running if the resolution question matters for the project.

## Next steps (for the user to decide)

*Updated after the user's decision:* follow the paper's protocol exactly. No ARC prompt fix and no option shuffling. CogSense-8B is not re-run; its paper numbers are used.
- Optional: reproduce the paper's multi-sample rows for the base model (SC-Majority 36.2, SC-Reranking 36.6, n = 8). This needs a new `--n_samples` mode; see the explanation doc, §5.
- Then design our own method against the greedy baseline.
