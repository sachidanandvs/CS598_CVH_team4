# CS598 verifier pipeline — CogSense Fluid pilot (30 items), 2026-12-10

Setup: Qwen3-VL-8B-Instruct on vLLM (H200, job 13146359), greedy, max_tokens 768, bug-fixed code
(see 2026-12-10_cs598_fixes.patch). Client job 13146946. Run dir: cs598_cvh/runs/cogsense_fluid.
Pilot ids: data/processed_cogsense/pilot30_ids.json (5 per RAVEN config, 10 PGM, 5 MaRs).

| method | acc | calls/item | in tok/item | out tok/item |
|---|---|---|---|---|
| direct | 30.0% (9/30) | 1 | 1,036 | 2 |
| full_no_history | 26.7% (8/30) | 13.3 | 15,229 | 3,010 |
| full (memory) | 16.7% (5/30) | 10.7 | 12,083 | 2,370 |

By source (direct / no_history / memory): MaRs 0/20/0, PGM 20/10/0, center_single 60/60/80,
distribute_four 40/40/20, distribute_nine 40/20/0. Paired full vs no_history: McNemar p = 0.45 (n.s.).
Wall time: ~1 min per method for 30 items (32 workers), so ~10 min per method for 276.

## Issues found (not fixed except #1, which was pre-agreed in the plan)
1. Proposer truncation at 768 tokens: r1 5/30; with memory r2 9/18, r3 11/14. Truncated output -> no
   rules parsed -> `no_rule_survived` (6/30 with memory). Probably the main cause of memory < no-memory.
   Pre-agreed fix: max_tokens 1536 -> full run submitted as runs/cogsense_fluid_t1536 (job 13147039).
2. Empty proposer + memory: rounds 2-3 resend the identical greedy prompt -> same empty output from
   cache (items show n_calls = 2 with n_rounds = 3).
3. Rules rarely separate the options: 23/30 (memory) and 28/30 (no memory) items end in a tie, so the
   answer is mostly the MATCH step's own pick or a tiebreak call. Round-1 choice accuracy 8.7% (< chance).
4. The final check is unreliable: it wrote `"holds": false` while its text said the rule holds (item
   cogsense_33f79c81ad), and it rejected the gold option in 4/30 items (gold in failed_options).
5. The verifier accepted a self-contradictory rule (rule 5 in the same item).
6. Letter-A preference in ties: 5 of the 12 one-round "verified + tie" items were answered A.

# Full CogSense Fluid-276 run (max_tokens 1536), 2026-12-10
Run dir: runs/cogsense_fluid_t1536, client job 13147039 (H200), ~17 min for all three methods.
One direct item hit a vLLM HTTP 500 ("Expected a cached item for mm_hash"); it was rerun on h100a.

| method | acc | calls/item | in tok/item | out tok/item |
|---|---|---|---|---|
| direct | 30.4% | 1 | 1,069 | 2 |
| full_no_history | 22.1% | 15.7 | 18,308 | 3,956 |
| full (memory) | 19.6% | 13.7 | 16,008 | 3,645 |

Paired vs direct: no-memory -8.3 pts [-14.8, -2.2], McNemar p = 0.015; memory -10.9 [-17.3, -4.7], p = 0.001.
Memory vs no-memory: -2.5 [-8.0, +2.9], p = 0.43 (n.s.).

By source (direct / no-memory / memory):
- MaRs 0 / 23.1 / 15.4
- PGM 18.1 / 13.8 / 8.5
- center_single 27.6 / 24.1 / 24.1
- distribute_four 40.0 / 30.0 / 30.0
- distribute_nine 52.9 / 25.5 / 23.5

Process:
- Ties decided 202 of 276 (memory) and 242 of 276 (no-memory) answers.
- No rule survived in 64 (memory) and 21 (no-memory) items.
- The run hit the 3-round cap in 108 and 107 items.
- Round 1 vs final: later rounds corrected 23 and overturned 25 (memory); corrected 24 and overturned 20 (no-memory).

Truncation at 1536 tokens:
- The proposer was cut off in 152 of 672 calls with memory (23%) and 67 of 651 without (10%).
- The final check was cut off in about 5% of calls.
- Cause: the proposer thinks out loud in prose and never emits its JSON.
- With memory, an unparsed round-1 proposal leaves the history empty, so rounds 2-3 resend the same prompt and get the same output from the cache.
- Suggested fix: vLLM structured output (JSON schema) for the propose, verify, match and final-check calls.

# cot / control and bottleneck diagnosis (276 items), 2026-12-10
- control 24.6% (9.8 calls/item). cot at 1536 tokens: 6.2%, but 188/276 calls were cut off (18.7% on the 91 it finished). An 8192-token cot rerun is in runs/cogsense_fluid_cot8k.
- Answer-set shortcut (session_logs/cs598_shortcut_test.py): picking the option with the smallest summed pixel distance to the other options, with no model and no grid, scores 33.0%, above direct (30.4%).
  - By source: distribute_nine 56.9, center_single 39.7, distribute_four 31.7, PGM 14.9, MaRs 46.2.
  - Interpretation: CogSense RAVEN uses original-RAVEN-style answer sets, where distractors are single-attribute edits of the answer.
- Round-1 rules (full_no_history): the gold is in the top-scoring set 89% of the time (random 77%; RAVEN 92-95% vs 75%), but the top set averages 6.0 options.
  - Only 13 of 255 items have a unique top option, and only 1 of those is the gold.
  - On PGM the rules carry no information (83% vs 81%).
  - The rules are mostly correct but coarse; the distractors share those coarse properties.
- Conclusion: the bottleneck is fine-grained discrimination between near-identical options, i.e. perception and the granularity of the rules, not reasoning or verification. The final pick among about 6 survivors is a weak tie-break.
- cot at 8192 tokens (runs/cogsense_fluid_cot8k): still 181 of 276 cut off (mean 5,718 output tokens; the model loops). Accuracy 6.9% overall; 19 of 101 parsed answers correct (18.8%), against direct 30.4%. Against direct: cot right where direct was wrong 9 times, wrong where direct was right 74 times. Free-form reasoning in words hurts this 8B model on matrices.

## 2026-12-11: team plan + version2 image checks + fusion (`full_v2img`), Fluid-276, image-only

Method (src/imgcheck.py, run via src/run.py --method full_v2img; scorer eval/score_v2img.py):
team PROPOSE prompt + rule history (round 1 cached from `full`, rounds 2-3 sampled at 0.7); verifier =
version2 yes/no P(Yes) on a strip of line 1 and line 2 (row or column per rule); predictor = same
question on line 3 with each option pasted in (replaces text MATCH); top-3 valid rules, conjunction,
tau 0.7 / margin 0.3, up to 3 rounds; final = fusion argmax P_rules * P_direct (pre-registered primary).
Dropped: MATCH, FINAL_CHECK, CHOOSE. No code solver. Server: version2's (job 13151827, mm cache off).
Run: runs/cogsense_fluid_t1536/preds_full_v2img.jsonl, report_v2img.md. 34.7 calls/item, ~26 min.

| rule | all 276 | MaRs 13 | PGM 94 | RAVEN cs 58 | RAVEN d4 60 | RAVEN d9 51 |
|---|---|---|---|---|---|---|
| direct (same run, logprob call) | 30.4 | 0.0 | 19.1 | 25.9 | 43.3 | 49.0 |
| loop (rules only) | 27.5 | 38.5 | 18.1 | 24.1 | 26.7 | 47.1 |
| gated | 30.1 | | | | | |
| **fusion (primary)** | **31.9** | 0.0 | 20.2 | 29.3 | 41.7 | 52.9 |
| filter (post-hoc) | 29.3 | | | | | |
| team full_no_history / full / control | 22.1 / 19.6 / 24.6 | | | | | |

- fusion vs direct: +13 / -9, net +4 (+1.5 pts), McNemar p = 0.52: NOT significant.
- Re-asking direct (same prompt, greedy, other server, logprobs on) changed the answer on 60/276 items
  (accuracy identical 30.4): run-to-run noise on these flat distributions is the size of the gain.
- Rules: 29% of checked rules pass the image verifier; each predicted rule passes 5.1 of 7.8 options
  and excludes the gold option 22% of the time -> the same perception bottleneck as before.
- Confident stops (72) are not more accurate (loop 34.7 vs direct 36.1 on them).
- Conclusion: version2's parts remove the damage (22.1 -> 31.9) but do not beat direct significantly;
  matches version2's own matrix result (fusion 27.5 vs direct 25.7).
- Whole benchmark: the team plan only applies to the 276 3x3-matrix items. A merged "version2 elsewhere +
  team on Fluid" number was built and withdrawn at the user's request (not a single method); not reported.
- Known issue: eval/score.py (team scorer) crashes with KeyError 'stop' on full_v2img preds (expects the old trace).

## 2026-12-11 addenda (previously only in chat)

- **Team rules as a filter on direct** (offline, no calls; post-hoc): keep direct's answer if it is in the
  pipeline's round-1 top-scoring set, else the pipeline's pick. full_no_history 29.0 (direct survives in
  234/276), full 30.1 (194), control 27.9 (143), all <= direct 30.4. The text rules add nothing even as a filter.
- **Agents-only scoring of full_v2img** (the 2026-12-11 rule in 2026-12-11_multiagent_plan_v2.md: the answer must
  come from the agents; no direct fallback and no fusion): argmax of the rules' option distribution, with the 48
  items where no rule survived counted wrong = **22.1%**. "loop" 27.5 above falls back to direct on those 48;
  fusion 31.9 multiplies by direct. Under the rule, neither 27.5 nor 31.9 is an allowed method number.
  The team's own full / full_no_history are close to agents-only: their no-rule fallback is a CHOOSE call
  (the model picks from grid + options, i.e. direct-like) on 64 / 21 items.
- **User decision 2026-12-11:** no code solver (symbolic/). The project measures VLM visual reasoning; code
  that measures attributes or picks answers "defeats the purpose". The feasibility result stays as a diagnostic only.
- **User decision 2026-12-11:** never report one benchmark number stitched from two methods (e.g. version2
  on non-matrix + team method on Fluid). The team method only applies to the 276 3x3-matrix items.
