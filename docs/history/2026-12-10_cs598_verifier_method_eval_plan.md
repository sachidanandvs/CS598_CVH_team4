# CS598 "independent verifier" method: explanation, code review, evaluation plan

Date: 2026-12-10 · Status: **plan only; nothing has been run against a model**
Code: `CS598_cvh/cs598_cvh/` (extracted from `cs598_cvh.zip`, without the macOS `.venv` and `__MACOSX` files)
Proposal: *Can an Independent Verifier Improve Visual Matrix Reasoning?* (Fang, Sarmini, Ozden, Li)
Backbone for every role and baseline: **Qwen/Qwen3-VL-8B-Instruct**, self-hosted with vLLM. No closed-source model, so the proposal's optional GPT-5 subset and the OpenRouter option in `TODO.md` are dropped.

---

## 1. The method

### 1.1 Research question

For 3×3 visual matrix puzzles: does checking each candidate rule in a **fresh context**, where the checker never sees the proposer's reasoning, catch more errors than the **same model checking its own work in one conversation**, at the same number of calls? The answer is measured as paired gains and losses on each item, not just overall accuracy.

### 1.2 Benchmark the code is built for

VCog-Bench (`IrohXu/VCog-Bench`, Cao et al., COLM 2025). This is the "Paper 3" benchmark in the Cognition-MLLM repo, **not CogSense-Bench**.

| Set | Items | Options | Use |
|---|---|---|---|
| `manifest_mars.jsonl` | 480 (80 MaRs-IB source puzzles × 3 forms × 2 distractor types) | 4 | main evaluation |
| `manifest_raven140.jsonl` | 140 (seeded sample, seed 598) | 8 | transfer evaluation |
| `manifest_raven_heldout.jsonl` | 420 | 8 | unused |
| `ablation_ids.json` | 60 MaRs items (one per source puzzle) | 4 | ablations |

`data_prep/build_manifest.py` rewrites every item into answer-free inputs:
- an opaque id;
- `grid.png` at 672 px;
- the 8 visible cells cropped to 224 px each (RAVEN grid lines blanked);
- the options in a **shuffled** order fixed per item;
- `full_<L>.png`, the grid with option L pasted into the empty cell.

The gold label, the raw filenames (in MaRs `T1` is always the answer) and the option descriptions go only to `key.jsonl`, which only `eval/score.py` reads. The processed data is already in the zip, and gold letters are balanced (MaRs A/B/C/D = 119/120/122/119).

### 1.3 The "agents"

All agents are the **same model with different prompts and contexts**. "Multi-agent" here means *context isolation*: every step is a new one-message conversation. The rule tracker is plain Python, not a model.

```
                 ┌──────────────────────── round r (≤ 3) ────────────────────────┐
 grid + 8 cells ─┤ PROPOSER (1 call)   "propose ≤4 one-attribute rules, row/column,│
                 │   + history of        checkable cell by cell"  → JSON rules     │
                 │   examined rules                                               │
                 │        │ each new, non-duplicate rule                          │
                 │        ▼                                                       │
                 │ VERIFIER (1 fresh call per rule; sees rule + grid + cells,     │
                 │   NOT the proposer's rationale, NOT the options)               │
                 │   checks rows/cols 1–2, cites cells → accepted/rejected/uncertain│
                 │        │                                                       │
                 │ TRACKER (code): rule ledger, verdicts, cited cells, duplicates, │
                 │   (option, rule) contradictions, per-round snapshots           │
                 │        │ all accepted rules so far                             │
                 │        ▼                                                       │
                 │ SELECTOR  a) PREDICT (grid, no options): describe r3c3         │
                 │           b) MATCH (options, no grid): which rules each option │
                 │              satisfies + stated pick                           │
                 │   score(option) = #satisfied rules not contradicted for it     │
                 │   unique max → pick; tie → stated pick if tied, else CHOOSE call│
                 │        ▼                                                       │
                 │ FINAL CHECK (fresh call; the completed grid with that option): │
                 │   does every accepted rule hold on row 3 / column 3?           │
                 │   none fails → STOP, answer = option ("verified")              │
                 │   some fail → record (option, rule) contradictions → next round│
                 └────────────────────────────────────────────────────────────────┘
 after 3 rounds: best-scoring option (tie → CHOOSE) · no accepted rule at all → CHOOSE among all options
```

- Budget per item: up to 8 calls per round (1 propose + ≤4 verify + predict + match + final check), up to 24 over three rounds, plus at most one fallback choice. All calls are greedy (temperature 0), with a 768-token output cap.
- Everything is logged: the trace holds every rule, verdict, cited cell and decision, and `calls.jsonl` holds every call with its tokens.

### 1.4 Conditions being compared (`src/run.py --method …`)

| Method | What it is | Calls per item |
|---|---|---|
| `direct` | grid + options, "letter only" | 1 |
| `cot` | the structured `<think>/<answer>` prompt of Cao et al., written from the paper's description because the original prompt is unpublished | 1 |
| `vote` | majority of N `cot` samples at temperature 0.7, where **N = the calls `full` used on that item** (compute-matched) | N |
| **`full`** | the pipeline above, each step in a fresh context | ≤ 25 |
| **`control`** | the **same steps, text and images**, appended to **one growing conversation**, so the model sees all of its own earlier reasoning | same schedule |
| `full_verifier_rationale` | ablation: the verifier also reads the proposer's explanation | ≤ 25 |
| `full_no_history` | ablation: the proposer is not told which rules were already examined, and selection uses only the current round | ≤ 25 |

The key contrast is **`full` vs `control`**: same steps, the only difference is context isolation. `eval/score.py` reports, per method and dataset:
- accuracy, with invalid answers counted as wrong;
- accuracy by MaRs distractor type;
- calls and tokens per item;
- pipeline statistics: rounds, verdict mix, fallbacks, reappearing rules, parse errors;
- the paired `full` vs `control` comparison: corrected and overturned counts, accuracy difference with a 95% **cluster bootstrap** (resampling the 80 MaRs source puzzles), and an exact McNemar test;
- a balanced sample of up to 30 disagreements for the two-reviewer audit.

---

## 2. Code review

The test suite passes (`python3 -m pytest tests -q`: **30 passed**). The tests use a scripted fake model, so they don't exercise the cases below. I reproduced items 2.1–2.5 with the fake model (`session_logs/cs598_probe_bugs.py`; run `python3 -I session_logs/cs598_probe_bugs.py cs598_cvh` from `CS598_cvh/`). **Nothing has been changed in the code.**

### Bugs that affect results (fix before the freeze)

| # | Where | Problem | Reproduced |
|---|---|---|---|
| 2.1 | `pipeline.py:274-280` (`final_check`) | **A final check whose JSON doesn't parse counts as "verified".** `parse_error=True` yields `failed=[]`, so the loop stops and reports the option as verified. With an 8B model and a 768-token cap, truncated JSON is likely, which would inflate the "verified" stops and skip later rounds. | truncated JSON → `stop=verified`, `parse_error: True` |
| 2.2 | `pipeline.py:102-110` + `137` (`no_history` ablation) | **The memory ablation degenerates.** With no history, the proposer's prompt is identical in every round. At temperature 0 it returns the same rules (cache hits), and the tracker marks them `duplicate`, so they are neither re-verified nor counted in "this round's accepted". Rounds 2–3 therefore do nothing, and the ablation measures "one round", not "no memory". | rules `[(1,1,accepted),(2,2,duplicate),(3,3,duplicate)]`, accepted per round `[[1],[],[]]`, propose calls cached `[False,True,True]` |
| 2.3 | `pipeline.py:263-271` + `_best` | **A tie-break can re-pick an option the final check already rejected.** Once every option scores 0, the selector's stated pick (often the option it just lost) wins the tie. That spends a whole round re-checking a known failure, and the post-loop fallback can also return a contradicted option. | round 3 re-picks A after A was contradicted in round 1 |
| 2.4 | `parsing.py:7` (`_ANSWER`) | **Case-insensitive letter capture.** "The answer is a triangle…" parses as **A**. This matters for `cot`/`vote` replies without `<answer>` tags. | `'The answer is a triangle with two dots.' → A` |
| 2.5 | `pipeline.py` (Fresh context) + `run.py` vote budget | **Cache hits are counted as calls.** When a round adds no new accepted rule, PREDICT and MATCH get identical prompts and hit the cache, but they still add to `n_calls` and to the cost table, because the step names differ. This inflates the cost reported for `full` and the vote budget N, which makes `vote` look more expensive and stronger than a true compute match. | `n_calls=16`, real requests 11, 5 cached |

### Correctness and robustness issues (smaller, but affect reporting)

- **2.6 Failed items drop out of the denominator** (`score.py`). An item whose call raised (for example HTTP 400 for context too long) is never written to `preds_*.jsonl`. Accuracy is then computed over fewer items, and the paired test drops the item silently. Because `control` builds the longest contexts, it is most likely to lose exactly its hardest items. Fix: score against the manifest and count missing items as invalid, or at least report n.
- **2.7 4xx errors are not retried** (`llm.py:202`). That is correct, but it means a context-length error fails the same way on every rerun. The server must allow long contexts: a `control` conversation reaches about 24 turns × 9 images ≈ 216 images and roughly 50k tokens. See §3.2.
- **2.8 The 768-token output cap** is likely tight for Qwen3-VL-8B. The `cot` prompt asks for a description of all 8 panels plus a test of every option, and the verifier returns per-row JSON. Truncation makes an answer invalid, or turns a verdict into "uncertain". Measure `finish_reason == "length"` in the pilot. If it is above about 5%, raise the cap for **all** methods (for example to 1536).
- **2.9 `vote` sends no seed** (`baselines.py:45`). Samples are reproducible only through the cache. Pass `seed=sample_idx`.
- **2.10 Comments assume Qwen2.5-VL.** The README and `build_manifest.py` assume a 28 px patch unit. Qwen3-VL uses 32 px; 672 and 224 are both multiples of 32, so nothing breaks. But 224×224 cells are **below Qwen3-VL's default minimum** of 65,536 px, so the server upscales them to 256×256 (64 tokens each). Pin the pixel settings on the server and record them (D4).
- **2.11 Difficulty labels are missing.** They aren't in the release, so the proposal's "accuracy by difficulty" table stays empty (`TODO.md`). This is a data gap, not a bug.
- **2.12 No practice set exists.** The prompts are untested first drafts, and the proposal requires tuning on separate practice puzzles (see D3).

### Changes from the proposal implied by your instructions

- **Backbone: Qwen3-VL-8B-Instruct instead of Qwen2.5-VL-7B-Instruct.** The proposal planned Qwen3-VL-8B only as a `direct` comparison. The write-up should say so, and the team should agree.
- **No GPT-5 subset.**

---

## 3. Evaluation plan

### 3.1 Which benchmark (decision D1)

"This benchmark (Cognition-MLLM)" can mean two things:

1. **VCog-Bench MaRs-480 + RAVEN-140.** This is what the method and proposal are built for, and it is already prepared in `data/processed/`. **Recommended as the main evaluation.**
2. **CogSense-Bench**, where we already have the greedy baseline (36.6 overall). The method only applies to its **3×3 matrix items**: the **Fluid Intelligence** dimension, 276 items (RAVEN 169, PGM 94, MaRs 13). Each is one square grid image plus option images (RAVEN 480 px with the missing cell blacked out, PGM 500 px with a grey "?" box, MaRs 384 px blank). The other 724 items (Bongard, ARC, CVR, STARE, KiVA) are not 3×3 matrices, and the proposer/verifier prompts don't fit them.
   - This needs a small **adapter**, a new `data_prep/build_manifest_cogsense.py`:
     - resize each grid to 672 px, then crop the cells (PGM's 500 px isn't divisible by 3, so resize first);
     - build the completed grids;
     - **keep the original option order**, as the paper protocol does (no shuffling).
   - The model code doesn't change.
   - Compare against our greedy Fluid baseline of **29.7** (paper 31.2) and the code's own `direct` on the same items.
   - The 13 MaRs items in CogSense-Bench are also in VCog MaRs-VQA, so report them separately and never tune on either.

**Recommendation:** run (1) as the main study and (2) as a secondary track.

### 3.2 Infrastructure (no model-code changes)

- **Server:** vLLM **0.11.2** (`envs/deeppresenter`, supports Qwen3-VL) serves `Qwen/Qwen3-VL-8B-Instruct` from the existing HF cache. Server and client run inside one Slurm job on 1×H200 (`rehg-h200` / `rehg-H200-normal`). Flags:
  - `--max-model-len 131072` for the long `control` contexts;
  - `--limit-mm-per-prompt '{"image": 256, "video": 0}'`;
  - `--enable-prefix-caching`, so repeated grids and conversation prefixes are cheap;
  - `--generation-config vllm`, so the model's default `top_k`/`top_p`/temperature don't override the request's settings;
  - pinned image-pixel limits (D4);
  - `--seed 0`.
  - The exact `--mm-processor-kwargs` names will be checked on the first start.
- **Client:** the repo's `src/run.py` with `--base-url http://localhost:8000/v1 --model Qwen/Qwen3-VL-8B-Instruct --workers 32`. Raising workers from 8 to 32 changes throughput only, not results.
- **Python:** the code needs only the standard library, Pillow and numpy. Use the conda base `python3` (Pillow and pytest present, tests pass), not the macOS `.venv` from the zip.
- **One sbatch script** (new, in `cs598_cvh/scripts_slurm/`): start the server in the background, wait for `/health`, run the methods in order (`vote` after `full`), run `score.py`, then stop the server. Logs are unbuffered (`python -u`).

### 3.3 Phases

| Phase | What | Gate |
|---|---|---|
| **P0: server smoke** | Start vLLM, run `direct` on 10 MaRs items, and look at the call log: image tokens per call, latency, `finish_reason`. | Calls succeed, and the token counts match the expected ~950 image tokens for grid + 8 cells. |
| **P1: code fixes** (only after your review; see D2) | Fix 2.1–2.6 and 2.9, add a test for each, rerun the test suite. | All tests pass, including the new ones. |
| **P2: pilot on the practice set** (D3) | All 5 main methods on 30 practice items. Inspect JSON parse rates, verdict mix (is the verifier rubber-stamping?), fallback rates, `finish_reason=length` rate, calls and tokens per item, and wall time. Fix prompt *format* problems only. | Parse errors < 5% per step and truncation < 5%; otherwise adjust the cap (D5). The §3.4 runtime estimate is updated. |
| **P3: freeze** | `git init` commit + tag, record `PROMPT_HASH` and the server flags. | — |
| **P4: VCog main runs** | `run_mars/`: `direct`, `cot`, `full`, `control`, `vote` on 480 items. `run_raven140/`: the same 5 on 140 items. Ablations `full_verifier_rationale` and `full_no_history` on the 60 ablation ids. | No missing items (2.6). |
| **P5: CogSense Fluid-276** (if D1 includes it) | Adapter, then the same 5 methods. | Our `direct` lands near the HF greedy Fluid score of 29.7. |
| **P6: scoring and analysis** | `eval/score.py <run> --audit 30` for each run, plus a summary write-up in `session_logs/`. The two-reviewer audit (Chen, Bo) is done by people. | — |

### 3.4 Compute estimate (rough; P2 will measure it)

Assumptions: Qwen3-VL image tokens are grid 441 + 8 cells × 64 ≈ 950 per step, plus 64 per option. Most of the load is output tokens; a vLLM 8B model on an H200 at concurrency 32 is assumed to decode about 1.5–3k tokens/s in aggregate.

| Run | Calls | Output tokens (est.) | Time on 1×H200 |
|---|---|---|---|
| MaRs `direct` + `cot` | 960 | ~0.4 M | ~5 min |
| MaRs `full` | ~5–8k (avg 10–16 per item) | ~1.5–2.5 M | ~15–30 min |
| MaRs `control` | same schedule | ~1.5–2.5 M, plus long prefills | ~20–45 min |
| MaRs `vote` | ~5–8k CoT samples | ~3–5 M | ~25–60 min |
| RAVEN-140, all 5 methods | ~0.3× MaRs | | ~30–60 min |
| Ablations (60 items × 2) | | | ~10 min |
| CogSense Fluid-276, all 5 methods | ~0.6× MaRs | | ~1–1.5 h |

**Total: about 3–5 H200-hours, at no API cost.** The study splits into two or three Slurm jobs of 4 h or less; each run resumes from its cache and preds files.

### 3.5 What will be reported

- Accuracy per method and dataset (invalid counted as wrong), with chance at 25% for MaRs and 12.5% for RAVEN.
- **`full` vs `control`**: corrected and overturned counts, difference with a 95% cluster-bootstrap interval, McNemar p-value. `full` vs `vote` is the compute-matched check.
- Cost per item: calls (also unique calls, after fix 2.5), input and output tokens.
- Pipeline statistics: stop reason (verified / max_rounds / no_rule), verdict mix, fallbacks, reappearing rules.
- MaRs accuracy by distractor type (`pd` / `md`).
- Ablations on the 60 items.
- For CogSense: the Fluid-276 results next to the 29.7 baseline, per source (RAVEN / PGM / MaRs). PGM is at chance (13.8) in the baseline.

---

## 4. Decisions for you

- **D1, benchmark:** VCog MaRs-480 + RAVEN-140 as the main study, plus CogSense Fluid-276 through the adapter as a secondary track (**recommended**). Alternatives: VCog only, or CogSense Fluid only.
- **D2, code fixes:** fix 2.1–2.6 and 2.9 before any real run (**recommended**; they change results or their reporting), each with a new test. Or run the code as-is and only document the issues.
- **D3, practice set for the pilot:**
  - **30 items from `manifest_raven_heldout`**, used only for format and parse checks, recorded as "burned", never reported (**recommended**; quick). The README says not to tune prompts on the held-out set, so this needs the team's OK.
  - Alternatively, generate practice puzzles with the I-RAVEN generator, as `TODO.md` suggests. This is cleaner but takes setup time.
- **D4, image resolution:** keep Qwen3-VL's default pixel limits (cells upscaled to 256 px; the same protocol as the CogSense baseline; **recommended**). Or pin `min_pixels` to 50,176 so cells stay at 224 px.
- **D5, output cap:** keep 768 unless the pilot shows more than 5% truncation, then raise it to 1536 for every method (**recommended**).
- **D6, CogSense option order:** keep the original order (paper protocol, **recommended**). The A-avoidance bias seen in the baseline then also affects this method.

This plan evaluates the team's existing method. The earlier generic plan ([2026-12-10_multiagent_theory_verifier_plan.md](2026-12-10_multiagent_theory_verifier_plan.md), decisions D1–D5 there) is on hold unless you want to pursue it as well.
