# Plan v3 built and run: results, issues, and proposed fixes (2026-12-11)

Status: **v3 built and run on all 1000 questions. Issues and a fix plan are listed below; nothing has been fixed. Awaiting the user's decisions (§6).**

Plan and probes that led here: [2026-12-11_duel_probes_and_plan_v3.md](2026-12-11_duel_probes_and_plan_v3.md).
All numbers are Qwen3-VL-8B-Instruct, agents only (no direct fallback, no fusion), on the version2 vLLM server.

## 1. Headline

| Split | n | direct | v1 agents | **v3 agents** | v3 vs direct (fixes / breaks, exact McNemar) |
|---|---|---|---|---|---|
| held-out | 900 | 35.0 | 32.3 | **39.0** | 139 / 103, p = 0.024 |
| all | 1000 | 35.3 | 32.4 | **40.6** | 164 / 111, p = 0.002 |
| dev-100 (used to choose variants) | 100 | 38.0 | 33.0 | 55.0 | 25 / 8, p = 0.005 |

- v3 is the first agents-only method here that beats direct on the held-out set (+4.0 points, p = 0.024), and it beats v1 by 6.7 points (151 / 91, p = 0.0001).
- It is **not a large margin**. The dev-100 result (+17) overstated the gain by about four times.
- The gain comes almost entirely from Bongard. Matrices and ARC are level with direct, and CVR is below it.

## 2. What was built

Settings of the frozen run (`version2/runs/full_v3`, job 13165685): `--method v3`, elim 0.1, tol 1, resolve 0.6, round 2 off; v1 loop settings unchanged (R=3, K=4, M=3, τ=0.7, margin 0.3, β=5).

| Family | Pipeline |
|---|---|
| Bongard, ARC | v1 theory loop (Proposer → Verifier, now tolerating one failed example when there are 5 or more) → options that any verified theory rejects (P < 0.1) are eliminated → pairwise duels among the rest, both orders, round-robin. |
| Matrices | No theories. Duels among all options: rows 1–2 plus row 3 completed two ways, with a Contraster sentence stating how the two candidates differ. |
| CVR | No theories. "Which group of three is uniform" duels among all four images. |
| STARE, KiVA | v1 answer if the loop stopped confident; otherwise duels among the options within half of the top probability. |

Code: `version2/agentic/v3.py` (new), `agentic/agents.py` (opt-in tolerance), `agentic/controller.py` (signature only), `run.py` (`--method v3` and its flags), `score.py` (v3 rows and table). `--method v1` behaves as before.

Round 2 (Contraster difference → Proposer → Verifier on the top two) ran on 19 dev questions and changed no answer, so it was switched off before the full run.

Cost: 84 calls and 72.7k prompt tokens per question (direct: 1 call, 2.8k tokens). The full run took 97 minutes on one H100 with 75% of calls served from the cache.

## 3. Held-out results by source (n = 900)

| Source | n | direct | v1 agents | v3 | fixes / breaks | p |
|---|---|---|---|---|---|---|
| Bongard-HOI | 194 | 43.3 | 41.2 | 46.9 | 26 / 19 | 0.37 |
| Bongard-LOGO | 102 | 25.5 | 29.4 | 41.2 | 22 / 6 | 0.004 |
| Bongard-RWR+ | 137 | 30.7 | 34.3 | 38.0 | 21 / 11 | 0.11 |
| **Bongard, all** | 433 | 35.1 | 36.3 | **42.7** | 69 / 36 | **0.002** |
| RAVEN center_single | 52 | 25.0 | 9.6 | 28.8 | 10 / 8 | 0.82 |
| RAVEN distribute_four | 54 | 33.3 | 16.7 | 35.2 | 12 / 11 | 1.0 |
| RAVEN distribute_nine | 46 | 41.3 | 19.6 | 45.7 | 8 / 6 | 0.79 |
| PGM | 85 | 14.1 | 15.3 | 10.6 | 8 / 11 | 0.65 |
| MaRs | 12 | 0.0 | 33.3 | 8.3 | 1 / 0 | 1.0 |
| **Matrices, all** | 249 | 24.9 | 16.1 | **26.1** | 39 / 36 | 0.82 |
| ARC-AGI | 28 | 57.1 | 42.9 | 53.6 | 2 / 3 | 1.0 |
| ARC-AGI-2 | 72 | 51.4 | 48.6 | 55.6 | 9 / 6 | 0.61 |
| **ARC, all** | 100 | 53.0 | 47.0 | **55.0** | 11 / 9 | 0.82 |
| CVR | 84 | 36.9 | 29.8 | **29.8** | 12 / 18 | 0.36 |
| STARE | 23 | 47.8 | 56.5 | 60.9 | 5 / 2 | 0.45 |
| KiVA | 11 | 54.5 | 81.8 | 63.6 | 3 / 2 | 1.0 |

All-1000 tables per dimension and source are in `version2/runs/full_v3/report.md`.

## 4. Diagnostics (from the run's traces; no extra model calls)

Scripts: `version2/probes/v3_analysis_2026-12-11/`. All figures below are held-out.

### 4.1 How good is the Judge at one comparison?

"Gold wins" = the Judge prefers the correct option over a wrong one, averaged over both display orders (chance 50%).

| Source | Gold wins a pair | First-shown candidate wins | Both orders agree | Gold top-1 | Gold top-2 |
|---|---|---|---|---|---|
| Bongard-HOI | 63% | 59% | 75% | 46.9 | 62.4 |
| Bongard-LOGO | 77% | 48% | 75% | 41.2 | 62.7 |
| Bongard-RWR+ | 62% | 53% | 79% | 38.0 | 49.6 |
| RAVEN (three configs) | 74–82% | 51–61% | 68–70% | 29–46 | 44–65 |
| ARC-AGI / ARC-AGI-2 | 71% / 61% | 35% / 26% | 48% / 44% | 54 / 56 | 86 / 75 |
| PGM | 56% | 79% | 39% | 10.6 | 25.9 |
| CVR | 54% | 92% | 10% | 29.8 | 47.6 |

- On the dev probe the Bongard figure was 79%; held-out it is 61–77%.
- On CVR and PGM the Judge mostly picks whichever candidate is shown first and is at chance on the actual question.

### 4.2 Theories versus duels on Bongard

| Source | v1 agents | theories alone, with tolerance (v3 stage 1) | v3 (theories eliminate, duels decide) | Gold eliminated by theories |
|---|---|---|---|---|
| Bongard-HOI | 41.2 | **50.0** | 46.9 | 13.9% |
| Bongard-LOGO | 29.4 | 28.4 | **41.2** | 17.6% |
| Bongard-RWR+ | 34.3 | 34.3 | **38.0** | 23.4% |

- When theories leave a single option, it is right 88% of the time on HOI (36/41) and 74% on RWR+ (17/23), but 29% on LOGO (2/7).
- When the theory answer and the duel winner disagree: HOI theory right 19, duel right 11; LOGO 11 vs 24; RWR+ 11 vs 12.
- Elimination threshold sweep (gold kept, mean shortlist size): at P < 0.1 HOI 86% / 3.9, LOGO 82% / 5.3, RWR+ 77% / 4.4; at P < 0.01 90% / 4.2, 96% / 6.6, 82% / 5.0. The dev simulation had predicted 94% kept.

### 4.3 Recombining the existing judgments does not help

| Offline variant (same calls) | Held-out |
|---|---|
| v3 as run | 39.0 |
| Round-robin on averaged logits instead of probabilities | 40.0 |
| Round-robin on hard votes | 39.1 |
| Theory answer when the loop is confident, duel otherwise | 39.2 |

The limit is the accuracy of each judgment, not how the judgments are combined.

## 5. Issues

1. **The dev set misled.** 55.0 on dev-100 against 39.0 held-out. One hundred questions (nine for CVR, eleven for ARC) are too few to choose between variants, and three prompt variants were picked on them.
2. **The gain is one family.** Bongard +7.6 (p = 0.002). Matrices +1.2, ARC +2.0, STARE +13 (n = 23) and KiVA +9 (n = 11) are not significant. CVR is 7 points below direct.
3. **The Judge is blind on CVR and PGM** (169 held-out questions). First-shown wins 92% and 79%; gold wins a pair 54% and 56%. The CVR "5 of 9" on dev was noise.
4. **On HOI the duels undo part of what the theories achieve.** Theories alone score 50.0, v3 46.9. The tolerance change alone lifted HOI theories from 41.2 to 50.0. The HOI Judge favours the first-shown candidate (gold wins 73% shown first, 50% shown second).
5. **Theories eliminate the correct option too often**: 14–23% of Bongard questions, which are then lost for certain.
6. **RAVEN: a decent Judge, too many options.** Gold wins 74–82% of pairs, but it has to survive seven opponents; top-1 is 29–46%. The errors are systematic (the same wrong option keeps beating gold), so better aggregation does not fix it.
7. **ARC: gold is in the top two for 75–86% of questions but wins only 54–56%.** The Judge leans to the second-shown candidate and its two orders agree less than half the time.
8. **Round 2 did nothing** on dev and is off. v3 as run is "tolerant theories + elimination + duels"; the Contraster only contributes inside the matrix duel prompt.
9. **KiVA:** the tie-break duel overturned two answers the theories had right (v1 81.8 → v3 63.6, n = 11).
10. **Cost and controls.** v3 uses about 26× the prompt tokens of direct. No compute-matched control (e.g. majority vote of 8 direct samples) has been run.
11. **The held-out set has now been looked at** in aggregate (the tables in §3–§4). The 39.0 is clean, because v3 was frozen first. Any v3.1 designed from these tables needs a different clean test.

## 6. Proposed fix plan (not started; needs approval)

Recombination is exhausted (§4.3), so each fix below changes what an agent is asked, and each is first a probe on a development split.

| # | Target | Proposed change | Why | Expected size |
|---|---|---|---|---|
| A | Evaluation | Enlarge the dev split to about 300 (dev-100 plus 200 drawn from the held-out set, stratified by source). Report v3.1 on the remaining 700 and on the two other benchmarks. Keep v3's 39.0 on the 900 as the frozen reference. | Issues 1 and 11. | none; makes later choices trustworthy |
| B | Bongard | Softer elimination: reject at P < 0.01, or only when two theories agree. | Issue 5: keeps gold 90–96% instead of 77–86%. | small (+1–2 on Bongard) |
| C | Bongard, ARC | **Discriminative Proposer.** When several options survive, show the Proposer the examples together with the surviving candidates and ask for a property that all examples share and that separates the candidates; the Verifier checks it on the examples, then it eliminates. | This is the human step "my rule fits several options, so sharpen the rule". Single-survivor theories are 74–88% right on HOI/RWR+ but rare. Differs from the dead round 2: it works on the whole shortlist before the duels and only has to eliminate. | uncertain; the main bet |
| D | CVR | Replace the group duel with pairwise "do these two images follow the same rule?" checks (6 pairs, both orders); the odd image is the one least like the others. | Issue 3. Two images per question removes the group-position bias; the resolution probe showed the model is good at two-image comparisons. | uncertain; CVR is 93 questions |
| E | HOI, KiVA | Let confident theories decide and use duels only for what they leave open, chosen per family on the enlarged dev split. | Issues 4 and 9. Offline it is worth only +0.2 overall, so this is tidy-up. | small |
| F | RAVEN, PGM | No change proposed. | Nothing tried so far (v1, team method, three duel layouts) beats direct clearly; PGM is at chance for every method including direct. I have no well-founded lever left under rule 2. | – |

**Honest expectation.** With B–E, v3.1 might reach roughly 41–43 on CogSense against 35 for direct. I do not see a route to a +15 margin on this benchmark with this model under the current rules: on 345 of the 1000 questions (RAVEN, PGM, CVR, MaRs) the model's pairwise judgment is too weak or absent, and the code solver that fixes it is excluded.

**Decisions for the user**

1. Is +4.0 held-out (p = 0.024) enough to freeze v3 and move to the other two benchmarks, or should v3.1 (B–E) come first?
2. If v3.1: is the re-split in A acceptable (dev-300, test-700)?
3. Which are the two other benchmarks? v3 needs a family mapping and prompts for their question types.
4. Still deferred from before: options-only and rotated-order direct as end-of-project analyses; the compute-matched direct control (8-sample vote).

## 7. How to reproduce

```
cd CS598_cvh/version2
RUN=runs/full_v3 SUBSET=all EXTRA="--method v3" sbatch --export=ALL client.sbatch   # runs run.py then score.py
python score.py runs/full_v3                                                          # report.md
python probes/v3_analysis_2026-12-11/heldout_breakdown.py                             # §3 and §4.1
python probes/v3_analysis_2026-12-11/aggregator_and_agreement.py                      # §4.2, §4.3
python probes/v3_analysis_2026-12-11/elim_threshold_sweep.py                          # §4.2 sweep
python probes/v3_analysis_2026-12-11/confident_first_sim.py                           # §4.3 last row
```

The dev run is `runs/dev100_v3` (`--method v3 --round2`). All calls are cached in `version2/cache/`, so re-runs are free.
