# v3 on the two other benchmarks: VCog-Bench MaRs-VQA and RAVEN-140 (2026-12-11)

Status: **both runs done. v3 ties direct on MaRs-VQA and loses clearly on RAVEN-140. Issues and options are listed in §4–§5; nothing has been changed in the method. Awaiting the user's decision.**

The CogSense results and issue list are in [2026-12-11_v3_results_and_issues.md](2026-12-11_v3_results_and_issues.md).

## 1. What was run

- **Benchmarks** (from the team proposal, `cs598_cvh/CS598 Proposal (1).pdf`): VCog-Bench **MaRs-VQA** (480 questions, 4 options) and **RAVEN** (the proposal's seeded 140-item sample of 560, 8 options). Both are 3×3 matrix puzzles. The user approved these two on 2026-12-11.
- **Method:** v3 exactly as frozen for CogSense (`--method v3`, round 2 off). Every question takes the matrix path: no theories; for each pair of options a Contraster states the difference and a Judge compares row 3 completed both ways, in both orders; round-robin picks the answer.
- **Baselines, same items and option order** (the team's seeded shuffle; gold letters are balanced):
  - *paper-prompt direct*: the CogSense letter-only prompt (version2's B0);
  - *team direct*: the `cs598_cvh` `direct` prompt.
- **Nothing was tuned on these questions**, so all 620 are a clean test.
- **Servers:** MaRs on the team GPU (`h100a`, at `--qworkers 8 --cworkers 32` because it lacks the mm-cache flag; no crash), RAVEN on `v2h100`. Wall time 16 and 38 minutes.

Adapter: `version2/benches/vcog/build_vcog_bench.py` writes `mars480.jsonl` and `raven140.jsonl` in CogSense format (ids from 100001 and 200001; images symlinked from `cs598_cvh/data/processed/images`). `run.py` now builds the dev-100 split only for CogSense-Bench, and `score.py` omits paper numbers for other benchmarks.

## 2. Results

| Benchmark | n | paper-prompt direct | team direct | **v3 agents** | v3 vs paper direct | v3 vs team direct |
|---|---|---|---|---|---|---|
| MaRs-VQA | 480 | 25.2 | 30.2 | **27.9** | 88 fixes / 75 breaks, p = 0.35 | 78 / 89, p = 0.44 |
| RAVEN-140 | 140 | 42.9 | 51.4 | **22.9** | 12 / 40, p = 0.0001 | 7 / 47, p < 0.0001 |
| CogSense held-out (for reference) | 900 | 35.0 | – | 39.0 | 139 / 103, p = 0.024 | – |

Chance is 25% on MaRs-VQA and 12.5% on RAVEN. Each benchmark is its own row; nothing is merged.

MaRs-VQA by distractor type (240 each): `md` paper direct 25.8, team direct 36.2, v3 26.7; `pd` 24.6, 24.2, 29.2.

Cost per question: MaRs 24 calls / 40k prompt tokens; RAVEN 112 calls / 187k prompt tokens (direct: 1 call, about 1k tokens).

## 3. Diagnostics

Scripts: `version2/probes/v3_analysis_2026-12-11/vcog_breakdown.py`, `vcog_shortcut.py`.

| | MaRs-VQA | RAVEN-140 | CogSense RAVEN (held-out) |
|---|---|---|---|
| Judge prefers gold over a wrong option (chance 50) | 51.7% | 71.0% | 74–82% |
| First-shown candidate wins | 58.1% | 54.3% | 51–61% |
| Both display orders agree | 55.0% | 64.9% | 68–70% |
| Gold ranked first / in top two | 27.9 / 52.7 | 22.9 / 45.7 | 29–46 / 44–65 |
| Paper-prompt direct | 25.2 | 42.9 | 25–41 |

- **Letter bias of direct on MaRs-VQA:** paper-prompt direct answers A 5 times in 480 and B 248 times; team direct answers A 3 times. v3's answers are spread evenly (110 / 127 / 114 / 129).
- **Pixel answer-set shortcut** (pick the option closest to the other options, no model): 43.8% on MaRs-VQA and 49.3% on RAVEN-140. Direct does not follow it on RAVEN-140: it is right 39.1% where the shortcut pick is gold and 46.5% where it is not.
- **Image preparation was checked by eye** on a RAVEN item (rows and the two completed versions of row 3 are laid out correctly).
- VCog RAVEN contains panel layouts that CogSense's RAVEN subset does not (two shapes side by side, one shape nested in another). CogSense has only centre-single, 2×2 and 3×3 layouts.

## 4. Issues

1. **RAVEN-140: v3 is 20 points below paper-prompt direct and 28.5 below team direct.** The Judge prefers gold in 71% of pairs, but gold has to beat seven opponents; it finishes first in 23% of questions and in the top two in 46%.
2. **MaRs-VQA: the Judge is at chance** (51.7% of pairs). v3's 27.9 is indistinguishable from both direct baselines and close to the 25% chance level.
3. **Direct is much stronger on VCog RAVEN (43–51%) than on CogSense RAVEN (34%),** and the simple pixel shortcut does not explain it. What direct is using there is not yet known. Options-only direct would answer that; the user deferred that analysis to the end.
4. **The direct prompt format moves the baseline by 5–8 points** (team direct beats paper-prompt direct: MaRs p = 0.015, RAVEN p = 0.029). That is as large as v3's whole CogSense gain, so every comparison must name which direct it uses.
5. **Across the three benchmarks v3 wins one, ties one and loses one.** The CogSense gain came from Bongard-type questions; neither VCog benchmark has any. On matrices, no agent pipeline tried so far (team method, v1 theories, v3 duels) beats direct.
6. **Cost:** 112 calls per RAVEN question for a result below a single call.

## 5. Options (not started; the user decides)

| # | Option | What it would show | Cost |
|---|---|---|---|
| A | Options-only direct on MaRs-480 and RAVEN-140 (grid removed). | Whether direct's 43–51% on RAVEN comes from the puzzle or from the answer set. Decides how hard the RAVEN baseline really is. | 620 calls, minutes |
| B | A different matrix path for v3, developed on the 420 unused VCog RAVEN items (the 140 stay a test set). One candidate: the Judge sees all options at once (rows 1–2 plus every completed row 3), after the Contraster has listed how the options differ. | Whether the loss comes from breaking the choice into pairs. Pairs hide the option set, which direct sees whole. | new prompt; a dev run of a few thousand calls |
| C | Keep v3 as is and report all three benchmarks honestly: agents help on concept (Bongard-type) questions and not on matrix puzzles. | – | none |
| D | Add benchmarks of the question types where v3 gains (Bongard-style), alongside these. | Whether the Bongard gain holds outside CogSense. This changes the benchmark set, so it has to be reported as such. | to be estimated per benchmark |

Recommendation: A first (it is nearly free and tells us what B is up against), then B on the 420 unused RAVEN items if the user wants to keep pursuing matrices.

## 6. How to reproduce

```
cd CS598_cvh/version2
python benches/vcog/build_vcog_bench.py
RUN=runs/vcog_mars480_v3  SUBSET=all SERVER=h100a  EXTRA="--method v3 --bench benches/vcog/mars480.jsonl --qworkers 8 --cworkers 32" sbatch --export=ALL client.sbatch
RUN=runs/vcog_raven140_v3 SUBSET=all SERVER=v2h100 EXTRA="--method v3 --bench benches/vcog/raven140.jsonl" sbatch --export=ALL client.sbatch
cd ../cs598_cvh    # team direct
METHODS=direct RUN=runs/vcog_mars480_direct  MANIFEST=data/processed/manifest_mars.jsonl     KEY=data/processed/key.jsonl SERVER=h100a  WORKERS=8  sbatch --export=ALL --chdir=$PWD scripts_slurm/client.sbatch
METHODS=direct RUN=runs/vcog_raven140_direct MANIFEST=data/processed/manifest_raven140.jsonl KEY=data/processed/key.jsonl SERVER=v2h100 WORKERS=16 sbatch --export=ALL --chdir=$PWD scripts_slurm/client.sbatch
python ../version2/probes/v3_analysis_2026-12-11/vcog_breakdown.py   # §2 and §3
```

Jobs of this run: 13168602 (MaRs v3), 13168603 (RAVEN v3), 13168604 and 13168605 (team direct). Reports: `version2/runs/vcog_mars480_v3/report.md`, `version2/runs/vcog_raven140_v3/report.md`.
