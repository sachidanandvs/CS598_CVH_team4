# version2 multi-agent harness: CogSense-Bench results

Date: 2026-12-10 · Code: [`CS598_cvh/version2`](../version2/README.md) · Plan: [2026-12-10_multiagent_theory_verifier_plan.md](2026-12-10_multiagent_theory_verifier_plan.md)
Model for every role: **Qwen3-VL-8B-Instruct**, on a dedicated vLLM 0.11.2 server (1×H100). Run: `version2/runs/full_v1` (all 1000 items); tuning run `version2/runs/dev100_v1`.

## What was built

- **Proposer → Verifier → Predictor → controller loop**, up to 3 rounds. Each round proposes 4 theories; the best 3 that pass verification go on to the Predictor. The loop stops when P(top) ≥ 0.7 and the margin over the second option ≥ 0.3.
- **Verifier and Predictor scores** are P(Yes) read from first-token logprobs. Each check runs in a fresh context with one image or one row.
- **Families:** concept (Bongard), odd-one-out (CVR), matrix (RAVEN/PGM/MaRs; the grid is cropped into row strips and each option is pasted in as panel 9), KiVA (each option is laid out next to the test object as a before|after pair), ARC (protocol: no test input), and generic (STARE).
- **Direct baseline (B0)** = the paper's exact prompt. `tests/check_protocol.py` found 0 mismatches against `eval_lvip.py` over all 1000 items. Decoding is greedy with max 4096 tokens, on the same server.
- **Decision rules,** all computed from the same calls:
  - **loop:** the loop's own argmax.
  - **gated:** the loop's answer if it stopped confident, otherwise the direct answer.
  - **fusion:** argmax of P_loop × P_direct. P_direct is the direct call's probability over the option letters.
  - **filter:** keep the options that pass every surviving theory, then let P_direct choose among them. **Defined after looking at dev-100.**
- **Settings:** v1 defaults (R=3, K=4, M=3, τ=0.7, margin 0.3, β=5), frozen before the full run. No tuning was done on the held-out 900.

## Overall

| Rule | All 1000 | held-out 900 | Δ vs direct (held-out) | exact McNemar p (held-out) |
|---|---|---|---|---|
| direct (B0, vLLM) | 35.3 | 35.0 | — | — |
| loop (falls back to direct on 126 no-theory questions) | 35.9 | 35.8 | +0.8 | 0.70 |
| loop, pure (no fallback; added 2026-12-11) | 32.4 | — | — | — |
| gated | 36.9 | 36.3 | +1.3 | 0.25 |
| **fusion** | **38.0** | **37.7** | **+2.7** | **0.006** |
| filter (post-hoc) | 37.5 | 36.6 | +1.6 | 0.13 |

Reference points:
- Paper greedy is 35.5 and paper SC-Majority with n=8 is 36.2. Our HF greedy run was 36.6.
- Direct through vLLM gives 35.3, inside the ±1.5 gate. Fluid is lower than in the HF run: 25.7 vs 29.7.

Fusion against direct on all 1000 items: it fixes 54 answers and breaks 27 (p=0.004).

## By dimension (all 1000)

| Dimension | N | paper | direct | loop | gated | fusion | filter |
|---|---|---|---|---|---|---|---|
| Fluid | 276 | 31.2 | 25.7 | 15.2 | 23.6 | 27.5 | 26.8 |
| Crystallized | 368 | 34.8 | 38.6 | **45.1** | 44.0 | 42.4 | 42.1 |
| Visuospatial | 113 | 31.0 | 27.4 | 29.2 | 26.5 | **33.6** | 31.9 |
| Mental Sim. | 150 | 45.3 | 50.7 | **55.3** | 51.3 | 52.7 | 53.3 |
| Visual Routines | 93 | 40.9 | 35.5 | 37.6 | 37.6 | 33.3 | 35.5 |
| **Overall** | 1000 | 35.5 | 35.3 | 35.9 | 36.9 | **38.0** | 37.5 |

## By source (all 1000)

| Source | N | direct | loop | fusion |
|---|---|---|---|---|
| Bongard-HOI | 216 | 44.4 | 49.1 | 48.6 |
| Bongard-RWR+ | 152 | 30.3 | **39.5** | 33.6 |
| Bongard-LOGO | 113 | 27.4 | 29.2 | **33.6** |
| CVR | 93 | 35.5 | 37.6 | 33.3 |
| RAVEN center_single | 58 | 27.6 | 10.3 | 27.6 |
| RAVEN distribute_four | 60 | 31.7 | 15.0 | 38.3 |
| RAVEN distribute_nine | 51 | 45.1 | 17.6 | 37.3 |
| PGM | 94 | 13.8 | 14.9 | 19.1 |
| MaRs | 13 | 0.0 | 30.8 | 0.0 |
| ARC-AGI | 31 | 58.1 | 51.6 | 58.1 |
| ARC-AGI-2 | 80 | 47.5 | 50.0 | 46.2 |
| STARE | 26 | 46.2 | 61.5 | 53.8 |
| KiVA | 13 | 61.5 | 84.6 | 76.9 |

## Loop behaviour and cost

- **Confident stops:** 35% of questions. Loop accuracy on those is 51.9%; direct scores 47.3% on the same questions. On the 65% that are not confident the loop scores 27.3% and direct 28.8%. So confidence is informative, but the not-confident answers are no better than direct.
- **No theory survived verification** in 126 questions (most of them concept). These fall back to the direct answer.
- **Cost per question:** about 55 model calls, 21k prompt tokens and 200 generated tokens, against 1 call for direct. Most calls are 1-token Yes/No checks.
- **Wall time:** 1h12m for 845 questions on one H100. It was slower than dev-100 because the multimodal cache had to be turned off (see below).

## Issues (for review; nothing below has been changed)

1. **The matrix family hurts.** Loop accuracy on Fluid is 15.2 against 25.7 for direct. The verified row rules are too loose: on dev-100 the correct option passes every surviving rule in 17 of 26 matrix items, but so do 4.3 options on average. The 8B Verifier also cannot read panel attributes reliably, which is the same perception bottleneck the cs598_cvh team found. Fusion and filter avoid the damage, but they add nothing on matrices.
2. **No compute-matched control yet.** The loop uses about 55 calls per question. The paper's SC-Majority (n=8) adds only +0.7, which suggests extra sampling alone does not explain +2.7. Still, the plan's B1 (SC-Majority n=8) and B3 (CoT plus self-consistency at matched compute) have not been run.
3. **The gain comes from combining with direct, not from replacing it.** The loop alone is +0.8 and not significant. Fusion (+2.7, significant) is the method to report: a theory-verification prior multiplied by the direct answer's probabilities.
4. **Direct on vLLM vs HF:** 35.3 vs 36.6, with Fluid 25.7 vs 29.7. Both are greedy, so kernel and numerical differences are the likely cause. Every comparison in this document uses the same vLLM server, so the comparisons themselves are fair.
5. **Not implemented yet:** Phase 3 executed transforms (applying rotate/flip/scale with PIL plus SSIM for KiVA/STARE/ARC), the ARC `question.png` ablation, and ablations of K, R and τ.
6. **Infrastructure:** vLLM 0.11.2 crashed with "Expected a cached item for mm_hash" under concurrent multi-image load. The engine died but the API stayed up, so clients hung for 2 hours. The fix is `--mm-processor-cache-gb 0`, now in `version2/vllm_server.sbatch`. **The team's `cs598_cvh/scripts_slurm/vllm_server.sbatch` lacks it.**
7. **Fixed scoring bugs, already applied:**
   - ARC answers tokenise as `>B`, so ARC had no direct letter probabilities. Fixed, and recomputed from the cache with `refresh_direct.py`.
   - The filter rule broke ties between options in set order, which is not deterministic. Fixed with a sorted tie-break.

## Possible next steps (awaiting the user)

- **A. Matrices:** use an executed verifier: the team's measured-attribute solver, or pixel statistics (counts, areas, colours) per panel. Alternatively, exclude matrices from the loop and keep direct for them.
- **B.** Run B1 and B3 compute controls so the +2.7 can be attributed to the method rather than to extra compute.
- **C.** Phase 3 executed transforms for KiVA, STARE and ARC.
- **D.** Selectivity-weighted theories for concept/odd: weight each theory by how well it separates the options ("exactly one option passes"), not only by its support on the examples.
