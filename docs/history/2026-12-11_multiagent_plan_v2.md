# Multi-agent plan v2: make the agents win on their own (2026-12-11)

## Ground rules

- **Agents decide every answer.** The final answer always comes from the multi-agent system. Nothing falls back to the direct prompt or multiplies by its probabilities: the "gated", "fusion" and "filter" rules from v1 are dropped.
- **Direct prediction is only the baseline to beat.** We use the paper's protocol: Qwen3-VL-8B, greedy, paper prompt. On our server it scores 35.3, against 35.5 in the paper.
- **No fine-tuning.** Everything uses the frozen Qwen3-VL-8B.
- **Code may change what the model sees, never what it concludes.** Allowed: crop a panel, enlarge it, place panels side by side, paste an option into the empty cell. Not allowed: code that measures attributes or computes, checks or scores an answer. All seeing and judging is done by the VLM.

## Where v1 stands under these rules

The v1 score sheet credited the loop with 35.9, but that included a direct-prompt fallback on the 126 questions where no theory survived. Without the fallback, the agents alone score **32.4**:

| Family (N) | Direct | Agents alone | Questions with no surviving theory | Stopped confident |
|---|---|---|---|---|
| Bongard (concept, 481) | 36.0 | 36.2 | 88 | 28% |
| Matrices: RAVEN / PGM / MaRs (276) | 25.7 | **15.2** | 5 | 28% |
| ARC (111) | 50.5 | 46.8 | 18 | 46% |
| Odd-one-out, CVR (93) | 35.5 | 31.2 | 15 | 72% |
| STARE (26) | 46.2 | **61.5** | 0 | 46% |
| KiVA (13) | 61.5 | **84.6** | 0 | 62% |
| **All (1000)** | **35.3** | **32.4** | 126 | 35% |

Three failures explain the gap:

1. **Misreading images.** The loss is mostly on the matrices (about 29 questions). The model misreads small panels, accepts rules that do not hold, and about 4 of 8 options pass the "surviving" rules.
2. **No answer at all.** On 126 questions no theory survived, so the agents had nothing to answer with. This is mostly Bongard and ARC.
3. **Rules that fit everything.** On Bongard, 3.6 options pass on average, so the final choice is close to a coin flip between them.

Where the model can see what it needs (KiVA, STARE), the agents already beat direct by 15 to 23 points.

## Image size (perception)

Qwen3-VL turns every 32×32 pixel block into one visual token and does not shrink large images. Images below 256×256 are enlarged. Current token budgets:

| Image | Pixel size | Visual tokens |
|---|---|---|
| Matrix question image (whole 3×3 grid) | 480–500 px | about 15×15 for the grid, so **about 5×5 per panel** |
| Matrix option, sent on its own | 160 px | 8×8 (enlarged automatically) |
| CVR question strip | 544×136 | about 4×4 per option |
| Bongard / ARC images | 512–584 px | 16–18 per side |

A 9-object RAVEN panel therefore gets one or two tokens per object, which is too few to read shape, size and shade reliably. The resolution test below measures whether enlarging the images helps.

### Resolution test (run 2026-12-11, `version2/probes/resolution_probe.py`)

**Setup.**
- Wrong options in RAVEN, PGM and MaRs are near-copies of the right one, usually with one attribute changed, so "are these two panels identical?" has a known answer. The test covered all 276 matrix questions.
- Each question gave 7 different pairs (right option vs each wrong one) plus 1 identical pair as a control.
- Pairs were shown side by side and enlarged 1×, 2× or 3×. The answer was read as P(Yes) from the first token.
- 6,459 one-token calls, 2.1M prompt tokens, about 16 minutes on our H100.
- "Score separation" is the chance that an identical pair gets a higher P(Yes) than a different pair (1.0 = perfect).

| Source | Size | Differences caught | Identical pairs called identical | Score separation |
|---|---|---|---|---|
| All matrices | 1× | 96.2% | 86.6% | 0.982 |
| All matrices | **2×** | **96.8%** | **93.1%** | 0.985 |
| All matrices | 3× | 96.2% | 91.7% | 0.988 |
| RAVEN 3×3 layout (distribute_nine) | 1× / 2× / 3× | 94.1 / 93.3 / 94.4% | 86.3 / 94.1 / 92.2% | 0.973 / 0.970 / 0.978 |
| PGM | 1× / 2× / 3× | 99.7 / 100 / 100% | 80.9 / 88.3 / 83.0% | 0.997 / 1.000 / 0.999 |
| MaRs (n=13) | 1× / 2× / 3× | 100 / 97.4 / 92.3% | 30.8 / 84.6 / 100% | 0.972 / 0.978 / 0.978 |

**What it means:**
- **Enlarging helps, but only a little.** At 2× the model stops calling identical panels "different" so often (86.6% correct → 93.1%), and the small MaRs panels benefit most. Going to 3× adds nothing over 2×. Default is 2× for panel crops, which costs 4× the visual tokens per image.
- **Seeing the difference is not the bottleneck.** Even at 1×, the model spots a one-attribute change between two panels shown side by side 96% of the time. The 15.2 on matrices therefore does not come from being unable to tell panels apart. It comes from the steps that need absolute reading and reasoning: describing a panel in words (count, shade), stating a row rule, and checking it.
- **Design consequence: ask comparison questions, not description questions.** "Do panel 1 and panel 2 have the same number of objects?" and "Which of these two completed grids is more consistent?" play to what the model does well. "Describe panel 1" does not. Components A and E below are adjusted accordingly.
- **Caveat.** This tests whole-panel identity on the option images, which get about 8×8 tokens each. It does not test reading one attribute from a panel cropped out of the grid, which gets about 5×5 tokens. Step 2 checks that in the real loop.

## Revised agent design

Every component is a VLM agent. Code only prepares the images.

### A. Comparative perception: Perceiver agent plus fact checker (matrices and CVR first)
- Crop panels and enlarge them 2×.
- The Perceiver states facts as comparisons between panels, for each attribute (number, shape, size, colour or shade, position, rotation). Example: "Panel 2 has one more object than panel 1."
- The fact checker confirms each comparison with a Yes/No question on the two panels side by side, which the resolution test shows the model does reliably. Rejected facts are re-stated, at most twice.
- All other agents reason over the checked comparisons and the images, instead of one glance at the whole grid.
- Target: failure 1.

### B. Attribute-specialist Proposers (matrices)
- Use one Proposer per attribute (number, position, type, size, colour) instead of one Proposer guessing a whole rule.
- Each specialist proposes a row rule for its attribute only, and the Verifier checks it on enlarged row strips.
- The answer must satisfy every accepted attribute rule. This mirrors how RAVEN is built, and each check involves a single attribute, so less has to be seen at once.
- Targets: failures 1 and 3.

### C. Imagine first, then match
- A Predictor agent sees the puzzle without the options and describes the expected answer. For matrices that is the missing panel as an attribute sheet; for ARC, KiVA and STARE it is the expected output; for odd-one-out it is the property the odd item breaks.
- A Matcher agent then scores each option against that description, one option at a time.
- This gives an option distribution from inside the agent system, replacing what the direct prompt contributed in v1's "fusion". Seeing the options too early can no longer pull the model toward a distractor.
- Target: failure 2. There is always an answer, even when no theory survives.

### D. Theories must single out an answer
- The Proposer states which option each theory picks.
- The Verifier checks two things: the theory fits the examples, and it rejects most options.
- A theory's weight is its fit times its selectivity, so a rule that every option passes counts for nothing.
- Target: failure 3.

### E. Pairwise Judge for the final call
- When the leading candidates are within the margin, or no theory survived, a Judge agent compares two candidates at a time.
- For matrices and ARC it sees completed grids; for odd-one-out and Bongard it sees each option next to the examples.
- Each pair is asked in both orders, and the winner is decided by knockout.
- Target: failures 2 and 3. It needs no rule at all.

### F. Final decision (agents only)
- Combine the checked theories (D), the Matcher's distribution (C) and the Judge's results (E). Each component is aggregated per family with weights fixed on the 100 tuning questions.
- The confidence-based stopping rule stays.

## Experiments (all on the existing GPU server; no paid API)

| Step | What | Data | Decision rule |
|---|---|---|---|
| 0 | Score "agents alone" with no fallback | existing full_v1 records | done above: 32.4 |
| 1 | Resolution test: does enlarging images help the model spot differences? | 276 matrix questions × 8 option pairs × 3 sizes | done: use 2×; seeing differences is not the bottleneck |
| 2 | v1 loop with 2× panel crops | tuning 100 + all 276 matrices | keep if matrix accuracy improves |
| 3 | Add C (imagine and match) and E (pairwise Judge) | tuning 100 | removes the no-answer cases; keep if agents alone > direct on tuning |
| 4 | Add A and B for matrices and CVR | tuning 100 + matrices | keep if matrices reach or beat direct's 25.7 |
| 5 | Add D (selectivity weights) | tuning 100 | keep if Bongard improves |
| 6 | Full 1000 run, frozen settings | all | held-out 900: agents alone vs direct, exact McNemar test |

Baselines for the write-up (comparison only, not part of the method): the paper's direct prompt, plus the compute-matched controls (8-sample majority vote, and step-by-step reasoning with voting). The point is to show the gain is not just extra calls.

**Success criterion:** the agents alone beat direct on the held-out 900 with p < 0.05. That needs about +3 points; v1 fusion got +2.7, but with direct's help.

## Cost and risk
- Each component adds calls. v1 used about 55 calls per question (mostly 1-token Yes/No calls); v2 may need 80 to 120. Enlarged images also raise prompt tokens, which is why step 1 picks the smallest size that works.
- A full run took about 1 hour 12 minutes; v2 may take 2 to 3 hours on one H100.
- Risk: the 8B model may still misread the enlarged matrix panels. If step 4 cannot lift matrices to direct's level, the honest result is per-family: the agents help where perception is adequate and are limited by perception elsewhere.
