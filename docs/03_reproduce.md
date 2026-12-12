# 3. Reproducing the experiments

Three levels, from cheapest to full:

| Level | Needs | Gives |
|---|---|---|
| A. Re-score | Python only | every reported table, from the stored per-puzzle outputs |
| B. Inspect | Python + the benchmark images | look at any puzzle, view or table the system produced |
| C. Re-run | one GPU with the model served by vLLM | fresh runs of every pipeline |

## 3.1 Setup common to all levels

```
git clone <this repository> && cd <repository>
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp env.sh.example env.sh        # edit CS598_ROOT (absolute path of the repository), then:
source env.sh
```

Every script reads `CS598_ROOT`. If it is not set, scripts stop with `KeyError: 'CS598_ROOT'`.

## 3.2 Level A: re-score from stored outputs

```
# MaRs-VQA, final system vs earlier version, direct and team direct (384 test items)
python version2/probes/improve_2026-12-11/mars_v5_report.py \
       version2/probes/improve_2026-12-11/out/mars_v5m_test.jsonl \
       version2/probes/matrix_2026-12-11/out/mars_v4m_test_order_0.jsonl

# RAVEN-140: tuned marks, untuned marks, no marks, by layout, with paired tests
python version2/probes/improve_2026-12-12/raven_v6_report.py test140
python version2/probes/improve_2026-12-12/raven_v6_report.py devC          # the 247-item confirmation set

# RAVEN-140, tuned marks: against team direct and options-only; the code-mark variant
cd version2/probes/improve_2026-12-11
python raven_v5_baselines.py out/raven_v5b_test140.jsonl
python raven_v5_baselines.py out/raven_v5mark_test140.jsonl
python raven_v5_score.py "RAVEN-140" out/raven_v5b_test140.jsonl:runs/vcog_raven140_v3:../matrix_2026-12-11/out/raven_v4_test140.jsonl

# perception quality on development puzzles (order agreement with measured values)
cd ../improve_2026-12-12
python raven_v6_check.py "tuned"   ../improve_2026-12-11/out/raven_v5_devA_plain.jsonl ../improve_2026-12-11/out/raven_v5_devS_plain.jsonl
python raven_v6_check.py "untuned" out/uniT_devA.jsonl out/uniT_devS.jsonl
python raven_v6_check.py "none"    out/pairs_devA.jsonl out/pairs_devS.jsonl

# one generic system for both benchmarks
cd ../generic_2026-12-12
python generic_report.py mars_test out/generic_mars_test.jsonl
python generic_report.py raven140  out/generic_test140.jsonl
python generic_report.py devC      out/generic_devC.jsonl

# reasoning on true attribute tables (text only): every condition, both answer sets
cd ../reasoning_2026-12-12 && python reasoning_report.py test

# Judge alone and direct on any stored run
cd $CS598_ROOT/version2 && python score.py runs/vcog_raven140_v3

# predict-then-match against the Verifier systems and both direct prompts (MaRs-VQA test, RAVEN-140, confirmation set)
python $CS598_ROOT/version2/probes/improve_2026-12-12/score_predict_2026-12-12.py
# same-budget vote, team direct against benchmark direct, team direct on the confirmation set
python $CS598_ROOT/version2/probes/improve_2026-12-12/score_controls_2026-12-12.py
```

Expected headline numbers: MaRs-VQA 65.9 (direct 25.5); RAVEN-140 63.6 / 52.9 / 46.4 (direct 42.9, team direct 51.4); generic system 56.0 and 24.3; text-only study on balanced answer sets 25.4 in one call against 83.7 / 88.1 / 97.2 step by step; predict-then-match 48.4 on MaRs-VQA and 55.7 / 54.3 on RAVEN-140 (tuned / untuned marks); vote 30.5. All tables are in `05_results.md`.

## 3.3 Level B: get the data

### VCog-Bench (MaRs-VQA and RAVEN)

```
cd $CS598_ROOT/cs598_cvh
python -c "from huggingface_hub import snapshot_download; snapshot_download('IrohXu/VCog-Bench', repo_type='dataset', local_dir='data/raw/vcog_bench', allow_patterns=['marsvqa/*','raven/*'])"
python data_prep/inspect_data.py        # optional audit
python data_prep/build_manifest.py      # writes data/processed/images/ and the manifests (seed 598)
python -m pytest tests -q               # optional
ln -s ../../../cs598_cvh/data/processed/images $CS598_ROOT/version2/benches/vcog/images
```

`build_manifest.py` is deterministic, so it recreates the same opaque item ids, the same shuffled option order and the same RAVEN-140 sample as the manifests stored in this repository. After building, `git diff cs598_cvh/data/processed` should be empty; if it is not, the stored split files and your images disagree, and the stored outputs cannot be compared item by item with new runs.

The benchmark files in `version2/benches/vcog/` are already in the repository. To rebuild them:

```
cd $CS598_ROOT/version2
python benches/vcog/build_vcog_bench.py                       # mars480.jsonl, raven140.jsonl
python probes/matrix_2026-12-11/make_dev.py                   # raven_devA.jsonl
python probes/improve_2026-12-11/raven_v5_make_devC.py        # raven_devC.jsonl
```

`raven_devS.jsonl` (53 single-shape pool items) has no standalone builder; use the stored file.

### CogSense-Bench (only for the earlier designs and the 58 development puzzles with measured values)

```
cd $CS598_ROOT
git clone https://github.com/PediaMedAI/Cognition-MLLM
# download the benchmark (Hugging Face dataset PediaMedAI/CogSense-Bench) into
#   Cognition-MLLM/cogsense/Code/data/CogSense-Bench/      (CogSense-Bench.jsonl and its image folders)
cd cs598_cvh && python data_prep/build_manifest_cogsense.py --bench ../Cognition-MLLM/cogsense/Code/data/CogSense-Bench
```

### RAVEN with generator metadata (only for the text-only reasoning study)

```
mkdir -p $CS598_ROOT/data_raven_hf && cd $CS598_ROOT/data_raven_hf
for c in center_single distribute_four distribute_nine left_center_single_right_center_single up_center_single_down_center_single \
         in_center_single_out_center_single in_distribute_four_out_center_single; do
  curl -L -o ${c}_test.parquet https://huggingface.co/datasets/HuggingFaceM4/RAVEN/resolve/main/$c/test-00000-of-00001.parquet
done
```

About 410 MB. Only the metadata column is read; the images inside the files are not used.

## 3.4 Level C: serve the model

Use a separate environment with `vllm==0.11.2`. Start a server as described in `server/README.md`. You need:

- `server/endpoint_<NAME>` containing `host:port`
- `server/api_key` containing the key

`<NAME>` is whatever you like; you pass it as the last argument of the probe scripts. With two GPUs, start two servers with two names and run two experiments at once; the on-disk cache is shared and safe to share.

With Slurm: edit the `#SBATCH --account` and `--partition` lines of `version2/vllm_server.sbatch`, then `NAME=gpu1 sbatch --export=ALL version2/vllm_server.sbatch`.

## 3.5 Level C: run order

Later steps read the outputs of earlier ones.

**Step 1. Direct baseline and Judge (v3) on each benchmark file.** One `run.py` call produces both.

```
cd $CS598_ROOT/version2
export VLLM_API_KEY=$(cat ../server/api_key); EP=$(cat ../server/endpoint_<NAME>)
for b in mars480 raven140 raven_devA raven_devS raven_devC; do
  n=${b/raven_dev/ravendev}                       # run folders are named vcog_ravendevA_v3 etc.
  python run.py --run runs/vcog_${n}_v3 --subset all --method v3 --bench benches/vcog/$b.jsonl \
         --base-url http://$EP/v1 --qworkers 8 --cworkers 32
  python score.py runs/vcog_${n}_v3
done
```

These run folders already exist in the repository with their traces; `run.py` resumes and skips finished items. Use a new `--run` name for a fresh run.

**Step 2. Team-prompt direct and options-only direct.**

```
cd $CS598_ROOT/cs598_cvh
python src/run.py --method direct --manifest data/processed/manifest_raven140.jsonl --run runs/vcog_raven140_direct \
       --base-url http://$EP/v1 --model Qwen/Qwen3-VL-8B-Instruct
python src/run.py --method direct --manifest data/processed/manifest_mars.jsonl --run runs/vcog_mars480_direct \
       --base-url http://$EP/v1 --model Qwen/Qwen3-VL-8B-Instruct
cd $CS598_ROOT/version2/probes/matrix_2026-12-11 && python blind_vcog.py raven140 && python blind_vcog.py mars480
```

**Step 3. The frozen pipelines.** Benchmark and run paths are relative to `version2/`; the output path is relative to where you run the script. Choose a new output name, because existing output files are resumed, not overwritten.

```
cd $CS598_ROOT/version2/probes/improve_2026-12-11
# MaRs-VQA (test = the 384 held-out items; "dev" = the 96 development items)
QWORKERS=6 CWORKERS=32 python mars_v5m_frozen_2026-12-11.py test out/rerun_mars_test.jsonl <NAME>
# RAVEN, tuned marks (the reported system); VERIFIER=arith gives the code-mark variant
QWORKERS=6 CWORKERS=48 python raven_v5b_frozen_2026-12-11.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 out/rerun_v5b_test140.jsonl <NAME>

cd ../improve_2026-12-12
PERC=uniform python raven_v6_frozen_2026-12-12.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 out/rerun_uniform_test140.jsonl <NAME>
PERC=pairs   python raven_v6_frozen_2026-12-12.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 out/rerun_pairs_test140.jsonl <NAME>
```

For the confirmation set, replace `raven140` by `raven_devC` and `vcog_raven140_v3` by `vcog_ravendevC_v3`. Each script prints a summary by layout when it finishes.

With Slurm, the same commands go through the wrapper (it changes into `probes/matrix_2026-12-11/`, so script paths are relative to that folder):

```
cd $CS598_ROOT/version2
CMD="../improve_2026-12-12/raven_v6_frozen_2026-12-12.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 ../improve_2026-12-12/out/rerun_uniform_test140.jsonl <NAME>" \
  PERC=uniform sbatch --export=ALL probes/matrix_2026-12-11/probe.sbatch
```

**Step 3b. The generic system** (same script for every benchmark file):

```
cd $CS598_ROOT/version2/probes/generic_2026-12-12
SUBSET=test python generic_v7_frozen_2026-12-12.py benches/vcog/mars480.jsonl  runs/vcog_mars480_v3  out/rerun_generic_mars_test.jsonl <NAME>
python generic_v7_frozen_2026-12-12.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 out/rerun_generic_test140.jsonl   <NAME>
```

**Step 3c. The text-only reasoning study** (no images, no v3 run needed; about 5 minutes per 1,000 puzzles without the free-reasoning condition, about 50 with it):

```
cd $CS598_ROOT/version2/probes/reasoning_2026-12-12
ANS=balanced python reasoning_text_frozen_2026-12-12.py   test out/rerun_balanced.jsonl  <NAME>      # CONDS=A,A0,D,C0,C,B skips the long free-reasoning condition
ANS=balanced python reasoning_text_E_frozen_2026-12-12.py test out/rerunE_balanced.jsonl <NAME>
```

`reasoning_report.py` reads `out/test_<ans>.jsonl` and `out/testE_<ans>.jsonl`; copy or rename your files to score them.

**Step 3d. Predict-then-match, the vote control, and the proposal's loop on MaRs-VQA** (added 2026-12-12; with the cache of step 3 present, the predict-then-match runs make only the Predictor and Selector calls, but re-reading the cached perception calls still takes 5 to 30 minutes per run):

```
cd $CS598_ROOT/version2/probes/improve_2026-12-12
QWORKERS=6 CWORKERS=32 python mars_v7_predict_2026-12-12.py test out/rerun_predict_mars_test.jsonl <NAME>
PERC=calibrated python raven_v7_predict_2026-12-12.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 out/rerun_predict_cal_test140.jsonl <NAME>
PERC=uniform    python raven_v7_predict_2026-12-12.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 out/rerun_predict_uni_test140.jsonl <NAME>
WORKERS=6 python vote_control_2026-12-12.py test out/rerun_vote_t07.jsonl <NAME> 42 0.7      # 384 requests with n = 42; about 2 minutes

cd $CS598_ROOT/cs598_cvh                      # the proposal's loop on the 384 MaRs-VQA test items; about 10 and 25 minutes with 16 workers
for m in full full_no_history; do
  python src/run.py --method $m --manifest data/processed/manifest_mars.jsonl --ids-file data/processed/mars_test384_ids.json \
         --run runs/rerun_mars384_loop --max-tokens 1536 --workers 16 --base-url http://$EP/v1 --model Qwen/Qwen3-VL-8B-Instruct
done
# team-prompt direct on the confirmation set (needs manifest_raven_heldout.jsonl from build_manifest.py)
python src/run.py --method direct --manifest data/processed/manifest_raven_heldout.jsonl --run runs/rerun_ravendevC_direct \
       --ids-file ../version2/probes/improve_2026-12-12/out/raven_devC_ids.json --base-url http://$EP/v1 --model Qwen/Qwen3-VL-8B-Instruct
```

The two scoring scripts of §3.2 read the stored file names; edit the names at the top of each to score your own files.

**Step 4. Score** as in §3.2, pointing the scoring scripts at your output files (`raven_v6_report.py` has the stored file names built in; edit the `runs = {...}` line or copy your files over a copy of the stored ones).

## 3.6 Development measurements

| Measurement | Command (from `version2/probes/…`) |
|---|---|
| measured values of the 58 single-shape puzzles | `improve_2026-12-11/truth_sizes.py` (needs the CogSense images) |
| measured values of the RAVEN development crops | `improve_2026-12-11/raven_v5_calib.py` |
| perfect table, one call vs per-attribute checks | `matrix_2026-12-11/reasoning_ceiling.py`, `improve_2026-12-11/ruler_end2end.py truth` |
| size and shade against drawn marks | `improve_2026-12-11/ruler_probe.py ring|mask|shade out/<name>.jsonl`, `circle_ring_probe.py`, `ruler_end2end.py ruler` |
| model numbers all panels from one image | `improve_2026-12-11/whole_grid_probe.py rank|scale out/<name>.jsonl`, then `ruler_end2end.py ruler` with `SIZE_FILE`, `SIZE_KEY=size_p`, `SHADE_FILE`, `SHADE_KEY=shade_p` |
| RAVEN development variants | `improve_2026-12-12/raven_v6.py` with the switches listed in `02_code_map.md` on `raven_devA.jsonl` and `raven_devS.jsonl` |
| MaRs-VQA development variants | `improve_2026-12-11/mars_v5.py dev out/<name>.jsonl <NAME>` with `PERC`, `TALLY`, … |

## 3.7 What to expect when re-running

- **Small differences are normal.** vLLM's greedy decoding is not bit-identical across runs under concurrent load: re-asking the direct prompt changed 60 of 276 answers at unchanged accuracy. Expect a re-run to differ from the stored numbers by a few puzzles. Compare systems with paired tests on the same run, not across runs.
- **Time on one H100:** MaRs-VQA test 5 minutes; RAVEN-140 tuned marks 11 minutes, untuned marks about 25, no marks about 40; a v3 run on RAVEN-140 about 40 minutes.
- **Re-running a finished experiment with the cache present makes no model calls** but is not instant (about 40 cached calls per second), because image encoding is serialised in `agentic/llm.py`.
- **Concurrency.** `QWORKERS` × calls per puzzle can overload a server. `QWORKERS=6 CWORKERS=32–48` was stable.
- **Login nodes.** Long runs belong in a batch job; a full pipeline run takes more than a few minutes.

## 3.8 Sanity checks that the release was verified with

- All 104 Python files parse.
- The commands in §3.2 reproduce the tables in `05_results.md` from the stored outputs alone.
- The three frozen pipelines, replayed from the call cache through the copies in this repository, give answers identical to the stored runs on a sample of test puzzles.
