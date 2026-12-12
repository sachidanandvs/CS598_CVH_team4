# Plan: evaluate Qwen3-VL-8B-Instruct on CogSense-Bench

Date: 2026-12-10
Repo: `CS598_cvh/Cognition-MLLM` (PediaMedAI/Cognition-MLLM, `main` @ 9b2fbec)
Benchmark code: `cogsense/Code/` (paper: *Toward Cognitive Supersensing in MLLMs*, NeurIPS 2026)

---

## 1. Setup audit: what is already in place

| Item | Status | Evidence |
|---|---|---|
| Repo clone | OK, up to date with `origin/main` | `git status` |
| Benchmark data | **Downloaded and complete** | `cogsense/Code/data/CogSense-Bench/CogSense-Bench.jsonl`: 1000 items, 1000 item folders, 312 MB; all 11,114 image paths in the jsonl resolve |
| Model weights | Cached, complete | `~/.cache/huggingface/hub/models--Qwen--Qwen3-VL-8B-Instruct` (4/4 safetensors, 17 GB, no `.incomplete`). `CogSense-8B` is cached too. |
| Conda env | `envs/cogsense` works | torch 2.15.0+cu132, transformers 5.0.0, accelerate 1.16.0; `evaluation/eval_lvip.py` imports cleanly. No `flash_attn`, so `sdpa` attention is used (OK). |
| Local edits (uncommitted) | `evaluation/eval_lvip.py`, `evaluation/run_eval_lvip.sh` | These add CLI flags (attention, min/max pixels, temperature, max_new_tokens), a checkpoint save every 50 items, foreground run for Slurm, and more robust answer extraction (last `<answer>` tag, `\boxed{}`, leading letter, last valid letter). |
| Slurm script | `cogsense/Code/scripts_slurm/eval_cogbench.sbatch` (untracked) | 1×H200, `rehg-h200` / `rehg-H200-normal`, 8 CPU, 64 GB, 4 h; `MODEL_PATH=Qwen/Qwen3-VL-8B-Instruct` |
| Previous run | **None finished.** `outputs/` is empty. | Job **13121411** is `PENDING`, reason `user_env_retrieval_failed_requeued_held`: Slurm could not load the user environment, then requeued and held the job. Job 13120160 was cancelled. |

### How the benchmark was downloaded (for reference / re-download)

The data is on Hugging Face as `PediaMedAI/CogSense-Bench` (dataset repo). The jsonl stores image paths relative to its own folder, so the whole repo must be downloaded into one directory:

```bash
cd CS598_cvh/Cognition-MLLM/cogsense/Code
python -c "from huggingface_hub import snapshot_download; \
snapshot_download('PediaMedAI/CogSense-Bench', repo_type='dataset', local_dir='data/CogSense-Bench')"
# or: hf download PediaMedAI/CogSense-Bench --repo-type dataset --local-dir data/CogSense-Bench
```

Verify: 1000 lines in the jsonl, and every path in `path`, `options` and `pattern[*]` exists (all 11,114 do now).

### Benchmark composition (from the jsonl)

| Dimension | N | Sources | Options | Chance |
|---|---|---|---|---|
| Fluid Intelligence | 276 | PGM 94, RAVEN 169, MaRs-VQA 13 | 8 (13 items have 4) | 13.1% |
| Crystallized Intelligence | 368 | Bongard-HOI 216, Bongard-RWR+ 152 | 8 | 12.5% |
| Visuospatial Cognition | 113 | Bongard-LOGO | 8 | 12.5% |
| Mental Simulation | 150 | ARC-AGI-2 80, ARC-AGI 31, STARE 26, KiVA 13 | 4 (21 items have 3) | 26.2% |
| Visual Routines | 93 | CVR odd-one-out | 4 | 25.0% |
| **Overall** | **1000** | | | **15.9%** |

Each question has 4–19 images (mean 11.1). The median image is about 490×490 px.

### Target numbers from the paper (project page `cogsense/static/js/site.js`)

| Model | Fluid | Cryst. | Visuo. | Sim. | Routines | Avg |
|---|---|---|---|---|---|---|
| **Qwen3-VL-8B (base)** | 31.2 | 34.8 | 31.0 | 45.3 | 40.9 | **35.5** |
| Qwen3-VL-8B SFT | 51.1 | 76.6 | 63.7 | 59.3 | 41.9 | 62.3 |
| CogSense-8B | 63.8 | 91.0 | 69.0 | 68.0 | 50.5 | 73.8 |

"Avg" is accuracy over all 1000 items, weighted by item count, not a mean of the five dimensions. It matches the 35.5 base row exactly.

---

## 2. Problems found (to resolve before the real run)

1. **The queued job will not run as it stands.** Job 13121411 is held after an environment-retrieval failure. It also uses the settings in item 2, so it would not be comparable to the paper anyway. → Cancel it and resubmit.

2. **The image resolution is cut about 5×.** The local `run_eval_lvip.sh` now defaults to `MIN_PIXELS=784, MAX_PIXELS=50176`, which caps every image at about 224×224 (about 49 visual tokens). The upstream script set no override, so it used the model defaults (`shortest_edge=65536`, `longest_edge=16777216` px), which leave a 490×490 image unchanged at about 236 tokens. Fine-grained puzzles (RAVEN/PGM, Bongard-LOGO, ARC grids) will suffer. At default resolution a question is about 2.6k visual tokens, which an H200 handles easily. → For the paper-comparable run, pass `MIN_PIXELS=65536 MAX_PIXELS=16777216` (the model defaults), or change the defaults in the script.

3. **ARC-AGI items never show the test input (upstream bug).** 111 of 150 Mental Simulation items have a `pattern` field. `make_chat_input_arc_agi_single_choice()` shows the before/after examples and the options, but never `entry["path"]` (`<id>/question/question.png`), which is the grid the rule must be applied to. The model has to guess which output fits without seeing the input. This code is unchanged from upstream, so the paper's 45.3 on Mental Simulation was almost certainly measured the same way. → Keep it for the paper-comparable run. Report a fixed variant separately (Run C).

4. **Sampling is not deterministic.** The default `TEMPERATURE=0.1` samples (`do_sample=True`, with the model's own `top_k=20, top_p=0.8`). This reproduces upstream behaviour, but scores will move by about ±1 point between runs. → Add a greedy run (`TEMPERATURE=0`) as the stable number.

5. **The extraction-rate number is inflated.** The prompt asks for "ONLY the letter", so Instruct replies should be a bare letter. The final fallback, however, takes the *last* standalone capital letter it finds, which can pick up a stray "I" or "A" from prose. The paper used GPT-4o-mini extraction (`USE_LLM_EXTRACTION=true`). → After the run, inspect every reply that is not a bare letter. If there are many, re-score offline with LLM extraction (1000 short gpt-4o-mini calls, well under $0.10).

6. **Unverified: CUDA 13.2 wheel on the H200 node.** torch is built for cu132. The smoke test (step 2) checks this before the full run.

Minor points: `eval_lvip.py` always loads the `CogSenseForConditionalGeneration` subclass. With the stock Qwen3-VL config `nfp_head` is `None`, so it behaves exactly like vanilla `Qwen3VLForConditionalGeneration`, and no change is needed. `qwen_vl_utils` is not installed, and the eval script does not need it.

---

## 3. Execution plan

All commands run from `CS598_cvh/Cognition-MLLM/cogsense/Code`. The sbatch script already exports `HF_HOME` and the `cogsense` env `PATH`. Extra variables reach `run_eval_lvip.sh` through Slurm's default `--export=ALL`.

### Step 1: Clear the stuck job
```bash
scancel 13121411
```
If a resubmitted job hits `user_env_retrieval_failed` again, submit from a normal login shell with `sbatch --export=ALL ...`, and check that `~/.bashrc` returns quickly for non-interactive shells.

### Step 2: Smoke test (5 items, ~5–10 min including model load)
```bash
TEST_MODE=true MIN_PIXELS=65536 MAX_PIXELS=16777216 OUTPUT_DIR=../outputs/eval/qwen3-vl-8b_smoke \
  sbatch --time=00:30:00 scripts_slurm/eval_cogbench.sbatch
```
Check `outputs/slurm-<id>.out` for: `nvidia-smi` output, model load, image processor size printed as `{shortest_edge: 65536, longest_edge: 16777216}`, 5 replies that are bare letters, and a `report_lvip_*.md`. Note the seconds per item to size the full run.

### Step 3: Run A, paper protocol (main result)
Same settings as upstream: default resolution, temperature 0.1, rule-based extraction, seed 42.
```bash
MIN_PIXELS=65536 MAX_PIXELS=16777216 OUTPUT_DIR=../outputs/eval/qwen3-vl-8b_A_paper \
  sbatch scripts_slurm/eval_cogbench.sbatch
```
Expected time: roughly 20–60 min for 1000 items with short answers on one H200 (step 2 gives the real figure). The 4 h limit is ample.
**Pass check:** overall within about ±3 points of **35.5**, and each dimension within about ±5 of (31.2 / 34.8 / 31.0 / 45.3 / 40.9).

### Step 4: Run B, greedy decoding (deterministic number)
```bash
TEMPERATURE=0 MIN_PIXELS=65536 MAX_PIXELS=16777216 OUTPUT_DIR=../outputs/eval/qwen3-vl-8b_B_greedy \
  sbatch scripts_slurm/eval_cogbench.sbatch
```
Optional: if A is far from 35.5, also rerun A with the current low-resolution defaults (`MAX_PIXELS=50176`) to measure how much resolution matters.

Run A and Run B are independent, so on Slurm they can be queued at the same time.

### Step 5 (optional): Run C, ARC input fix
Make a small change in `make_chat_input_arc_agi_single_choice()`: after the pattern examples, add `"Test input:"` and the image(s) in `entry["path"]`. Rerun under protocol A and report Mental Simulation both with and without the fix. This changes the benchmark protocol, so keep it out of the paper-comparison table.

### Step 6: Analysis
From `result_lvip_*.json` in each output directory:
- Accuracy per dimension and overall, next to the paper's row and chance.
- Accuracy per `data_source` (RAVEN subtypes, PGM, Bongard-HOI vs RWR+, ARC vs STARE vs KiVA, CVR tasks) to see where the model is at chance.
- Extraction audit: count of replies that are not a bare letter, and any `ERROR:` replies (OOM or bad images).
- Answer-letter distribution compared with the ground-truth distribution, to spot positional bias such as always answering "A".
- If needed, offline LLM re-extraction (problem 5), after a cost check.

Write the results to `CS598_cvh/session_logs/<date>_cogsense_qwen3vl8b_results.md`.

---

## 4. Decisions needed

1. Use the **model-default resolution** for the main run (recommended, matches upstream), or keep the 224² cap that is in the local script now?
2. Run **C** (ARC input fix) now or later?
3. Should the default `MIN_PIXELS`/`MAX_PIXELS` in `run_eval_lvip.sh` be changed back to the model defaults (a one-line edit), instead of passing them as environment variables each time?
