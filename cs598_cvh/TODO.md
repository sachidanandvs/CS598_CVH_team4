# TODO

Status as of 2026-12-10: all code is written and tested against a fake model (30 tests pass).
Nothing has been run against a real model, so the prompts are untested first drafts.

## Needed before anything can run

- [ ] **Model access.** Either:
  - self-host Qwen2.5-VL-7B-Instruct behind an OpenAI-compatible endpoint (vLLM), context window ≥ 32k tokens, image-pixel settings fixed for the whole study; or
  - OpenRouter. `qwen/qwen3-vl-8b-instruct` is listed ($0.25 / $0.75 per million input / output tokens, checked 2026-12-10).
    The Qwen2.5-VL-7B page returned a 404, so it may not be offered there. Using Qwen3-VL-8B as the backbone would be a change from the proposal.
    Estimated cost of the whole study at that price: about $55 (range $20–100); the single-conversation control is about three quarters of it.
- [ ] **Practice puzzles for prompt tuning.** Suggested: I-RAVEN generator output plus a few hand-made MaRs-style items.
  Must not be any MaRs-VQA item or the 420 held-out RAVEN items.
- [ ] **Difficulty labels** (only if the by-difficulty table is wanted). Not in the release.
  Ask the authors, or label the 80 source puzzles with the paper's five-level definition, then fill `difficulty` in `key.jsonl`.
- [ ] **Fix the GPT-5 subset item list** (optional model) before any results exist.

## Runs, in order

- [ ] **Sanity check:** `direct` and `cot` on about 50 practice items.
  If both are near 25%, decide on a stronger backbone before continuing. Use the call log to replace the token estimates.
- [ ] **Prompt development** on the practice set. Watch parse errors, verdict mix and fallback rates in `eval/score.py` output.
- [ ] **Team review of design choices** before the freeze (see below).
- [ ] **Freeze:** commit, tag, record the prompt hash.
- [ ] **MaRs-VQA (480):** `direct`, `cot`, `full`, `control`, then `vote` (vote needs `full` first).
- [ ] **RAVEN-140:** same methods, same prompts, separate run directory.
- [ ] **Ablations** on `data/processed/ablation_ids.json`: `full_verifier_rationale`, `full_no_history`.
- [ ] **Qwen3-VL-8B `direct`** on MaRs-VQA.
- [ ] **GPT-5-family subset** (optional); record the exact model version.

Commands are in the README under "Running".

## After the runs

- [ ] `eval/score.py <run> --audit 30` for tables and the audit sample.
- [ ] **Manual audit (Chen, Bo):** label up to 30 disagreements independently as missed visual detail, wrong rule verdict, or rule-to-option mismatch.
  Record initial labels and agreement before reconciling.
- [ ] **Write-up:** results, corrected vs overturned analysis, limitations.
- [ ] **Optional extension:** compare proposed rules with I-RAVEN rule annotations (nothing built yet).

## Design choices to review before the freeze

These were made during implementation where the proposal was silent.

- [ ] **Chen (verifier):** the verifier gets the grid plus the eight cell crops, not the grid alone.
- [ ] **Chen (final check):** on a contradiction, the rule stops counting toward that option and a new round starts; the rule itself stays accepted.
- [ ] **Sachidanand (proposer / tracker):** a repeated rule is logged as reappearing and not re-verified.
- [ ] **Sachidanand (memory ablation):** "no rule history" means the proposer is not told what was examined and selection uses only the current round's rules.
- [ ] **Sachidanand (ties):** the selector's stated pick is used if it is among the tied options; otherwise one extra call shows only the tied options.
- [ ] **Tarik (baselines):** the chain-of-thought prompt is written from the description in Cao et al. Sec. 5.1, because the authors' prompt is not published. Not a strict replication.
- [ ] **Tarik (decoding):** temperature 0 everywhere except the vote (0.7); 768-token output cap per call.
- [ ] **Bo (evaluation):** bootstrap resamples the 80 MaRs source puzzles; RAVEN-140 is a plain seeded sample because the release has no configuration labels.

## Housekeeping

- [ ] Initial git commit (repo is initialised, nothing committed).
- [ ] Share the repo with the team; data is gitignored and rebuilt with the README setup commands.
