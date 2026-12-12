# 2. Code map

What every folder and script is for, which scripts produce the reported numbers, and how the scripts depend on each other.

## 2.1 Conventions

- **`CS598_ROOT`.** Every script finds data, cache and server files under the repository root, which it reads from the environment variable `CS598_ROOT`. Set it before running anything (`export CS598_ROOT=/path/to/repo`). In the original working tree this was a hard-coded absolute path; replacing that path is the only change made to the scripts for this release.
- **Frozen scripts.** A file named `*_frozen_<date>.py` is the exact code behind a reported number. It was copied from its development script and made read-only *before* its single run on test items. Do not edit frozen files. To change a method, copy the development script, change the copy, and freeze a new file.
- **Development scripts** (`mars_v5.py`, `raven_v5.py`, `raven_v6.py`, …) are the same pipelines with environment-variable switches for variants.
- **Probes** are small experiments on development items only. **Diagnostics** measure something (often with the offline measuring tool) and are never part of a method.
- **Resumable outputs.** A pipeline script appends one JSON line per puzzle to its output file and skips puzzles already in it. To re-run from scratch, write to a new file name.
- **Cache.** Every model call is stored in `version2/cache/` keyed by prompt text, image bytes and sampling settings. Re-running a finished experiment makes no model calls. The cache is not in the repository.
- **Names used in file names and notes.** v1 = theory loop; v3 = eliminate + pairwise duels (the "Judge"); v4m / v4r = first table pipelines for MaRs / RAVEN; v5m = final MaRs-VQA system; v5b = final RAVEN system (tuned reference marks, no code mark); v6 = the two reduced RAVEN variants (untuned marks, no marks); v7 = the generic system (`generic_v7*.py`). **Label clash:** the files `mars_v7_predict_*` and `raven_v7_predict_*` are the predict-then-match variant of the v5m / v5b / v6 systems and have nothing to do with the generic v7.

## 2.2 Top level

| Path | Content |
|---|---|
| `version2/` | agent harness, benchmark files, all experiment scripts, stored outputs |
| `cs598_cvh/` | the team's first code base: data preparation, direct baselines, the proposal's proposer-verifier loop, the offline measuring tool |
| `server/` | address and key of the model server (you create these; see `server/README.md`) |
| `docs/` | documentation; `docs/history/` holds the unedited working notes |

## 2.3 `version2/` — harness

| File | Role |
|---|---|
| `agentic/llm.py` | Client for a vLLM OpenAI-compatible server. A message is a list of `("text", str)` and `("image", path or PIL image)` parts sent as one user message. On-disk call cache. Helpers `yes_from_logprobs` (support of "yes") and `letter_dist` (probabilities of option letters). |
| `agentic/data.py` | Loads benchmark files, assigns puzzle families, builds the CogSense dev-100 split, image tools (`grid_cells` cuts a 3×3 grid image into cells, `strip`, `completed_grid`). |
| `agentic/protocol.py` | Exact copy of the CogSense paper's zero-shot prompt and answer extraction. This is the "benchmark prompt" direct baseline. `tests/check_protocol.py` verifies it against the upstream code. |
| `agentic/agents.py`, `agentic/controller.py` | v1: Proposer / Verifier / Predictor per puzzle family and the propose → verify → predict loop. |
| `agentic/v3.py` | v3: theories eliminate options, a Contraster states the difference between two options, a Judge duels them, round-robin decides. On matrix puzzles only the duels are used. **This is the Judge every later pipeline uses for ties.** |
| `run.py` | Command line for v1 / v3 on any benchmark file. Always also runs the direct baseline. Writes `runs/<name>/records.jsonl` and `runs/<name>/traces/<id>.json`. |
| `score.py` | Scores a run folder; writes `report.md`. |
| `refresh_direct.py` | Recomputes the direct letter distribution from the cache after a parsing fix. |
| `client.sbatch`, `vllm_server.sbatch` | Slurm job scripts for a run and for the model server. |
| `dev100_ids.json` | The CogSense development split. |

## 2.4 `version2/benches/vcog/` — benchmark files

| File | Items | Role |
|---|---|---|
| `mars480.jsonl` | 480 | MaRs-VQA. The scripts split it into 96 development and 384 test items (`dev_clusters()`, seed 0, by source puzzle). |
| `raven140.jsonl` | 140 | RAVEN test sample |
| `raven_devA.jsonl` | 120 | RAVEN development, random pool items |
| `raven_devS.jsonl` | 53 | RAVEN development, single-shape pool items |
| `raven_devC.jsonl` | 247 | RAVEN confirmation set (the rest of the pool) |
| `build_vcog_bench.py` | – | builds `mars480.jsonl` and `raven140.jsonl` from the team manifests |
| `images` | – | a symlink you create to `cs598_cvh/data/processed/images` |

`raven_devA` / `raven_devS` are written by `probes/matrix_2026-12-11/make_dev.py`, `raven_devC` by `probes/improve_2026-12-11/raven_v5_make_devC.py`.

## 2.5 `version2/probes/` — the experiments

### Scripts behind the reported numbers

| Number | Script (folder under `version2/probes/`) | Needs first |
|---|---|---|
| MaRs-VQA 65.9 | `improve_2026-12-11/mars_v5m_frozen_2026-12-11.py test out/<name>.jsonl <server>` | `runs/vcog_mars480_v3` |
| RAVEN 63.6 (tuned marks) | `improve_2026-12-11/raven_v5b_frozen_2026-12-11.py <bench> <v3 run> <out> <server>`; imports `raven_v5_views_frozen_2026-12-11.py` | `runs/vcog_raven140_v3` |
| RAVEN 65.7 (code-mark variant) | same script with `VERIFIER=arith` | same |
| RAVEN 52.9 (untuned marks) | `improve_2026-12-12/raven_v6_frozen_2026-12-12.py …` with `PERC=uniform`; imports the frozen v5b script | same |
| RAVEN 46.4 (no marks) | same script with `PERC=pairs` | same |
| Judge alone 27.6 / 22.9 | `version2/run.py --method v3 --bench benches/vcog/…` | – |
| direct, benchmark prompt | part of every `run.py` run (`records.jsonl`, field `direct`) | – |
| direct, team prompt | `cs598_cvh/src/run.py --method direct` | – |
| options-only | `matrix_2026-12-11/blind_vcog.py mars480|raven140` | – |
| generic system, MaRs-VQA 56.0 / RAVEN 24.3 | `generic_2026-12-12/generic_v7_frozen_2026-12-12.py <bench> <v3 run> <out> <server>` (`SUBSET=test` for MaRs-VQA) | the v3 runs |
| text-only reasoning study (25.4 … 97.2) | `reasoning_2026-12-12/reasoning_text_frozen_2026-12-12.py test out/<name>.jsonl <server>` with `ANS=balanced|original`; `reasoning_text_E_frozen_2026-12-12.py` for the own-table condition | the RAVEN metadata files in `data_raven_hf/` |
| earlier MaRs-VQA 60.4, RAVEN 27.1 | `matrix_2026-12-11/mars_v4m_frozen_2026-12-11.py`, `raven_v4_frozen_2026-12-11.py` | the v3 runs |
| predict-then-match, MaRs-VQA 48.4 | `improve_2026-12-12/mars_v7_predict_2026-12-12.py test out/<name>.jsonl <server>` (a copy of the frozen v5m script with the reasoning step replaced) | `runs/vcog_mars480_v3` |
| predict-then-match, RAVEN 55.7 / 54.3 | `improve_2026-12-12/raven_v7_predict_2026-12-12.py <bench> <v3 run> <out> <server>` with `PERC=calibrated|uniform|pairs`; imports the frozen v5b and v6 scripts | `runs/vcog_raven140_v3` |
| same-budget vote, MaRs-VQA 30.5 | `improve_2026-12-12/vote_control_2026-12-12.py test out/<name>.jsonl <server> 42 0.7` | – |
| proposal's loop on MaRs-VQA test, 35.7 / 35.9 | `cs598_cvh/src/run.py --method full` and `--method full_no_history` with `--ids-file data/processed/mars_test384_ids.json --max-tokens 1536` | – |
| team-prompt direct on the confirmation set, 41.7 | `cs598_cvh/src/run.py --method direct --manifest data/processed/manifest_raven_heldout.jsonl --ids-file <raven_devC ids>` | – |

Scoring scripts: `improve_2026-12-11/mars_v5_report.py`, `improve_2026-12-11/raven_v5_score.py`, `improve_2026-12-11/raven_v5_baselines.py`, `improve_2026-12-12/raven_v6_report.py`, `improve_2026-12-12/score_predict_2026-12-12.py` (predict-then-match against the Verifier systems and both direct prompts, all splits), `improve_2026-12-12/score_controls_2026-12-12.py` (the vote, team direct against benchmark direct, team direct on the confirmation set).

Environment switches of the pipelines (defaults are the frozen settings):

| Script | Switches |
|---|---|
| `mars_v5.py` | `PERC=views|slots|mark|gate|disc` (how sector panels are read), `TALLY=1|0` (support tally or Selector call), `OBJCOL`, `MARGIN` |
| `raven_v5.py`, frozen v5b | `VERIFIER=arith_plain|arith|general|specific`, `SIZE=rings|ref`, `ONLY=<route>`, `LIMIT` |
| `raven_v6.py` | `PERC=uniform|pairs`, `LADDER=T|Th`, `BOOK=count|rank`, `VERIFIER`, `QSIZE=larger|enclose` |
| all | `QWORKERS` (puzzles in flight), `CWORKERS` (calls in flight), `LIMIT` |

### `probes/duel_2026-12-11/` — why v1 loses, and the pairwise-duel idea (CogSense development items)

`duel.py` (pairwise duels between options), `blind.py` (direct with the context removed), `perm.py` (direct with rotated option order), `revote.py`, `sim.py` and the `trace_*.py` scripts (statistics over v1 traces), `score.py`.

### `probes/v3_analysis_2026-12-11/` — analysis of the v3 runs

`heldout_breakdown.py`, `vcog_breakdown.py` (by family and subset), `vcog_shortcut.py` (a no-model answer-set shortcut for comparison), `aggregator_and_agreement.py`, `confident_first_sim.py`, `elim_threshold_sweep.py`.

### `probes/matrix_2026-12-11/` — why matrices fail, and the first table pipelines

| Script | What it answers |
|---|---|
| `blind_vcog.py` | how much direct scores with the grid removed |
| `pair_by_attribute.py` | where the Judge fails, by attribute |
| `comparer_probe.py`, `comparer_variants.py`, `comparer_size_variants.py` | can the model compare two panels (size, shade)? which wording works? |
| `reasoning_ceiling.py` | can the model reason from a perfect text table in one call? |
| `step1_*.py` | does the Judge improve when given comparison sentences? (no) |
| `step2a_reasoning.py`, `step2a2_reasoning_variants.py` | per-attribute reasoning designs on perfect tables |
| `step2b_perception.py`, `step2c_end2end.py`, `step3_perception_v2.py`, `step3_end2end.py` | single-shape RAVEN: comparisons → levels → reasoning |
| `v4b_common.py` | puzzle loading and the pairwise tally |
| `make_dev.py` | the RAVEN development split |
| `mars_v4m*.py`, `raven_v4*.py` | first whole-benchmark pipelines |
| `probe.sbatch` | generic Slurm wrapper: `CMD="<script> <args>" [VAR=…] sbatch --export=ALL probe.sbatch` |

### `probes/improve_2026-12-11/` — the final systems

| Script | Role |
|---|---|
| `mars_v4m_variants.py`, `mars_v5.py`, `mars_site_eval.py`, `mars_v5_report.py` | MaRs-VQA development, a perception check, the paired report |
| `mars_v5m_frozen_2026-12-11.py` | **final MaRs-VQA system** |
| `truth_sizes.py`, `ruler_probe.py`, `circle_ring_probe.py`, `ruler_end2end.py`, `ruler_single.py` | reading size and shade against drawn marks on single-shape puzzles |
| `whole_grid_probe.py` | can the model number all panels itself from one image? (no) |
| `raven_v5_views.py`, `raven_v5.py` | RAVEN crops and marks; the development pipeline |
| `raven_v5_calib.py`, `raven_v5_check.py`, `raven_v5_size_diag.py`, `raven_v5_refshape_probe.py`, `raven_v5_verifier_probe.py`, `raven_v5_describe_dump.py` | diagnostics and probes during RAVEN development |
| `raven_v5_frozen_2026-12-11.py` | first frozen RAVEN system (with the code mark) |
| `raven_v5b_frozen_2026-12-11.py` | **final RAVEN system** (no code mark) |
| `raven_v5_score.py`, `raven_v5_baselines.py` | scoring by layout; comparison with team direct and options-only |

### `probes/improve_2026-12-12/` — the two reduced RAVEN variants, predict-then-match, and the vote control

`raven_v6.py`, `raven_v6_frozen_2026-12-12.py`, `raven_v6_check.py` (order agreement with measured values), `raven_v6_report.py`, `pairs_tally_explore.py`.

Added in the afternoon of 2026-12-12 (each frozen before its test run; the date in the file name marks that):

| Script | Role |
|---|---|
| `mars_v7_predict_2026-12-12.py` | MaRs-VQA predict-then-match: the frozen v5m script with one change, a `predict()` call per column in place of the Verifier calls, followed by the v4m Selector call |
| `raven_v7_predict_2026-12-12.py` | RAVEN predict-then-match: tables from the frozen v5b (`PERC=calibrated`) or v6 (`uniform`, `pairs`) code, a Predictor per column, the v5b Selector and Judge |
| `vote_control_2026-12-12.py` | majority vote over `N` sampled team-prompt direct answers (MaRs-VQA; builds the prompt with the team code so it is identical to the `direct` method) |
| `score_predict_2026-12-12.py`, `score_controls_2026-12-12.py` | scoring from the stored outputs, no model needed |

### `probes/generic_2026-12-12/` — one system for both benchmarks

`generic_v7.py` (development; switches `LEVELS=words|numbers`, `RULE=basic|arith`, `CALC=0|1`, `SUBSET=dev|test` for MaRs-VQA), `generic_v7_frozen_2026-12-12.py`, `generic_report.py <mars_test|raven140|devC> <out.jsonl>`. One Describer prompt, one Verifier prompt, the support tally, the Judge for ties; nothing branches on the benchmark.

### `probes/reasoning_2026-12-12/` — reasoning on true attribute tables (text only)

| Script | Role |
|---|---|
| `raven_meta.py` | reads the RAVEN generator metadata (type, size, colour, place of every shape; the rule of every attribute) from `data_raven_hf/<layout>_test.parquet` |
| `reasoning_text.py`, `reasoning_text_frozen_2026-12-12.py` | writes each puzzle as text, optionally rebuilds a shortcut-free answer set (`ANS=balanced`), and runs conditions A0, A, Acot, D, C, C0, B (`CONDS=`); `dev` = puzzles 0–19 per layout, `test` = the next `NPER` (150) |
| `reasoning_text_E.py`, `reasoning_text_E_frozen_2026-12-12.py` | condition E: the model names the attributes and builds its own table (`NAMER=puzzle|panel`, `EXTRACT=panel|bulk`) |
| `reasoning_report.py test|dev [balanced|original]` | all conditions side by side, by layout, paired tests, accuracy by rule type |

### Stored outputs

- `probes/*/out/`: one JSON line per puzzle for every probe and pipeline run. Fields of a pipeline record: `gold`, `answer`, `route` or `layout`, `table` (the full attribute table), `pred` and `support` (per column), `tied`, `selector`, the Describer's lines. The v6 files also keep the raw supports of every ring, grey or pair.
- `runs/<name>/`: `records.jsonl` (direct and agent answers per item), `report.md`, `traces/` (per-item traces; kept for the VCog runs and `full_v3` because later scripts read the Judge's duel supports from them).

## 2.6 `cs598_cvh/` — the team's first code base

| Path | Role |
|---|---|
| `data_prep/build_manifest.py` | turns the raw VCog-Bench download into answer-free images and manifests (672 px grids, 224 px cells and options, seeded option shuffle, the fixed RAVEN-140 sample) |
| `data_prep/build_manifest_cogsense.py` | the same for the 276 matrix items of CogSense-Bench |
| `data_prep/inspect_data.py` | audit of the raw download |
| `data/processed/` | `manifest_*.jsonl` (what model code may read), `key.jsonl` (gold answers, option descriptions; scoring only), `splits.json` |
| `src/prompts.py`, `src/baselines.py` | `direct` (the "team prompt"), `cot`, `vote` |
| `src/pipeline.py` | the proposal's loop: propose → verify in a fresh context → select → final check; `control` runs the same steps in one conversation |
| `src/imgcheck.py` | `full_v2img`, a later image-only variant of that loop |
| `src/run.py`, `eval/score.py`, `eval/score_v2img.py` | runner and scorers |
| `symbolic/perceive.py`, `symbolic/solver.py` | **offline measuring tool and rule solver. Diagnostic only**: used to get ground-truth sizes and shades of development panels, never inside a method |
| `runs/` | configs, scores and predictions of the team-code runs, including `vcog_mars384_loop_t1536/` (the proposal's loop on the MaRs-VQA test items) and `vcog_ravendevC_direct/` (team-prompt direct on the confirmation set) |
| `tests/` | unit tests of the team code |

## 2.7 Which script reads which stored file

| Script | Reads |
|---|---|
| frozen MaRs and RAVEN pipelines | `runs/vcog_*_v3/traces/<id>.json` (Judge duels), `runs/vcog_*_v3/records.jsonl` (direct and v3 answers for the report line) |
| `mars_v5*.py` | `cs598_cvh/data/processed/key.jsonl` (gold, source puzzle, distractor type) |
| `raven_v5_baselines.py`, `raven_v6_report.py` | `cs598_cvh/runs/vcog_raven140_direct/preds_direct.jsonl`, `matrix_2026-12-11/out/blind_raven140.json` |
| `raven_v5_check.py`, `raven_v6_check.py` | `improve_2026-12-11/out/raven_v5_truth_dev.json` (measured values, from `raven_v5_calib.py`) |
| `score_predict_2026-12-12.py`, `score_controls_2026-12-12.py` | their own outputs in `improve_2026-12-12/out/`, the Verifier outputs (`mars_v5m_test.jsonl`, `raven_v5b_*.jsonl`, `uniform_*.jsonl`, `pairs_devC.jsonl`), `runs/vcog_*_v3/records.jsonl`, `cs598_cvh/runs/vcog_*_direct/preds_direct.jsonl`, `cs598_cvh/data/processed/key.jsonl` |
| `vote_control_2026-12-12.py` | `cs598_cvh/src/` (prompt and parsing), `cs598_cvh/data/processed/manifest_mars.jsonl`, `key.jsonl` |
| `ruler_*.py`, `whole_grid_probe.py` | `improve_2026-12-11/out/truth_cogsense_single.json`, `runs/full_v3`, `matrix_2026-12-11/out/step3*_cogsense*.json*` |
