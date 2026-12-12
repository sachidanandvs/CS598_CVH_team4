# Why the agents lose to direct, duel probes, and plan v3 (2026-12-11)

Status: **plan v3 approved by the user on 2026-12-11, then built and run. Results and issues: [2026-12-11_v3_results_and_issues.md](2026-12-11_v3_results_and_issues.md) (held-out 39.0 vs direct 35.0). The text below is the plan as proposed, before the build.**
Supersedes steps 2–6 of [2026-12-11_multiagent_plan_v2.md](2026-12-11_multiagent_plan_v2.md) if approved.
Probe code and outputs: `version2/probes/duel_2026-12-11/` (scripts; `out/` has the raw results).
All model calls are Qwen3-VL-8B-Instruct on the version2 vLLM server. **Every probe that could inform the
method ran on the dev-100 questions only.** The one exception is the options-only diagnostic (§2.1), which
is about the baseline and ran on all 1000.

## 1. Summary

1. **v1's decision step throws the answer away.** Its theories are usually right but not selective: the gold
   option passes 81% of them, and so do 4.5 options on average. The final pick among the passing options is
   then made on differences between saturated probabilities (0.9998 vs 0.9996), which is noise. On RAVEN, 4
   or more options pass every rule in 103 of 166 questions.
2. **When a theory does single out one option, it is right 78–90% of the time** (Bongard-HOI, RWR+, ARC,
   STARE). Only 22% of questions get such a theory. Re-weighting the existing theories by selectivity (plan
   v2, component D) changes nothing offline: 32.4 → 32.6.
3. **Head-to-head duels between options recover the lost information.** On dev Bongard (n=48), a plain
   round-robin of 2-candidate comparisons scores **58.3** against direct 43.8 and v1 agents 35.4. On dev
   matrices (n=27) the duel scores 29.6–37.0 against direct 33.3 and v1 agents 7.4.
4. **Direct's RAVEN score is not pattern reasoning.** With the puzzle grid removed (options only), the
   direct prompt scores 46.7 on RAVEN, against 34.3 with the grid. A duel shows only two candidates, so it
   cannot use this answer-set shortcut.
5. **Recommendation (plan v3):** keep propose → verify, but use theories only to *eliminate* options, and
   decide among the survivors with contrast-focused duels. Dev estimate for the whole system: about 52 on
   dev-100 against direct 38 (optimistic: variants were picked on dev); a realistic full-benchmark target
   is 42–47 against 35.3.

## 2. What the probes show

### 2.1 Options-only baseline (all 1000 questions; baseline diagnostic)

The paper's direct prompt with every question image removed ("The question images are not shown"), greedy.

| Source | N | Chance | Direct | Options only |
|---|---|---|---|---|
| RAVEN center_single | 58 | 12.5 | 27.6 | **32.8** |
| RAVEN distribute_four | 60 | 12.5 | 31.7 | **55.0** |
| RAVEN distribute_nine | 51 | 12.5 | 45.1 | **52.9** |
| PGM | 94 | 12.5 | 13.8 | 11.7 |
| MaRs | 13 | 25.0 | 0.0 | 0.0 |
| ARC-AGI | 31 | 25.0 | 58.1 | 48.4 |
| ARC-AGI-2 | 80 | 25.0 | 47.5 | 27.5 |
| Bongard-HOI / RWR+ / LOGO | 481 | 12.5 | 44.4 / 30.3 / 27.4 | 15.7 / 8.6 / 13.3 |
| KiVA | 13 | 33.3 | 61.5 | 38.5 |
| STARE | 26 | 27.6 | 46.2 | 15.4 |

- RAVEN's wrong options are one-attribute edits of the right one, so the right one is the "most typical"
  option. The model picks that up without seeing the puzzle, and showing the puzzle makes it *worse*.
- PGM is at chance with or without the grid. So **direct's 25.7 on matrices contains no measurable pattern
  reasoning.**
- Bongard needs the examples (options-only is at chance), so the Bongard comparison is clean.
- Direct also has a strong letter bias: on CVR it answers C or D 85% of the time (gold is A 31%); on MaRs it
  never answers A, and the gold is always A.

### 2.2 Existing v1 traces (offline, no calls; `trace_stats.py`, `trace_nopass_stats.py`)

| Source | N | Direct | Agents alone | No answer | Gold passes a theory | Options passing a theory | Selective theories: questions / accuracy |
|---|---|---|---|---|---|---|---|
| Bongard-HOI | 216 | 44.4 | 41.2 | 58 | 88% | 3.7 of 8 | 41 / 84% |
| Bongard-RWR+ | 152 | 30.3 | 34.2 | 28 | 75% | 4.4 of 8 | 27 / 78% |
| Bongard-LOGO | 113 | 27.4 | 29.2 | 2 | 89% | 6.1 of 8 | 7 / 33% |
| RAVEN (3 configs) | 169 | 34.3 | 14.2 | 3 | 85% | 5.8 of 8 | 9 / 0% |
| PGM | 94 | 13.8 | 14.9 | 2 | 77% | 6.1 of 8 | 12 / 25% |
| CVR | 93 | 35.5 | 31.2 | 15 | 37% | 1.0 of 4 | 78 / 37% |
| ARC-AGI-2 | 80 | 47.5 | 47.5 | 15 | 82% | 2.4 of 4 | 21 / 90% |
| ARC-AGI | 31 | 58.1 | 45.2 | 3 | 76% | 2.3 of 4 | 9 / 78% |
| STARE | 26 | 46.2 | 61.5 | 0 | 88% | 2.6 of 4 | 9 / 90% |
| KiVA | 13 | 61.5 | 84.6 | 0 | 64% | 1.3 of 3 | 7 / 69% |

"Selective theory" = a verified theory that exactly one option passes.

- **No answer (126 questions).** In 41 of the 58 Bongard-HOI cases the best theory failed on exactly one of
  the six examples (e.g. "a person riding a motorcycle": 1.0, 1.0, 1.0, 1.0, 0.0, 1.0). The all-examples-
  must-pass rule discards a correct theory because of one hard or mislabelled image.
- **The Verifier says yes too easily.** Example (question 1): "a person holding a remote control" gets
  P(yes) = 0.9996 for an option where the person holds a phone.
- **The Proposer never sees the options in round 1**, so it cannot aim at what separates them.
- **RAVEN grids show the missing cell as a solid black square**, which the Proposer can read as a shape.

### 2.3 Pairwise duels (dev-100 only; `duel.py`, `score.py`)

Each call shows the context and two candidates and asks which one is right; the answer is read as P("1")
vs P("2"). Every pair is asked in both orders. The answer is the option with the highest summed win
probability (round-robin). No theories are used.

| Dev subset | n | Direct | v1 agents | Duel | Duel top-2 | Gold beats a wrong option |
|---|---|---|---|---|---|---|
| Bongard-HOI | 22 | 54.5 | 40.9 | **59.1** | 81.8 | 86.4% |
| Bongard-LOGO | 11 | 45.5 | 27.3 | **63.6** | 81.8 | 87.0% |
| Bongard-RWR+ | 15 | 26.7 | 33.3 | **53.3** | 53.3 | 62.9% |
| **Bongard, all** | 48 | 43.8 | 35.4 | **58.3** | 72.9 | 79.2% |
| Matrices, grid + 2 candidates | 27 | 33.3 | 7.4 | 18.5 | 37.0 | 63.8% |
| Matrices, row strips, row 3 completed both ways | 27 | 33.3 | 7.4 | 29.6 | 55.6 | 71.4% |
| Matrices, row strips + stated difference | 27 | 33.3 | 7.4 | **37.0** | 55.6 | 68.6% |
| ARC | 11 | 27.3 | 45.5 | 45.5 | 63.6 | 60.6% |

Paired tests (exact McNemar): Bongard duel vs direct 11 fixes / 4 breaks, p = 0.12; vs v1 agents 16 / 5,
p = 0.027. Matrices (stated difference) vs v1 agents 9 / 1, p = 0.021; vs direct 4 / 3, n.s.

- **Layout matters on matrices.** Row strips with row 3 completed two ways beat "grid plus two candidates"
  (29.6 vs 18.5). Asking a Contraster agent to state the difference between the two candidates first
  ("The hexagon in panel 2 is larger than the one in panel 1") and passing that sentence to the Judge gives
  37.0. The stated differences read as accurate.
- **Errors are systematic, not random.** In 46 of 48 Bongard questions one option beats all seven others,
  and it is the gold in 25. More votes will not fix the rest; better evidence per duel will.
- **Order bias** is small on Bongard (first candidate chosen 52.5%) and large on PGM (85%), so both orders
  are needed on matrices.

### 2.4 Theories as eliminators, then duels (simulation on the dev Bongard probe; `sim.py`)

| Rule | Bongard dev acc | Duel calls per question |
|---|---|---|
| Round-robin over all 8 options | 58.3 | 56 |
| Knockout, random bracket | 53.1 | 14 |
| v1 theories remove options with P(yes) < 0.1, then round-robin | **62.5** | 26 |
| same, threshold 0.5 | 60.4 | 25 |

The gold survives elimination in 94% of questions at threshold 0.1. On matrices the v1 theories are not
reliable enough to eliminate (gold kept 89%; accuracy drops to 26–30%), so matrices should duel all options.

### 2.5 Controls and negative results

| Probe | Result |
|---|---|
| Direct with rotated option order (each option in each letter slot once, letter probabilities summed; 4–8 calls; dev; `perm.py`) | Bongard 50.0 (HOI 59.1, LOGO 63.6, RWR+ 26.7) vs direct 43.8 and duel 58.3. Matrices 33.3 (= direct). ARC 45.5 (direct 27.3, duel 45.5). CVR 11.1 (direct 22.2; n=9). **About half of the duel's gain over direct on Bongard is order de-biasing**; the rest comes from RWR+ (duel 53.3 vs 26.7, n=15). |
| Duel whose prompt also quotes v1's best-supported theory as "a first guess" (dev Bongard, n=48) | 50.0 (24/48) vs plain duel 58.3 (28/48): HOI 54.5, LOGO 63.6, RWR+ 33.3. No gain, and worse on RWR+ (within noise at this n). **A theory written into the Judge's prompt does not help; use theories to eliminate (§2.4), not to prime the Judge.** |
| Reverse check: caption each option alone, then each example picks the best caption (dev Bongard-HOI, n=22) | 31.8 (7/22) vs direct 54.5. Captions collapse: five options become "a person riding a motorcycle". Describing images one at a time loses the distinction; comparing them keeps it. |
| Selectivity re-weighting of v1 theories (all 1000, offline) | 32.4 → 32.6. No gain. |

## 3. Plan v3: hypothesise → eliminate → contrast → duel

The human process in the project brief has four steps: form hypotheses from the examples, test them, cross
out the options that fail, and, when two options are left, go back and check the one thing that differs
between them. v1 implements the first two and then asks the theories to do the last two. v3 adds agents for
the last two.

| Agent | Job | Status |
|---|---|---|
| Proposer | Hypotheses from the examples. From round 2 it gets the unresolved pair and its stated difference, and must propose a hypothesis that separates them. | v1, changed input |
| Verifier | Checks each hypothesis on each example. Soft: one failing example out of six is tolerated; no question ends without an answer. | v1, relaxed |
| Eliminator | Removes options a verified hypothesis clearly rejects (P(yes) < 0.1). It never ranks the options that pass. | v1 Predictor, new role |
| Contraster | For two surviving candidates, states in one sentence what differs between them. | new |
| Judge | Head-to-head duel: context + two candidates + the stated difference. Both orders. It does not see the theories (§2.5: quoting a theory did not help). | new |
| Controller | Round-robin among the survivors. Stops when one candidate wins every duel by a margin; otherwise starts another round with the top two. Final answer = tournament winner. | changed |

Every perception and every judgement is a VLM call. Code only crops, enlarges, lays images side by side and
adds up the agents' votes, as v1 already does.

Per family:
- **Bongard (481):** as above. Elimination by theories, then duels.
- **Matrices (276):** no theory elimination. Row-strip layout at 2×, Contraster sentence, both orders. To
  test on dev: a column-strip view for PGM, and one Judge per attribute named by the Contraster.
- **CVR (93):** duel between "groups of three": for candidates i and j, show the three images left when i
  is removed and the three left when j is removed, and ask which group is uniform. Untested.
- **ARC (111):** v1 theories plus duels (dev: 45.5 either way; needs the larger sample).
- **KiVA, STARE (39):** keep v1 (84.6 and 61.5); duel only to break ties.

### Steps

| Step | What | Data | Keep if |
|---|---|---|---|
| 1 | Build Contraster, Judge and tournament controller; Verifier tolerance; Eliminator | dev-100 | dev agents > dev direct (38.0) |
| 2 | Matrix variants: column view, per-attribute Judge | dev matrices | better than 37.0 |
| 3 | CVR group duel | dev CVR (n=9; weak signal) | not worse than v1 |
| 4 | Freeze; full 1000 run | all | held-out 900: agents alone vs direct, exact McNemar p < 0.05 |
| 5 | Controls for the write-up | all | reported next to the method |

Controls (step 5): options-only direct (§2.1), direct with rotated option order, 8-sample majority vote.

Cost: own GPU only. Measured duel throughput is about 8k prompt tokens/s. A full run needs roughly v1's
loop (1h12m) plus about 26 duel calls per Bongard question and 56–84 per matrix question: an estimated
3–4 hours on one H100.

## 4. Decisions for the user

1. **Approve plan v3** (replaces plan v2 steps 2–6)?
2. **RAVEN answer-set shortcut.** A VLM agent that looks only at the options would score about 47% on
   RAVEN. Recommendation: do not use it, because it is not pattern reasoning; instead report the
   options-only row to show what the direct baseline is doing.
3. **Extra baselines** in the write-up: options-only direct and rotated-order direct, next to the paper
   protocol's direct.

## 5. Caveats

- Dev-100 is small: 48 Bongard, 27 matrix, 11 ARC, 9 CVR questions. The Bongard result is large but not yet
  significant against direct (p = 0.12); the matrix variants cannot be told apart at n=27.
- The matrix "stated difference" variant and the 0.1 elimination threshold were chosen on dev, so the dev
  numbers are optimistic.
- A duel tournament is 26–56 calls per question. Part of its gain over direct may come from asking many
  times in different orders; the rotated-order control measures that.
