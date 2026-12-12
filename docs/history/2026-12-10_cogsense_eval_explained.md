# How the CogSense-Bench evaluation works

Date: 2026-12-10
Sources: the repo code (`cogsense/Code/evaluation/eval_lvip.py`, `qwen-vl-finetune/`) and the paper's LaTeX source (arXiv 2602.01541). Paper sections cited: §5 *Baselines and Metrics*, §4.4 *Bayesian Posterior over Latent Rationales*, App. *Rationale Sampling Strategies* (Table "Sample Strategies"), App. *Data Pipeline* (Figure "Reasoning Chain Generation Prompts").

Links below are relative to this folder.

---

## 1. Short answers

| Question | Answer |
|---|---|
| Is it zero-shot? | **Yes.** No solved example questions are in the prompt, and the base model is not fine-tuned. Each question has its own context images (Bongard example sets, ARC before/after pairs), but these are part of the question, not few-shot demonstrations. |
| Is there a few-shot prompt? | **No.** Neither the paper nor the code has one. |
| Is it one round? | **Yes, for the reported number.** One user message carries all images. The model generates one reply, and one letter is extracted from it. |
| What is "multi-round" in the paper? | It is **multi-sample** inference, not a multi-turn chat: the same prompt is sampled *n = 8* times and one answer is chosen (§4). Three strategies are reported: **SC-Majority**, **SC-Reranking** and the paper's own **MAP selection**. |
| Does multi-sample inference have its own prompt? | **No.** The paper describes no separate prompt; the 8 samples use the same evaluation prompt. |
| Is multi-sample inference in the repo? | **No.** The eval script decodes once per question. The only sampling code is in RL training (`gfn_trainer.py`). |
| Which decoding does the paper's baseline use? | **Greedy.** In the paper's sampling table, the 35.5 row is labelled "Qwen3-VL-8B (Base), Greedy Decoding". Our matching run is **Run B (greedy) = 36.6**. |

---

## 2. The pipeline, step by step

All references are to [`eval_lvip.py`](../Cognition-MLLM/cogsense/Code/evaluation/eval_lvip.py).

1. **Load the data** (L672–684). The script reads `CogSense-Bench.jsonl` (1000 questions); image paths in it are relative to the jsonl's folder. The data is shuffled with seed 42 (L689). This only changes the order; each question is scored independently.
2. **Load the model** (L483–516). `CogSenseForConditionalGeneration` is a subclass of `Qwen3VLForConditionalGeneration`; with the stock Qwen config the LVIP head is `None`, so the model is plain Qwen3-VL. It runs in bf16 with sdpa attention, and the image processor resolution is set from `--min_pixels/--max_pixels`.
3. **Build the prompt** with `make_chat_input()` (L456). It picks one of two templates (section 3):
   - The entry has a `pattern` field (111 ARC items) → `make_chat_input_arc_agi_single_choice()` (L249).
   - Otherwise (889 items) → `make_chat_input_multiple_choice()` (L364).
4. **Convert to the Qwen chat format** in `call_model()` (L519–582). Qwen3-VL has no separate system turn here, so the system prompt is **prepended to the user message** as text. Images are decoded to PIL images and inserted in order, between the text pieces.
5. **Generate** (L585–602): `processor.apply_chat_template(...)` then `model.generate(max_new_tokens=4096)`.
   - `--temperature 0` → greedy. This is the paper's protocol, our Run B.
   - Default `0.1` → sampling with the model's own `top_k=20, top_p=0.8`. This is the upstream script's default, our Run A.
6. **Extract the answer** with `extract_answer()` (L171), in priority order: last `<answer>X</answer>` tag → phrases such as "final answer is X" or `\boxed{X}` → a leading letter → the last standalone valid letter. `--use_llm_extraction` instead asks GPT-4o-mini to pull out the letter. In our runs every reply was a bare letter or an `<answer>` tag, so the choice does not matter.
7. **Score** (L226 `verify_answer`): exact match with the letter in `solution`. The script reports accuracy per category and overall (L787). Overall = correct / 1000, i.e. **weighted by item count**, as the paper states ("Avg. denotes the overall accuracy over all 1,000 test items").
8. **Outputs**: `result_lvip_<time>.json` (one record per question: reply, extracted letter, correct or not) and `report_lvip_<time>.md`.

There are no in-context examples, no retries, and no second turn.

---

## 3. The exact evaluation prompts

There is **one system prompt** and **two user templates**. Fully rendered examples for 8 question types are in [`cogsense_eval_prompts_rendered.txt`](cogsense_eval_prompts_rendered.txt), produced with the repo's own code by [`render_prompts.py`](render_prompts.py).

**System prompt** (L27), prepended to every question:
```
You are a visual reasoning assistant. Analyze the pattern in the given examples and select the
correct answer from the provided options. You MUST output the final answer first.
```

**Template 1: multiple choice** (L364–453), used for Bongard, RAVEN, PGM, MaRs, CVR, STARE and KiVA (889 items):
```
<system prompt>

<problem text>

Question image(s):
[Question image 1:]<img> [Question image 2:]<img> ...      (labels only when there are 2+ images)

Choices:
A:<img>
B:<img>
...

Please respond with ONLY the letter of your answer (e.g., 'A', 'B', 'C', etc.).
```

**Template 2: ARC-AGI** (L249–361), used for the 111 Mental Simulation items that have `pattern`:
```
<system prompt>

Based on the pattern, what should the output look like?

Pattern examples (3 before-after pairs):
Example 1 - Before:<img>After:<img>
...
Answer choices:
A:<img>  B:<img>  C:<img>  D:<img>

Please select the correct answer from options A/B/C/D.
Provide your answer in the format: <answer>X</answer> where X is the option letter.
```

The `problem` text comes from the jsonl. There are 6 distinct kinds:

| Problem text | Items |
|---|---|
| "Select the image that belongs to the same category as the images in the question set." (Bongard) | 481 |
| "Based on the pattern shown in the question image, which choice completes the pattern?" (RAVEN/PGM) | 263 |
| "Based on the pattern, what should the output look like?" (ARC) | 111 |
| "Find the odd one out." (CVR) | 93 |
| KiVA, MaRs | 13 + 13 |
| STARE: free text containing literal `<image>` placeholders | 26 |

### What the prompts mean for the base model

- Both the system prompt ("output the final answer first") and the user prompt ("ONLY the letter") ask for a **direct answer with no reasoning**. So base Qwen3-VL-8B is evaluated as zero-shot, direct-answer, with no chain of thought. That is why its replies are a single letter.
- CogSense-8B and the SFT baselines get the **same prompt**. They were trained to output reasoning and then `So, the final answer is: <answer>X</answer>`, so they reason anyway. The paper's "w/o CoT" ablation (CogSense 73.8 → 70.5) forces a direct answer.

### Quirks that are part of the protocol (keep them for comparison)

1. **ARC items: the test input is never shown.** Each ARC item has `path = <id>/question/question.png` (the grid the rule should be applied to). Template 2 never uses it: the model sees the examples and the options only. Training data is built with this same prompt code ([`build_cogsense_data.py`](../Cognition-MLLM/cogsense/Code/qwen-vl-finetune/tools/build_cogsense_data.py) imports `eval_lvip.make_chat_input` and says the training prompt is "token-identical to the evaluation prompt"). CogSense-8B was therefore trained and evaluated this way, and **the paper's protocol is the code as it is**. The earlier "fix the ARC prompt" idea would change the benchmark, so it is dropped. Note that the teacher prompt in the paper's appendix *does* list "Question image: <new_input_image>" for ARC, so the paper text and the code disagree here. The code is what produced the numbers.
2. **19 STARE items have no instruction.** Their problem text is just `<image> <image> <image>` (literal text, not real image tokens). 7 more STARE items mix instruction text with literal `<image>` markers.
3. **MaRs-VQA answers are all A** (options never shuffled), and other sources have uneven answer positions. Position bias in the model therefore affects the score. This is part of the benchmark, so shuffling is *not* used.
4. The paper does not state the image resolution. We use the model defaults (the upstream script set none).

---

## 4. The prompt shown in the paper's appendix is not the evaluation prompt

The appendix figure *"Reasoning Chain Generation Prompts for CogSense-Bench"* is the **Stage I teacher prompt**. GPT-5 receives it to write reasoning chains for the **training** data. It asks for JSON output `{"reasoning": 3–12 steps, "final_answer": ...}`, followed by a task-specific instruction:

| Category | Teacher instruction (summary) |
|---|---|
| Crystallized and Visuospatial (Bongard) | "Given a set of images that share a common pattern … select the image that belongs to the same category." |
| Fluid (RAVEN/PGM/MaRs) | "An image with eight subimages and a blank space … predict which option completes the sequence." |
| ARC-AGI | "Pairs of input-output images … the output is obtained by colouring the grid according to a pattern … given a new input image and options, predict which image applies the same pattern." |
| KiVA | "Input-output pairs or transform patterns … given a new input and options, predict the right option." |
| STARE | "Some images and a blank space … predict which option completes the sequence." |
| Visual Routines | "One image differs from the rest. Find the odd one out." |

Chains whose answer is wrong are discarded, and the rest are used for SFT. These instructions are richer than the evaluation prompt, and they are a natural starting point for a CoT-prompt baseline (section 6).

---

## 5. Multi-sample ("multi-round") inference in the paper

From §4.4 and the appendix *Ablation Study on Rationale Sampling Strategies*. All multi-sample variants use the same budget, n = 8.

| Strategy | What it does | Qwen3-VL-8B base |
|---|---|---|
| **Greedy decoding** | One deterministic decode. This is the main-table number. | 31.2 / 34.8 / 31.0 / 45.3 / 40.9 → **35.5** |
| **SC-Majority** | Sample 8 rationales and answers; majority vote with equal weights (Self-Consistency, Wang et al. 2022). | 31.9 / 35.3 / 31.9 / 46.0 / 41.9 → **36.2** |
| **SC-Reranking** | Sample 8, score each with the frozen scorer, keep the top answer. | 32.2 / 35.9 / 31.9 / 46.7 / 41.9 → **36.6** |
| **Ours (MAP)** | Sample n rationales Z_i, decode y_i, score `S_i = log q_θ0(y_i \| X, Z_i) / (\|Z_i\| + \|y_i\|)`, output the argmax. Reported only for CogSense-8B (73.8). | — |

The **frozen scorer q_θ0** is "a fixed copy of the supervised model", i.e. the SFT model. In code it is the same network with its LoRA adapters disabled (`gfn_trainer.py` docstring). The score is the model's own log-likelihood of the answer given the question and the rationale, normalised by length.

**Details the paper leaves out** (decide these before we reproduce the rows):
- The sampling temperature. The paper only says "the same decoding temperature" for all strategies.
- Which scorer was used for the *base-model* rerank row. No SFT model exists for the base row, so it was presumably either the base model scoring itself or the SFT scorer.
- Whether the base model produced rationales at all. With the "ONLY the letter" prompt there is no rationale, so 8 samples are just 8 letters. That would explain the small gain (+0.7).

To reproduce them, `eval_lvip.py` would need an `--n_samples 8` mode (sampling with `num_return_sequences=8`, all 8 replies stored, then majority vote or log-prob rerank). That is roughly 8× the compute, about 70 min on one H200. Nothing is implemented yet.

---

## 6. Our numbers against the paper, and where to improve

| Run | Protocol | Overall |
|---|---|---|
| Paper, base, greedy | — | 35.5 |
| **Run B (ours), greedy** | matches the paper | **36.6** (+1.1) |
| Run A (ours), temperature 0.1 sampling | upstream default | 36.9 |

The remaining +1.1 is within noise from the software stack (transformers 5.0, sdpa vs flash-attn, bf16 kernels) and the unstated resolution. The main-table baseline is reproduced.

**Where a training-free method could help** (to discuss; the benchmark prompt stays fixed for the baseline, and any change is reported as *our method*):
- **Let the model reason.** The evaluation prompt forbids reasoning ("ONLY the letter", "final answer first"). Directions: a CoT variant (for example, the teacher instructions from section 4), the paper's own multi-sample strategies on top of CoT, and structured per-option comparison.
- **Weak spots to target:**
  - PGM (13.8, at chance) and RAVEN center_single (27.6).
  - Bongard-RWR+ (29.6) and Bongard-LOGO (31.9).
  - Position bias: the model rarely answers A on 4-option questions.
- **Fair comparison:** every variant is measured on the same 1000 items, with the greedy baseline 36.6 (ours) and 35.5 (paper) as references. Each item is shown with exactly the same images.
