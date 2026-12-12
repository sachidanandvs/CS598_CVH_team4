# CS598 CogSense project: handoff and index (read this first)

> **Later on 2026-12-12 (not reflected in the sections below):** a generic system for both benchmarks ([2026-12-12_generic_system_results.md](2026-12-12_generic_system_results.md)) and a text-only reasoning study on true attribute tables ([2026-12-12_reasoning_on_true_tables.md](2026-12-12_reasoning_on_true_tables.md)) were run. The current summary of everything is in `../05_results.md` and `../06_open_problems_and_next_steps.md`.


Last updated: 2026-12-12, about 11:20 CST. Everything here uses **Qwen3-VL-8B-Instruct only**: no closed-source models and no fine-tuning.
All paths below are relative to `CS598_cvh/` unless stated otherwise. This folder is **not a git repo**.

## 0. Current state in one screen

| Benchmark | Best agents-only method | Agents | Direct (CogSense prompt) | Direct (team prompt) | Status |
|---|---|---|---|---|---|
| CogSense-Bench, held-out 900 | v3 | 39.0 | 35.0 | – | +4.0, p = 0.024 |
| VCog MaRs-VQA, 384 test items | **v5m** | **65.9** | 25.5 | 29.9 | +40.4, p = 2e-29; v4m was 60.4 (v5m vs v4m 46 fixes / 25 breaks, p = 0.017) |
| VCog MaRs-VQA, all 480 | v4m | 59.4 | 25.2 | 30.2 | includes 96 development items; v5m not computed on all 480 |
| VCog RAVEN-140 | **v5b** | **63.6** | 42.9 | 51.4 | +20.7, p = 0.00034 (vs team direct 36 fixes / 19 breaks, p = 0.030); v4r was 27.1; routed layouts 82.4 (74 puzzles), grids still with the v3 Judge at 42.4 (66) |
| VCog RAVEN-140, same system with one untuned uniform ladder of references | v6 uniform | 52.9 | 42.9 | 51.4 | 35 fixes / 21 breaks vs direct, p = 0.081; routed layouts 62.2 |
| VCog RAVEN-140, same system with no drawn references (panels compared in pairs) | v6 pairs | 46.4 | 42.9 | 51.4 | 30 / 25, p = 0.59; routed layouts 50.0 |

- **The user's priority is MaRs-VQA and RAVEN**, because the team proposal (`cs598_cvh/CS598 Proposal (1).pdf`) names those two.
- **2026-12-11 21:20: the user approved plan v5 ("go ahead with what you think is best"): drawn references allowed, reference positions set per benchmark on development items, both benchmarks in parallel.**
  - **MaRs v5m is frozen and was run once on the 384 test items: 65.9%** (pd 74.0, md 57.8). Write-up, issues and next steps: [2026-12-11_v5_mars_results.md](2026-12-11_v5_mars_results.md). Awaiting the user on next steps (sub-block layout, shape identity by comparison, ties).
  - **RAVEN v5b is frozen and was run once on RAVEN-140: 63.6%** (clean check on 247 untouched pool items, `raven_devC`: 66.0% vs direct 35.6%). Routes: single shape, top + bottom, left + right, outer + inner; size and shade read against drawn references; arithmetic Verifiers with a Calculator agent. Grid layouts (R3) not attempted. Write-ups: [2026-12-11_v5_raven_dev_results.md](2026-12-11_v5_raven_dev_results.md) (development, devC), [2026-12-11_v5_raven_test_results.md](2026-12-11_v5_raven_test_results.md) (test run, issues, next steps). A secondary variant in which code marks each arithmetic row "holds / does not hold" scored 65.7; the primary has no code mark. Awaiting the user on next steps (grid layouts, outer + inner, CogSense RAVEN, controls).
  - **2026-12-12 morning:** the user chose the RAVEN variant without the code mark (63.6%) and questioned the drawn rings / reference greys as benchmark-specific. A whole-grid reading probe (model assigns size and shade itself, nothing drawn) scores 19.0–27.6% on the 58 single-shape development puzzles (direct 27.6, pairwise 43.1, references 63.8–69.0); see §7 of the RAVEN test results doc. **Awaiting the user: keep references / one untuned ladder / no references.**
  - **2026-12-12 11:20:** the user chose to build and report both reduced variants. Frozen and run once: uniform references 52.9% on RAVEN-140 (devC 55.1), no references 46.4% (devC 44.9); calibrated stays 63.6 (devC 66.0). Write-up with issues: [2026-12-12_raven_reference_ablation.md](2026-12-12_raven_reference_ablation.md). Nothing is running.
  - (22:50 the night before: nothing was running.) Both vLLM servers are still up (they end 2026-12-12 at about 18:00 and 21:50).
- Earlier the same evening (20:40): a diagnosis of where v4 loses points plus development-only probes, written up with **plan v5** in [2026-12-11_improvement_diagnosis_and_plan_v5.md](2026-12-11_improvement_diagnosis_and_plan_v5.md). **Plan v5 is awaiting the user's approval**; it replaces steps C and D of §5.
- Development-only findings of that session (no test item touched, frozen pipelines unchanged):
  - MaRs: errors come from the Describer's table (divider lines listed as objects, drifting positions, miscounted groups, unstable fine shape names). Clean tables are 81% right; leaving dividers out moves development from 55.2 to 60.4.
  - RAVEN single-shape: with correct levels the reasoning half scores 79.3%. Reading size and shade against fixed drawn references (rings, reference greys) gives 63.8–69.0% on 58 CogSense puzzles (was 43.1%) and 41.3% on 75 VCog development puzzles (was 30.7%; direct 17.3%). Needs the user's rule-2 decision on drawn references.
- The three numbers come from three different pipelines (v3, v4m, v4r). No single routed system has been frozen or run.
- The full story of the last day, in reading order: §3 documents marked ★.

## 1. Goal and standing rules (from the user; follow exactly)

**Goal.** Show that the same VLM does much better at visual puzzles when it works as a **multi-agent system** (hypothesise, check, select; one sub-task per agent) than when it answers in one shot ("direct"). Benchmarks: CogSense-Bench (1000 questions), and VCog-Bench MaRs-VQA (480) and RAVEN (140-item sample), the two named in the team proposal. The user wants a large margin over direct.

**Rules on the method.**
1. **The answer must come from the agents.** No fallback to the direct prompt, and no fusion with or gating by its probabilities. Direct is a baseline only.
2. **Code may change what the model sees, never what it concludes.**
   - Allowed: cropping, enlarging, side-by-side layout, pasting an option into the grid, placing patches edge to edge.
   - Allowed bookkeeping of the model's own answers (user, 2026-12-11): tallying pairwise comparison answers into levels by a rule fixed in advance; parsing descriptions into a table; adding up the Judge's pairwise answers.
   - Not allowed: code that looks at pixels to measure attributes, decides a rule, predicts a value, or picks an option. The symbolic code solver is rejected ("the paper's main work is checking the visual reasoning of VLM").
3. **No answer-set shortcut.** The method must not pick the option most like the other options ("it's basically a shortcut, it doesn't prove the VLM can do visual reasoning", user, 2026-12-11). No "option analyst" agent.
4. **No stitched numbers.** Never report one benchmark score built from two different methods. If a method cannot run on a whole benchmark, say so.

**Rules on baselines and evaluation.**

5. Baselines follow the paper's protocol exactly: greedy decoding, the paper prompt, no changes to data or prompt. Any prompt or decoding change is reported as "our method". Always name which direct prompt a comparison uses (§4.1).
6. Choose variants on development items only and report on untouched items, with paired exact McNemar tests. Development and test splits are listed in §6.

**How to work with the user.**

7. Before implementing anything, give the plan and the reasoning, and wait for approval.
8. After test runs, list all the issues plus a fix plan. Do not fix things directly from the results.
9. The user has two vLLM servers on two GPUs and wants **both used in parallel** (for example one benchmark per GPU).
10. Deferred by the user to the end of the project: options-only direct and rotated-order direct as analysis baselines on CogSense (options-only has since been run on the two VCog sets as a diagnostic).

## 2. Where things are

| Path | What |
|---|---|
| `Cognition-MLLM/` | Upstream repo of the CogSense paper. Benchmark data: `cogsense/Code/data/CogSense-Bench/`; paper eval code: `cogsense/Code/evaluation/eval_lvip.py`. |
| `version2/` | **The user's multi-agent harness.** `run.py --method v1|v3`, `score.py`, `client.sbatch`, agents in `agentic/` (`agents.py` v1 families, `controller.py` v1 loop, `v3.py` plan v3, `llm.py` cached client, `protocol.py` paper prompt). See `version2/README.md`. |
| `version2/runs/` | `full_v1`, `dev100_v1` (plan v1); `full_v3`, `dev100_v3` (plan v3 on CogSense); `vcog_mars480_v3`, `vcog_raven140_v3` (v3 on the VCog test sets); `vcog_ravendevA_v3`, `vcog_ravendevS_v3` (v3 on RAVEN development items). Logs in `runs/logs/`. |
| `version2/benches/vcog/` | VCog benchmarks in CogSense format: `mars480.jsonl`, `raven140.jsonl` (test), `raven_devA.jsonl`, `raven_devS.jsonl` (development); `build_vcog_bench.py`; `images` is a symlink to the team's prepared images. |
| `version2/probes/duel_2026-12-11/` | Probes behind plan v3. |
| `version2/probes/v3_analysis_2026-12-11/` | Analysis scripts for the v3 runs. |
| `version2/probes/improve_2026-12-11/` | Probes behind plan v5 (MaRs table hygiene; RAVEN levels read against fixed references). Development items only. |
| `version2/probes/matrix_2026-12-11/` | **All plan v4 code and outputs** (probe-style, not yet in `run.py`). Frozen pipelines: `mars_v4m_frozen_2026-12-11.py`, `raven_v4_frozen_2026-12-11.py`. Job wrapper: `probe.sbatch`. Outputs in `out/`. |
| `cs598_cvh/` | **The team's course-project code** (proposer–verifier for 3×3 matrix puzzles), extracted from `cs598_cvh.zip` (untouched original). The proposal PDF is here. VCog data: `data/processed/` (`manifest_mars.jsonl` 480, `manifest_raven140.jsonl` 140, `manifest_raven_heldout.jsonl` 420 unused, `key.jsonl` with gold answers and option descriptions). CogSense adapter data: `data/processed_cogsense/`. |
| `cs598_cvh/symbolic/` | Measured-attribute RAVEN solver. **Diagnostic only (rule 2).** Its measured values are used as ground truth in perception and reasoning checks. |
| `server/` | vLLM endpoints (`endpoint_<NAME>` = `ip:port`), `api_key` (read it from the file; never print it), server logs. |
| `session_logs/` | All write-ups (index below). |

## 3. Document index (session_logs/)

★ = read these, in this order, to understand the current method.

| File | What's in it | Status |
|---|---|---|
| [2026-12-10_cogsense_qwen3vl8b_eval_plan.md](2026-12-10_cogsense_qwen3vl8b_eval_plan.md) | Repo and setup audit; plan for the baseline evaluation. | done |
| [2026-12-10_cogsense_qwen3vl8b_results.md](2026-12-10_cogsense_qwen3vl8b_results.md) | Baseline reproduction: greedy 36.6 vs paper 35.5; how to rerun. | done |
| [2026-12-10_cogsense_eval_explained.md](2026-12-10_cogsense_eval_explained.md) | How the paper evaluates: zero-shot, one round, greedy. | reference |
| [cogsense_eval_prompts_rendered.txt](cogsense_eval_prompts_rendered.txt) | The exact eval prompts, rendered by `render_prompts.py`. | reference |
| [2026-12-10_multiagent_theory_verifier_plan.md](2026-12-10_multiagent_theory_verifier_plan.md) | The user's plan v1: theory → verify → predict loop, per-family agents. Built as `version2/`. | done |
| [2026-12-10_version2_multiagent_results.md](2026-12-10_version2_multiagent_results.md) | v1 on all 1000 questions. | done |
| [2026-12-11_multiagent_plan_v2.md](2026-12-11_multiagent_plan_v2.md) | Plan v2 under the agents-only rules; resolution probe. | superseded by v3 |
| ★ [2026-12-11_duel_probes_and_plan_v3.md](2026-12-11_duel_probes_and_plan_v3.md) | Why v1 loses; pairwise-duel probes; plan v3 (theories eliminate, duels decide). | approved and built |
| ★ [2026-12-11_v3_results_and_issues.md](2026-12-11_v3_results_and_issues.md) | v3 on CogSense: held-out 39.0 vs 35.0. Judge diagnostics, 11 issues, fix plan A–F (not started). | open: v3.1 fixes never decided |
| ★ [2026-12-11_v3_vcog_mars_raven_results.md](2026-12-11_v3_vcog_mars_raven_results.md) | Frozen v3 on MaRs-VQA (tie) and RAVEN-140 (loss). | done |
| ★ [2026-12-11_matrix_probes_and_plan_v4.md](2026-12-11_matrix_probes_and_plan_v4.md) | Why matrices fail; plan v4 and v4b; step 1 (failed), step 2 (reasoning passed, perception failed), perception fixes. Long; §1, §7, §9, §10 are the key parts. | done |
| ★ [2026-12-11_v4_mars_raven_results.md](2026-12-11_v4_mars_raven_results.md) | Whole-benchmark results of v4m and v4r, how each pipeline works, checks, 9 issues, next steps A–E, reproduce commands. | done; steps A, B, E still open |
| ★ [2026-12-12_raven_reference_ablation.md](2026-12-12_raven_reference_ablation.md) | **Latest.** RAVEN with an untuned uniform ladder (52.9%) and with no references (46.4%) next to the calibrated 63.6%; development variants, order-agreement checks, 7 issues. | done |
| ★ [2026-12-11_v5_raven_test_results.md](2026-12-11_v5_raven_test_results.md) | **Latest for RAVEN.** v5b on RAVEN-140: 63.6% vs direct 42.9 / team direct 51.4; by route; the two arithmetic-check variants; 10 issues; next steps A–D. | **awaiting the user's choice of next steps** |
| ★ [2026-12-11_v5_raven_dev_results.md](2026-12-11_v5_raven_dev_results.md) | RAVEN v5 routes R1 and R2: how each works, perception checks, three development rounds, the clean devC run. | done |
| ★ [2026-12-11_v5_mars_results.md](2026-12-11_v5_mars_results.md) | **Latest for MaRs.** v5m (Layout agent, site views for sector panels, selection by adding up the Verifier's supports): development variants, frozen test run 65.9%, 10 issues, next steps A–D. | **awaiting the user's choice of next steps** |
| ★ [2026-12-11_improvement_diagnosis_and_plan_v5.md](2026-12-11_improvement_diagnosis_and_plan_v5.md) | Where v4m and v4r lose points (development items), reference-based size / shade reading for RAVEN, plan v5 (MaRs M1–M4, RAVEN R1–R4). | approved 2026-12-11 21:20 |
| [2026-12-10_cs598_verifier_method_eval_plan.md](2026-12-10_cs598_verifier_method_eval_plan.md) | The team method explained, code review and bug list. | done |
| [2026-12-10_cs598_fixes.patch](2026-12-10_cs598_fixes.patch) | Bug fixes to the team code as of 2026-12-10 17:19. | applied |
| [2026-12-10_cs598_cogsense_pilot30_results.md](2026-12-10_cs598_cogsense_pilot30_results.md) | All team-method results on CogSense Fluid-276. | done |
| [2026-12-10_cs598_symbolic_feasibility.md](2026-12-10_cs598_symbolic_feasibility.md) | Code solver 94.2% on RAVEN; fed by the VLM's readings it equals direct. | done; method rejected |
| `analyze_cogsense.py`, `cs598_probe_bugs.py`, `cs598_shortcut_test.py`, `render_prompts.py` | Small tools. | tools |

## 4. Results

### 4.1 Direct baselines (do not mix them)

| Name | What it is | CogSense all / Fluid | MaRs-480 | RAVEN-140 |
|---|---|---|---|---|
| **Paper-protocol direct** (version2's B0) | The CogSense paper prompt, letter only, through vLLM. | 35.3 / 25.7 | 25.2 | 42.9 |
| **Team direct** (`cs598_cvh` `direct`) | Grid plus separate option images, the team's prompt. | – / 30.4 | 30.2 | 51.4 |
| Options-only direct (diagnostic) | Paper prompt with the puzzle grid removed. | RAVEN 46.7 (34.3 with grid) | 36.5 | 48.6 |

- HF greedy gives 36.6 on CogSense; the paper reports 35.5. Compare only within one server and backend.
- **Direct does not use the grid on matrix puzzles**: removing the grid raises its score. Its RAVEN score comes from the answer set. On MaRs `pd` items (built to defeat that), every direct variant is at chance (24–27%).
- The direct prompt alone moves the baseline 5–8 points.

### 4.2 Plan v1 (theory → verify → predict loop), CogSense, `runs/full_v1`

| Rule | All 1000 | Allowed? |
|---|---|---|
| direct | 35.3 | baseline |
| **agents alone** | **32.4** | yes |
| with direct fallback / gated / fusion / filter | 35.9 / 36.9 / 38.0 / 37.5 | no (rule 1) |

By family (direct → agents alone): KiVA 61.5 → 84.6, STARE 46.2 → 61.5, Bongard 36.0 → 36.2, ARC 50.5 → 46.8, CVR 35.5 → 31.2, matrices 25.7 → 15.2.

Why it loses: theories are right but not selective (the gold option passes 81% of verified theories, but 4.5 options pass on average), and the final pick is made on saturated yes-probabilities.

### 4.3 Team method (`cs598_cvh`), CogSense Fluid-276 only

Team direct 30.4; full (memory) 19.6; full_no_history 22.1; one-conversation control 24.6; chain-of-thought 6.2–6.9 (the model loops); full_v2img agents-only 22.1. The team method has never been run on MaRs-480 or RAVEN-140.

### 4.4 Plan v3 (theories eliminate, pairwise duels decide), CogSense, `runs/full_v3`

| Split | direct | v1 agents | **v3** | v3 vs direct |
|---|---|---|---|---|
| held-out 900 | 35.0 | 32.3 | **39.0** | 139 fixes / 103 breaks, p = 0.024 |
| all 1000 | 35.3 | 32.4 | 40.6 | 164 / 111, p = 0.002 |
| dev-100 (variants chosen here) | 38.0 | 33.0 | 55.0 | optimistic by about 4× |

- Held-out by family (direct → v3): Bongard 35.1 → 42.7 (p = 0.002), matrices 24.9 → 26.1, ARC 53.0 → 55.0, CVR 36.9 → 29.8, STARE 47.8 → 60.9, KiVA 54.5 → 63.6. The gain is Bongard.
- The Judge is at chance on CVR and PGM (it picks the first-shown candidate 92% and 79% of the time).
- 84 calls per question; a full run takes about 100 minutes.
- Frozen v3 on the VCog sets: MaRs-480 27.9 (tie with direct), RAVEN-140 22.9 (loss).

### 4.5 Plan v4 (2026-12-11): findings that shaped it

| Finding | Number |
|---|---|
| Perfect attribute values given as text, whole table in one call | 27.6% |
| Same, one attribute at a time, each candidate value checked by an independent Verifier | 81.0% (69.0% with rank levels) |
| Model reads a panel's size / shade level directly | 14–33% / 17–38% right |
| Shade: two centre patches edge to edge, forced choice, both orders | 93–100% right, including one-level differences |
| Size: forced choice between shapes of the same type | 77–100% right |
| Size: between shapes of different types | unreliable; equal sizes called different 45–80% of the time under every wording tried |
| A Describer given a strip of several panels | copies its earlier lines; use one panel per call |

### 4.6 Plan v4 whole-benchmark results

**MaRs-VQA, v4m** (describe → table → check candidates → select; about 22 calls per puzzle):

| | n | direct | team direct | v3 | **v4m** | v4m vs direct |
|---|---|---|---|---|---|---|
| test, untouched | 384 | 25.5 | 29.9 | 27.6 | **60.4** | 172 / 38, p = 1.5e-21 |
| test, `pd` half (shortcut-proof) | 192 | 25.0 | 24.5 | 28.1 | **66.7** | 94 / 14 |
| test, `md` half | 192 | 26.0 | 35.4 | 27.1 | **54.2** | 78 / 24 |
| development (1 of 3 variants chosen here) | 96 | 24.0 | 31.2 | 29.2 | 55.2 | 36 / 6 |
| all | 480 | 25.2 | 30.2 | 27.9 | **59.4** | 208 / 44 |

**RAVEN-140, v4r** (single-shape route by comparisons; multi-shape puzzles to the v3 Judge):

| | n | direct | team direct | v3 | **v4r** |
|---|---|---|---|---|---|
| all | 140 | 42.9 | 51.4 | 22.9 | **27.1** (vs v3: 6 fixes / 0 breaks; vs direct: 16 / 38) |
| single-shape route | 14 | 35.7 | 57.1 | 0.0 | 42.9 |
| multi-shape (Judge) | 126 | 43.7 | 50.8 | 25.4 | 25.4 |

Single-shape route on development items: 30.7 vs direct 17.3 (75 VCog items, p = 0.031); 43.1 vs direct 27.6 (58 CogSense items, p = 0.12).

**How v4m works:** Describer (one call per panel: position, colour, shape of every object) → code parses into a table, objects numbered in reading order → for each column where the options differ, the Verifier is asked, once per option value, whether all three rows follow one rule with that value in row 3 → Selector picks the matching option → the frozen v3 Judge separates options with identical descriptions. Sizes are left out.

**How v4r works:** a Describer lists the shapes per panel. If every panel has one shape: Comparer on all pairs of the 16 panels (size by forced choice side by side; shade by centre patches edge to edge; both display orders) → code tally into levels → the same Verifier and Selector on type, size, shade → Judge for ties. Otherwise all options go to the Judge.

### 4.7 What worked, what didn't

**Worked**
- Splitting the reasoning by attribute and letting an independent Verifier check one candidate value at a time.
- Reading coarse categories by description (MaRs colours and shapes) and fine levels by comparison (RAVEN shade).
- Pairwise duels for Bongard-type questions (v3).
- One panel per perception call; forced choice in both display orders; centre patches edge to edge for shade.

**Didn't work**
- Theory loops on matrices (v1, team method); a holistic pairwise Judge on matrices (v3).
- Giving the Judge step-direction lines ("larger than the previous panel"); a Verifier that first picks a named rule; a short written line per row before answering.
- A describer-based table for multi-shape RAVEN panels (28.7 vs 29.7 for the Judge on development items).
- Size comparison across different shape types (four wordings and an overlay).
- Free-form chain-of-thought with this 8B model; self-reported confidence.
- Dev-100 for choosing CogSense variants (too small).

## 5. What to do next

**Awaiting the user's choice** (from [2026-12-11_v4_mars_raven_results.md](2026-12-11_v4_mars_raven_results.md) §6; I recommended A and B first):

| # | Step | Why |
|---|---|---|
| A | Move v4m and v4r into `run.py` (`--method v4`) with the Judge called directly, and rerun both benchmarks to confirm the numbers. | They are probe scripts that read the Judge's answers from earlier v3 runs. |
| B | Run the proposal's comparisons on MaRs-VQA: the one-conversation control with the same steps, the structured chain-of-thought prompt, a vote with the same number of calls. | The proposal asks whether independent agents beat one model doing the same steps. |
| C | MaRs tied options (60 of 384, only 47% right): compare the tied options side by side, state the difference, verify that attribute. Also MaRs sizes, currently ignored. | `md` items are at 54.2% against 66.7% for `pd`. |
| D | RAVEN multi-shape layouts (126 of 140): crop each component and apply the single-shape route per component. | Decides RAVEN; largest and least certain piece. |
| E | Carry describe → table → Verifier to the CogSense families where it fits (MaRs, PGM, possibly KiVA). | Could lift CogSense beyond v3's 39.0. |

**Plan v5 (2026-12-11), approved; replaces C and D above. Done so far: M1 and M2 (sector layout only) plus a support tally = v5m, tested. M3, M4 and the sub-block layout are open. RAVEN R1 and R2 done and tested (v5b); R3 (grids) open.** Details and evidence in [2026-12-11_improvement_diagnosis_and_plan_v5.md](2026-12-11_improvement_diagnosis_and_plan_v5.md) §3.

| # | Step |
|---|---|
| M1 | MaRs: dividers never enter the table; a group of identical small objects becomes one entry with a count. |
| M2 | MaRs: Layout agent, then describe one site (sector or sub-block) per call, so position becomes an attribute. |
| M3 | MaRs: shape identity by same/different comparison plus tally, where fine names are unstable. |
| M4 | MaRs: tied options (old step C). |
| R1 | RAVEN single-shape route with size / shade read against fixed references; tie rule fixed; clean check on the 247 untouched pool items. |
| R2 | RAVEN two-component layouts: crop each component, run R1 per component. |
| R3 | RAVEN grid layouts: per-slot description plus R1's questions. |
| R4 | Freeze; one run on RAVEN-140. |

Decisions needed: (1) may code draw fixed references (ring, reference grey) for the model to compare against; (2) may their positions be set per benchmark from development items (VCog RAVEN has 5 sizes and 5 greys, CogSense RAVEN 6 and 10); (3) MaRs first or RAVEN first.

**Other open items**
- The v3.1 fixes for CogSense ([2026-12-11_v3_results_and_issues.md](2026-12-11_v3_results_and_issues.md) §6: softer elimination, discriminative Proposer, pairwise same-rule checks for CVR) were proposed and never decided.
- Known limits of v4r: size across shape types; sum and difference rules cannot be read from rank levels.
- A single system that routes between v3, v4m and v4r has not been defined (rule 4 applies to how it is reported).
- The user may ask for a write-up. Report per benchmark and per family, with the direct prompt named.

## 6. Infrastructure: how to run

**Servers.** Each is one vLLM 0.11.2 job on an H100 with a 2-day limit. Both are on node ccc0439 at `<server-ip>` (use this internal IP).

| Name | Job | Ends about | Script | Notes |
|---|---|---|---|---|
| `v2h100` | 13151827 | 2026-12-12 21:50 | `version2/vllm_server.sbatch` | has `--mm-processor-cache-gb 0` |
| `h100a` | 13147006 | 2026-12-12 18:00 | `cs598_cvh/scripts_slurm/vllm_server.sbatch` | **lacks that flag**; has survived every run at up to 6 questions × 32 calls in flight |

- When a server job ends, resubmit its script; the endpoint file in `server/` is rewritten. Check first with `squeue -u $USER`.
- **vLLM crash:** without `--mm-processor-cache-gb 0`, heavy concurrent multi-image load can kill the engine ("Expected a cached item for mm_hash"). The API stays up; clients time out after 300 s × 4 tries and log errors.
- Never run two pipelines at once on the login node (process cap); the login node also kills runs after about 25–30 minutes. Long runs go to Slurm (`secondary` partition, 4 h limit, resumable).

**Running things** (Python: `<home>/anaconda3/bin/python3`)

```
# version2 harness (v1 / v3), any benchmark
cd version2
RUN=runs/x SUBSET=dev100|heldout|all SERVER=v2h100|h100a EXTRA="--method v3" sbatch --export=ALL client.sbatch
RUN=runs/x SUBSET=all SERVER=h100a EXTRA="--method v3 --bench benches/vcog/mars480.jsonl --qworkers 8 --cworkers 32" sbatch --export=ALL client.sbatch
python score.py runs/x

# plan v4 probe scripts (run from version2/; the script path is relative to probes/matrix_2026-12-11/)
CMD="mars_v4m_frozen_2026-12-11.py test out/mars_v4m_test_order_0.jsonl h100a" SLOTS=order USE_SIZE=0 QWORKERS=6 CWORKERS=32 \
  sbatch --export=ALL probes/matrix_2026-12-11/probe.sbatch
CMD="raven_v4_frozen_2026-12-11.py benches/vcog/raven140.jsonl runs/vcog_raven140_v3 out/raven_v4_test140.jsonl h100a" MULTI=judge QWORKERS=4 CWORKERS=32 \
  sbatch --export=ALL probes/matrix_2026-12-11/probe.sbatch

# team harness
METHODS="direct" RUN=runs/... MANIFEST=data/processed/manifest_mars.jsonl KEY=data/processed/key.jsonl SERVER=h100a WORKERS=8 \
  sbatch --export=ALL --chdir=<abs path to cs598_cvh> scripts_slurm/client.sbatch
```

- Use **absolute paths** in shell commands; the working directory does not reliably persist between commands.
- **Caches.** Every model call is cached on disk (`version2/cache/`, keyed by text, image bytes and sampling settings, not by server), so re-runs are free and resumable on either GPU.

**Development and test splits**

| Benchmark | Development | Test |
|---|---|---|
| CogSense-Bench | dev-100 (`version2/dev100_ids.json`); the held-out 900 have been inspected in aggregate | held-out 900 (v3's 39.0 was frozen before the run) |
| MaRs-VQA | 16 of 80 source puzzles = 96 items (`dev_clusters()` in `mars_v4m*.py`, seed 0) | the other 384 items |
| RAVEN | `raven_devA.jsonl` (120) + `raven_devS.jsonl` (53 single-shape) from the 420 unused items; the other 247 = `raven_devC.jsonl`, used once as a clean check of frozen v5 / v5b (2026-12-11), so no untouched pool items are left | RAVEN-140 (v3, v4r, v5b and the v5 code-mark variant each run once; options-only diagnostic also run) |
| CogSense RAVEN center_single (58) | used as development for the single-shape route (measured ground truth exists) | – |

## 7. Known issues and loose ends

1. **v4 code is probe-style.** `mars_v4m*.py` and `raven_v4*.py` read the Judge's duel answers from `runs/vcog_mars480_v3` and `runs/vcog_raven140_v3`; they do not call the Judge themselves.
2. **Harness changes made on 2026-12-11** (all backward compatible):
   - `version2/agentic/agents.py`: opt-in Verifier tolerance (`tol`, default 0 = v1 behaviour).
   - `version2/agentic/controller.py`: `solve(..., fam=None)`.
   - `version2/agentic/v3.py`: new (plan v3).
   - `version2/agentic/llm.py`: lock around PNG encoding (a PIL race when one image is shared by concurrent calls; bytes and cache keys unchanged).
   - `version2/run.py`: `--method`, v3 flags; the dev-100 split is built only for CogSense-Bench; `bench` recorded in `config.json`.
   - `version2/score.py`: v3 rows and table; paper numbers and the dev column only for CogSense-Bench.
3. **Team code changes after the patch** (not in `2026-12-10_cs598_fixes.patch`; diff against `cs598_cvh.zip`): `src/llm.py` (per-thread cache temp file; `chat_full(top_logprobs=…)`), `src/imgcheck.py` and `eval/score_v2img.py` (new), `src/run.py` (registers `full_v2img`), `scripts_slurm/client.sbatch` (default `SERVER=h100a`), `symbolic/` (new, diagnostic).
4. `cs598_cvh/eval/score.py` crashes on runs without the `full` method (the team client job then exits non-zero after writing `preds_*.jsonl`); read the `preds_*.jsonl` files directly.
5. The team proposer writes prose before its JSON and is cut off in 10–23% of calls at 1536 tokens.
6. **Direct is noisy run-to-run in vLLM**: re-asking changed 60 of 276 answers at the same accuracy. Use paired exact McNemar tests.
7. The proposal's controls (one-conversation control, chain-of-thought, vote) and the team's own method have not been run on MaRs-480 or RAVEN-140.
