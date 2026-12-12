# Plan: multi-agent "propose a theory, verify it" harness for CogSense-Bench

Date: 2026-12-10 · Status: **plan only, nothing built**
Baseline to beat: Qwen3-VL-8B-Instruct, greedy, direct answer: **36.6** (our Run B) / **35.5** (paper).
Background: [2026-12-10_cogsense_eval_explained.md](2026-12-10_cogsense_eval_explained.md), [results](2026-12-10_cogsense_qwen3vl8b_results.md)

---

## 1. Idea in one paragraph

Today the model looks at all the images once and names a letter. Instead, a **Proposer** agent writes explicit, checkable **theories** about the puzzle ("each output is the input rotated 90° clockwise", "every example shows a person riding a horse", "row 3 keeps the shape and adds one object"). A separate **Verifier** agent tests each theory **one example at a time** and does not see the Proposer's reasoning. Theories that fail are rejected, and the reason they failed goes back to the Proposer. A **Predictor** then checks each answer option against the theories that survive. A **harness** (controller) runs this loop until one option clearly wins, i.e. confidence is above a threshold, or the round budget runs out.

```
            ┌─────────────── feedback: failed checks, tied options ────────────────┐
            ▼                                                                      │
 question ─► Proposer ──K theories──► Verifier ──scored theories──► Predictor ──► Controller
 (images)   (generate)              (check each theory             (score each     confident? ──yes──► answer
                                     on each example)               option)            │no
                                                                                       └─► next round (≤ R)
                                                                                            │budget over
                                                                                            ▼
                                                                                  best-scored option (fallback)
```

All three roles use **the same Qwen3-VL-8B-Instruct** with different prompts, so the comparison with the baseline is fair: same weights, no training.

---

## 2. Theory types per puzzle family

One generic theory format does not fit all tasks. The harness routes each question by `data_source` to one of four families. Each family has its own theory format, its own checks, and its own "confident" condition.

| Family | Items | What a theory is | How the Verifier checks it | How the Predictor uses it | Built-in confidence signal |
|---|---|---|---|---|---|
| **Concept** (Bongard-HOI, Bongard-RWR+, Bongard-LOGO) | 481 | A concept shared by all example images ("a person holding a cup"; "shapes made of straight strokes only") | One yes/no question per example image: "Does this image show X?" (6 calls per theory) | One yes/no per option (8 calls) | Exactly **one** option should pass (the benchmark has 1 positive and 7 negatives). 0 passes means the theory is too narrow; 2+ means too broad. Either way the reason goes back to the Proposer. |
| **Odd one out** (CVR) | 93 | A rule shared by 3 of the 4 images ("all shapes touch the border") | Per image: "Does the rule hold here?" | The option that violates the rule | Exactly one image fails the rule |
| **Matrix** (RAVEN, PGM, MaRs) | 276 | Rules per attribute along rows: number / position / shape / size / colour, each constant, progression ±k, arithmetic or distribute-three | Check rows 1 and 2 panel by panel. *Phase 2:* a tool crops the 3×3 grid into panels so each check sees small images. | Put each option in as panel 9, then check row 3 | One option completes every rule |
| **Transformation** (KiVA, STARE, ARC-AGI) | 150 | An ordered program over a small set of operations: rotate(θ), flip(axis), scale(f), translate(dx,dy), recolour(a→b), add/remove k objects, plus free text for ARC | Per example pair: "Is After = T(Before)?" *Phase 3:* the harness actually applies T with PIL and measures image similarity (SSIM / pixel IoU). That is real verification, not the model's opinion. | Apply T to the test input and compare with each option | Similarity gap between the best and second-best option |

**ARC caveat:** under the paper's protocol the ARC test input (`question.png`) is not shown, so a theory cannot be *applied* to it. The Predictor can only ask which option looks like a valid output of T. The main results keep this protocol; showing `question.png` is reported only as an ablation (decision D2).

---

## 3. The loop (one question)

```
theories = []                                     # the ledger: theory, checks, score, round born
for round in 1..R:                                # R = 3 to start
    new = Proposer(question images, family schema, feedback(theories))       # K = 4 theories
    for T in new:
        T.checks = [Verifier(T, example_i) for each example]   # atomic yes/no with logprobs
        T.score  = mean P(yes) over examples; reject if any check has P(yes) < 0.2
    survivors = top-M theories by score (M = 3), kept across rounds
    for T in survivors:
        p_T(option) = normalise_over_options( Predictor(T, option) P(yes) )
    P(option) = Σ_T softmax(β · T.score) · p_T(option)
    if P(top) ≥ τ and P(top) − P(second) ≥ m:  return top     # τ ≈ 0.7, m ≈ 0.3, tuned on dev
    feedback = which examples each rejected theory failed + which options are tied
return argmax P(option)        # fallback; ablation: fall back to the greedy direct answer
```

- **Scores from logprobs, not text.** The vLLM server returns the probability of "Yes" vs "No" for every check. A wordy "yes" from an 8B model means little, but the probability can be compared and calibrated.
- **Each check is independent.** The Verifier gets a fresh context with only the theory and one example. It never sees the Proposer's reasoning or the other theories, which prevents rubber-stamping.
- **Feedback is specific.** In round 2 the Proposer sees, for example, "Theory 'holding a cup' failed on example 4 (P(yes)=0.1); options B and F both fit 'person in a kitchen'. Propose a theory that separates B and F."
- **Everything is traced.** Each question writes a JSONL trace (every call, prompt hash, theory, score and decision), so failures can be inspected afterwards.

---

## 4. Harness design

New folder `CS598_cvh/agentic_eval/`. The repo's `eval_lvip.py` stays untouched: the harness imports its data loading and scoring functions, so results are scored exactly like the baseline.

| Module | Job |
|---|---|
| `server` | Serves Qwen3-VL-8B-Instruct with vLLM (`envs/deeppresenter` has vLLM 0.11.2, which supports Qwen3-VL) through its OpenAI-compatible API. It uses the same image resolution as the baseline, prefix caching so repeated example images are cheap, and `logprobs=20`. Server and harness run inside one Slurm job on one H200. |
| `llm.py` | Async client with request batching, retries, and an on-disk cache keyed by (prompt, images, sampling settings), so re-runs are free. |
| `router.py` | Maps `data_source` to a family. |
| `agents/` | `proposer.py`, `verifier.py`, `predictor.py`: one prompt template per family, with JSON output for theories and yes/no plus logprob for checks. |
| `tools/` | Phase 2–3: crop the matrix grid into panels; rotate / flip / scale / translate / recolour; SSIM / IoU similarity; ARC grid-to-array colour quantisation. |
| `controller.py` | The loop in §3: budgets (R, K, M), stop rule, fallback, trace writer. |
| `run.py` | CLI (`--subset dev100\|all`, `--family`, `--rounds`, `--k`, `--tau`). Writes `result_lvip_*.json` in the baseline's format, so `analyze_cogsense.py` works unchanged, plus `traces/*.jsonl` and a cost summary. |

**Prompt sketches** (to be refined on the dev set):
- *Proposer (Concept):* "These 6 images all share one concept. Propose 4 different candidate concepts, each specific enough that typical everyday images would NOT satisfy it. Output a JSON list of {concept, why}." From round 2 it also gets the feedback block.
- *Verifier:* "Theory: ⟨T⟩. Look only at this image. Does the theory hold for it? Answer Yes or No." The harness reads P(Yes).
- *Predictor:* the same as the Verifier, applied to one option image.
- *Transformation proposer:* "Each pair shows Before → After. Describe the transformation as a JSON list of operations from {rotate, flip, scale, translate, recolour, add, remove} with parameters." Phase 3 executes the JSON.

---

## 5. Fairness rules (so the comparison with 35.5 / 36.6 holds)

1. **Same model** (Qwen3-VL-8B-Instruct) for every role, and no training.
2. **Same images per question** as the benchmark protocol shows. Crops and transforms derived from those images are allowed. ARC's `question.png` is used only in an ablation.
3. **The ground truth is never seen** by any agent. It is used only for final scoring.
4. **No tuning on the reported numbers.** There is no public training split: PediaMedAI publishes only CogSense-Bench on Hugging Face (checked 2026-12-10). Proposal: a fixed, stratified **dev-100** subset of the benchmark for all prompt and threshold development, then report **full-1000 and held-out-900** (D3).
5. **Report compute next to accuracy:** model calls, tokens and GPU minutes per question. Compare against **compute-matched baselines**. The paper makes this point itself: extra sampling alone gives about +1 point.

### Baselines, all with the same model and images
| ID | Method | Known value |
|---|---|---|
| B0 | Greedy direct answer (paper protocol) | 36.6 (HF) · re-run on vLLM in Phase 0 |
| B1 | SC-Majority, n = 8, direct answer | paper 36.2 |
| B2 | Single-agent CoT ("reason step by step, then `<answer>X</answer>`", using the paper's teacher task instructions) | new |
| B3 | B2 + SC-Majority, with n matched to our method's call budget | new (compute-matched) |
| **Ours** | Proposer–Verifier–Predictor loop | — |

### Ablations
- No Verifier (the Proposer's theories go straight to the Predictor).
- R = 1 (no refinement rounds).
- K ∈ {2, 4, 8}.
- τ sweep.
- Without the "exactly one option" constraint.
- Phase 3 tools on vs off.
- ARC with `question.png`.

---

## 6. Compute estimate (rough; Phase 0 will measure it)

- **Per Concept question per round:** 1 Proposer call + 4 × 6 example checks + 4 × 8 option checks ≈ **57 calls**. Most are single-image prompts of about 300–600 tokens, and prefix caching helps.
- **Per question overall:** ≤ 3 rounds and early stopping → about 60–170 calls on average, roughly **0.1–0.2 M calls** for a full 1000-question run.
- **Time:** vLLM on one H200 at an assumed 30–100 short requests/s gives **about 0.5–2 h per full run** and **about 5–15 min per dev-100 run**.
- **Cost:** GPU time only, no paid API. The Slurm 4 h limit is enough for one full run; longer sweeps can be split by family.

---

## 7. Phases and gates

| Phase | Work | Gate to continue |
|---|---|---|
| **P0: harness and server** (~½–1 day) | vLLM server job, `llm.py` with logprobs and cache, router, `run.py`. Reproduce **B0 through vLLM** on all 1000 questions. | B0 on vLLM is within about ±1.5 of 36.6. Throughput is measured, and §6 is updated. |
| **P1: generic loop** (~1–2 days) | Proposer/Verifier/Predictor with family prompts, VLM-only checks, the §3 controller, traces. Run on dev-100 with B2 alongside. | Ours > B2 and > B0 on dev-100. Read 20 traces to check the Verifier is not rubber-stamping (e.g. its P(yes) on failing examples). |
| **P2: family structure** | Bongard/CVR "exactly one" constraints with targeted feedback; matrix panel cropping with row-wise checks. | Gains on Concept and Matrix sources on dev-100 (especially PGM 13.8, RAVEN center_single 27.6, RWR+ 29.6). |
| **P3: executed verification** | Transformation DSL run with PIL, SSIM/IoU checks, ARC grid parsing. | Gains on KiVA/STARE on dev-100 without losses elsewhere. |
| **P4: full evaluation** | Freeze prompts and thresholds. Run all 1000 for Ours, B0 (vLLM), B1, B2, B3 (compute-matched) and the ablations. Write-up with per-family tables, calibration plot (accuracy vs confidence), stop-round histogram and cost table. | — |

---

## 8. Main risks

| Risk | Mitigation |
|---|---|
| The 8B Verifier says "yes" to everything | Use logprob scores, contrastive constraints ("exactly one option passes"), and a calibration check on dev before trusting τ. |
| The 8B model's perception is too weak (counting, fine strokes in Bongard-LOGO, small RAVEN panels) | Panel cropping and zoom (P2) and executed transforms (P3), so fewer judgements rely on the VLM. |
| Theories are vague ("they are similar") | Schema-constrained JSON theories, and the Proposer is told that a theory accepting most options is rejected. |
| The gain is just extra compute | The compute-matched B3 baseline and a calls-per-question table. |
| Overfitting prompts to the test set | Develop on dev-100 only, freeze before P4, report held-out-900. |
| ARC is not solvable without its input | Keep the protocol in the main table and report the `question.png` ablation separately. |

---

## 9. Decisions needed

- **D1, model:** all roles on Qwen3-VL-8B-Instruct (recommended: fair, same model as the baseline). Alternatively allow a stronger Proposer (Qwen3-VL-8B-Thinking or 32B, both cached) as a separate variant.
- **D2, inputs:** main results use the protocol's images only (recommended). ARC with `question.png` is an ablation only.
- **D3, dev set:** fixed stratified dev-100 from the benchmark and report held-out-900 too (recommended: fast). Alternatively, build a dev set from the original public sources (RAVEN, Bongard-LOGO, CVR, KiVA, ARC training): cleaner, but more work and some risk of overlap with the test items.
- **D4, tools:** allow executed image tools (P2–P3; recommended, since that is what makes "the theory holds up" checkable). The method would then be reported as *training-free, tool-augmented*.
- **D5, scope order:** start P1 on all families, or on the Concept family first (481 items, the clearest propose-and-check structure, and the "exactly one option" signal makes confidence natural).
