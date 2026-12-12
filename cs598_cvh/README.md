# Can an Independent Verifier Improve Visual Matrix Reasoning?

CS598 project. This repo currently holds Phase 0: data preparation and the shared inference wrapper.

## Setup

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt

# download MaRs-VQA and RAVEN from VCog-Bench (CC-BY-NC-3.0, ~100 MB, slow: ~11k small files)
.venv/bin/python -c "from huggingface_hub import snapshot_download; snapshot_download('IrohXu/VCog-Bench', repo_type='dataset', local_dir='data/raw/vcog_bench', allow_patterns=['marsvqa/*','raven/*'])"

.venv/bin/python data_prep/inspect_data.py      # audit of the raw release
.venv/bin/python data_prep/build_manifest.py    # writes data/processed/
.venv/bin/python -m pytest tests -q
```

## What model code may read

Only `data/processed/manifest_*.jsonl` and the image paths inside them. One row per item:

```json
{"id": "mars_3f9c…", "dataset": "mars", "n_options": 4,
 "grid": "images/<id>/grid.png",
 "cells": {"11": "images/<id>/cell_11.png", "…": "…", "32": "…"},
 "options": [{"label": "A", "image": "…/opt_A.png", "completed_grid": "…/full_A.png"}, "…"]}
```

- `grid.png` is 672×672; cells and options are 224×224 (multiples of Qwen-VL's 28 px unit).
- `cells` keys are row/column, 1-based; `33` is the missing cell.
- `completed_grid` is the grid with that option placed in the last cell, for the verifier's final check.
- Option order is shuffled once per item from the seed, so every method sees the same order.

| File | Items | Use |
|---|---|---|
| `manifest_mars.jsonl` | 480 | main evaluation |
| `manifest_raven140.jsonl` | 140 | transfer evaluation (fixed sample, seed 598) |
| `manifest_raven_heldout.jsonl` | 420 | not used; do not tune prompts on these |

`data/processed/key.jsonl` holds gold labels, the shuffle permutation, raw filenames, option text
descriptions and, for MaRs, the source puzzle and variant. Only scoring code reads it.
Raw filenames must never reach a prompt: in MaRs-VQA the correct option is always the file with `T1` in its name.

## Facts about the release (from `inspect_data.py`)

- **MaRs-VQA:** 480 items = 80 MaRs-IB source puzzles × 3 forms × 2 distractor types (`pd`, `md`).
  The two distractor-type variants of a form share the same grid image, so there are 240 distinct grids.
  Bootstrap over the 80 source puzzles (`cluster` in the key).
- **RAVEN:** 560 items, 8 options, greyscale, with grid lines. No configuration label is included.
- **Difficulty level is not in the release.** `difficulty` in the key is empty until it is filled from MaRs-IB item data.

## Inference wrapper

`src/llm.py` wraps any OpenAI-compatible endpoint (vLLM for Qwen). Every method must call the model through it:
it caches by prompt and image content, and logs calls and tokens per item, method and step.

```python
from llm import LLM, user
llm = LLM("http://localhost:8000/v1", "Qwen/Qwen2.5-VL-7B-Instruct", "runs/cache", "runs/calls.jsonl")
text = llm.chat([user("Which option completes the grid?", grid_path, *option_paths)],
                item_id=row["id"], method="direct", step="answer", max_tokens=16)
```

## Methods

| Method | What it does | Calls per item |
|---|---|---|
| `direct` | grid + options, letter only | 1 |
| `cot` | structured chain-of-thought in the `<think>`/`<answer>` format Cao et al. describe | 1 |
| `vote` | majority of N `cot` samples at temperature 0.7, N = the full system's calls on that item | N |
| `full` | propose → verify each rule in a fresh context → predict → match options → final check, up to 3 rounds | ≤ 25 |
| `control` | the same steps, text and images as `full`, appended to one conversation | same as `full` would need |
| `full_verifier_rationale` | ablation: the verifier also reads the proposer's explanation | |
| `full_no_history` | ablation: no rule record across rounds | |

`full` and `control` share one schedule (`src/pipeline.py`); the only difference is whether each step
starts a new conversation or continues the old one. All prompts are in `src/prompts.py`; their hash is
stored with each run, and a run directory refuses to continue under different prompts or settings.

The Cao et al. prompt is not published verbatim, so `cot` is written from the description in Sec. 5.1 of the paper.

## Running

```bash
RUN=runs/qwen25_mars; M=data/processed/manifest_mars.jsonl
URL=http://<server>:8000/v1; MODEL=Qwen/Qwen2.5-VL-7B-Instruct
for m in direct cot full control vote; do   # vote must come after full
  .venv/bin/python src/run.py --method $m --manifest $M --run $RUN --base-url $URL --model $MODEL
done
# ablations on the fixed 60 items (one variant from each of 60 source puzzles)
for m in full_verifier_rationale full_no_history; do
  .venv/bin/python src/run.py --method $m --manifest $M --run $RUN --base-url $URL --model $MODEL \
      --ids-file data/processed/ablation_ids.json
done
.venv/bin/python eval/score.py $RUN --audit 30
```

Runs resume where they stopped. Use a separate run directory for RAVEN (`manifest_raven140.jsonl`) and for each model.
`score.py` prints accuracy, cost per item, pipeline statistics and the paired `full` vs `control` comparison
(corrected and overturned counts, cluster-bootstrap interval, exact McNemar), and writes the audit sample.
