# 4. What we tried, and why each choice was made

Part A is the history in order: each design, what it scored, and what it taught us. Part B lists every design choice in the final system with the evidence behind it. Part C lists things that did not work, so nobody tries them again without a new idea.

All numbers are accuracy in percent with Qwen3-VL-8B-Instruct. "Direct" is one call with the grid and all options. Development items are never the reported test items (see `05_results.md` for the splits). The day-by-day notes behind every line are in `docs/history/`; the file for each stage is named in brackets.

## Part A. History

### A1. Baseline reproduction on CogSense-Bench
We first reproduced the published zero-shot number for this model on CogSense-Bench (1000 puzzles of nine families): 36.6 with greedy decoding against 35.5 in the paper. This fixed the "benchmark prompt" direct baseline used everywhere afterwards. [`2026-12-10_cogsense_qwen3vl8b_results.md`]

### A2. The proposal's loop: propose a rule, verify it independently, select (team code, `cs598_cvh/`)
A proposer writes up to four rules in words; a verifier in a fresh context checks each rule against the grid; a tracker keeps the verdicts; the option satisfying the most accepted rules wins.

| 276 matrix items of CogSense-Bench | accuracy |
|---|---|
| direct, team prompt | 30.4 |
| loop with rule memory | 19.6 |
| loop without rule memory | 22.1 |
| the same steps in one conversation (control) | 24.6 |
| free-form chain of thought | 6–7 (the model loops and does not finish) |

**Lesson.** The loop is worse than one call. Rules were usually true but several options satisfied them, so most items ended in a tie that a final direct-style call had to break. The verifier also accepted contradictory rules and sometimes wrote a verdict that disagreed with its own text. [`2026-12-10_cs598_cogsense_pilot30_results.md`, `2026-12-10_cs598_verifier_method_eval_plan.md`]

### A3. A code solver (rejected)
An image-processing tool measures every shape and a 60-line rule search solves about 94 % of RAVEN-style puzzles. Fed with the model's own readings instead of measurements it equals direct. **Lesson:** reasoning over correct attributes is easy; the model's perception of size and shade is the bottleneck. **Decision:** a code solver is not the project (the project is about the model's visual reasoning). The tool is kept only to produce ground truth for diagnosis. [`2026-12-10_cs598_symbolic_feasibility.md`]

### A4. v1: theory → verify → predict loop per puzzle family (`version2/`, `run.py --method v1`)
CogSense-Bench, all 1000: agents alone 32.4 against direct 35.3. Better on small families (KiVA 61.5 → 84.6), worse on matrices (25.7 → 15.2). Mixing the agents with the direct answer scored up to 38.0, but that is not agents doing the work, so it was ruled out. **Lesson:** the correct option passes 81 % of verified theories, but so do 4.5 options on average; the final pick is made on yes-probabilities that are all near 1. [`2026-12-10_version2_multiagent_results.md`]

### A5. v3: theories only eliminate, pairwise duels decide (`run.py --method v3`)
For each pair of options a Contraster states the difference and a Judge says which completion fits, in both display orders; round-robin.

| | direct | v3 |
|---|---|---|
| CogSense-Bench, 900 held-out | 35.0 | 39.0 (p = 0.024) |
| MaRs-VQA, 480 | 25.2 | 27.9 |
| RAVEN-140 | 42.9 | 22.9 |

**Lesson.** The gain is on concept-induction puzzles (Bongard type). On matrices the Judge is at chance (MaRs) or prefers the right option in only 71 % of pairs (RAVEN), which cannot win seven duels. v3 survives as the tie-break Judge. [`2026-12-11_duel_probes_and_plan_v3.md`, `2026-12-11_v3_results_and_issues.md`, `2026-12-11_v3_vcog_mars_raven_results.md`]

### A6. Why matrices fail: three measurements
1. **Direct does not use the grid.** With the grid image removed, direct scores higher (RAVEN 48.6 against 42.9; MaRs-VQA 36.2 against 25.5). It picks from the answer set.
2. **Reasoning in one call fails even with perfect perception.** True attribute values as text, whole puzzle in one call: 27.6. One attribute at a time with each candidate value checked separately: about 80.
3. **The model cannot name a level but can compare.** Naming a panel's size or shade: right 14–38 % of the time. Which of two grey patches is darker, one level apart: 93 %.

These three measurements are the basis of the final design. [`2026-12-11_matrix_probes_and_plan_v4.md`]

### A7. v4: describe → table → verify → select
- **MaRs-VQA (v4m):** one description per panel, a table, a Verifier call per candidate value, a Selector call. 60.4 on the 384 test items (direct 25.5). The first agents-only system to beat direct on matrices.
- **RAVEN (v4r):** single-shape puzzles read by comparing all pairs of panels and tallying; all other puzzles to the Judge. 27.1 on RAVEN-140 (direct 42.9). Pairwise size comparison across shape types was too unreliable, and only 14 of 140 puzzles were covered.

[`2026-12-11_v4_mars_raven_results.md`]

### A8. v5: the final systems
- **MaRs-VQA (v5m), 65.9.** Three changes found on the 96 development items: drop grey divider lines from the table (55.2 → 60.4), read Y-divided panels one place at a time on blanked-out views (→ 66.7), choose the option by adding up the Verifier's log-supports instead of a Selector call (→ 72.9 on development).
- **RAVEN (v5b), 63.6.** Route by layout from the Describer's output; crop each component; read size against drawn rings and shade against reference greys; add a Calculator and arithmetic Verifiers. Development rounds on 120 pool items: 50.8 → 60.0 → 69.2. A confirmation run on 247 untouched pool items gave 66.0 against 35.6 for direct.

[`2026-12-11_improvement_diagnosis_and_plan_v5.md`, `2026-12-11_v5_mars_results.md`, `2026-12-11_v5_raven_dev_results.md`, `2026-12-11_v5_raven_test_results.md`]

### A9. How much of the RAVEN result is benchmark knowledge?
The rings and greys of v5b were placed between the renderer's own levels. Two reduced versions, frozen and run once:

| RAVEN-140 | all | four covered layouts |
|---|---|---|
| direct / team direct | 42.9 / 51.4 | 40.5 / 51.4 |
| tuned marks | 63.6 | 82.4 |
| untuned, evenly spaced marks | 52.9 | 62.2 |
| no marks (panels compared with each other) | 46.4 | 50.0 |

Also tried: letting the model number all 16 panels itself from one image of the whole puzzle. That is no better than direct (19.0–27.6 on 58 development puzzles). **Lesson:** shade can be read without any reference (99 % of panel pairs ordered correctly). Size cannot: same-size shapes of different types are read as different. About half of the RAVEN gain rests on the tuning. [`2026-12-12_raven_reference_ablation.md`]

### A10. A check on the benchmark paper's own protocol
The VCog-Bench paper prints no prompt text and describes one generic system prompt for both benchmarks; its public repository has no evaluation code. Its benchmark-specific ingredient is fine-tuning on 960 MaRs-VQA training items (23.75 → 72.71 on MaRs-VQA, 29.27 → 31.96 on RAVEN). Our system uses per-benchmark prompts and views but no training. [`2026-12-12_vcog_paper_prompt_check.md`]

### A11. One generic system for both benchmarks
One script, one Describer prompt (position, shape, colour or grey word, size word), one Verifier prompt with a generic rule sentence, the support tally, the Judge for ties. No marks, routes, crops, places, vocabularies or Calculator.

| | direct | tuned system | generic |
|---|---|---|---|
| MaRs-VQA, 384 test | 25.5 | 65.9 | **56.0** |
| RAVEN-140 | 42.9 | 63.6 | **24.3** |

**Lesson.** The procedure itself carries over to MaRs-VQA with no benchmark-specific help (+30 points over direct). On RAVEN it is worse than direct: three size words and five grey words cannot carry RAVEN's levels, and the correct option's table row equals another option's in 69 of 140 puzzles. Asking for sizes and shades as numbers was worse still (the Describer dropped a field for two thirds of the objects). [`2026-12-12_generic_system_results.md`]

### A12. Reasoning on true attribute tables (text only)
To separate reasoning from perception completely, 1,050 RAVEN puzzles (all seven layouts) were written out as text from the generator's own attribute values. Answer sets were rebuilt so that the options alone carry no information (the original RAVEN options give 69 % without the puzzle).

| What the model is given (1,006 puzzles, chance 12.5) | accuracy |
|---|---|
| options only | 11.8 |
| the puzzle, one call | 25.4 |
| one call with free step-by-step reasoning | 31.8 |
| its own decomposition: it writes the rules, a second call applies them | 34.6 |
| attribute columns; it writes the rule of a column in words, then checks candidates against that sentence | 63.9 |
| attribute columns, no rule named; one candidate value per call | 83.7 |
| only the procedure: it names the attributes and builds its own table, then the same checks | 88.1 |
| attribute columns + rule families listed | 85.1 |
| attribute columns + rule families + Calculator | 97.2 |

**Lessons.**
- One call fails with perfect perception. One attribute and one candidate at a time works.
- The model does not need to be told the attributes or the rules. Listing the rule families adds nothing measurable (85.1 against 83.7, p = 0.24).
- It does need the procedure imposed from outside. Its own free decomposition fails, and free reasoning in one call is right 93 % of the time when it terminates but loops without an answer in two thirds of the puzzles (half with an 8,000-token budget).
- Asking it to put the rule into words hurts (63.9 against 83.7).
- Arithmetic is the one real reasoning gap; a Calculator call per row closes it (arithmetic columns 73 % → 98 %).

[`2026-12-12_reasoning_on_true_tables.md`]

### A13. Predict-then-match, a same-budget vote, and the proposal's loop on MaRs-VQA (2026-12-12, afternoon)

Three questions came up while the course report was written.

**"Is the Verifier's score needed? Why not let an agent work out the missing value and then look for it among the options?"** That is predict-then-match (`01_method.md` §1.6). On true tables it had already been tried on development puzzles and was close to candidate scoring (75.9 against 81.0 on 58 puzzles). On images it is far above direct answering on MaRs-VQA (48.4 against 25.5 / 29.9) but 17.5 points below the Verifier system; on RAVEN it reaches 55.7 with tuned marks (Verifier 63.6) and 54.3 with untuned marks (Verifier 52.9).

**Lesson.** Breaking the puzzle down is what lifts the model off chance; the plain "predict, then match" step is enough for that. Scoring each candidate value is a second, separate gain, and it is a gain in robustness: the Predictor writes a value that no option has in 15–27 % of the columns, and one wrong column sinks an option, while the Verifier's graded supports let a clear column outweigh a noisy one. With tuned marks on RAVEN the tables are clean enough for the Verifier's arithmetic check to pay off; with untuned marks they are not, and the two steps tie.

**"Is the gain just 42 times more calls?"** A majority vote over 42 sampled team-prompt direct answers scores 30.5 on MaRs-VQA, against 29.9 for one call; it changes 6 of 384 answers. So no. It is a weak control (letter-only answers barely vary), and the proposal's stronger controls (the same steps in one conversation, a vote over chain-of-thought answers) are still not run on the table pipelines.

**"Is the proposal's five-agent loop really worse than one call?"** Not on MaRs-VQA: 35.7 with rule memory and 35.9 without, against 25.5 and 29.9 for the two direct prompts. It is worse only on the CogSense-Bench matrix items (A2). It still ends in a tie for most puzzles (52 % and 84 %), and it is 13 points below predict-then-match and 30 below the Verifier system.

**Lesson.** The loop also predicts and then matches, but over whole images and with rules as free text. Spreading the *reasoning steps* over several agents is not what helps; decomposing the *puzzle* (one panel, one attribute at a time, into a table) is.

[`2026-12-12_predict_then_match_and_controls.md`]

## Part B. Design choices in the final system and the evidence for each

### Shared

| Choice | Why |
|---|---|
| One panel (or one crop) per perception call | A Describer shown a strip of several panels copies its earlier lines. |
| A table as the only interface between perception and reasoning | It makes every error traceable to a cell, and lets the reasoning be tested on perfect tables. |
| The Verifier checks one candidate value of one attribute per call | Whole puzzle in one call from a perfect table: 27.6. Per-attribute candidate checks: about 80. |
| The procedure is imposed by code; the model is not asked to plan it | On true tables the model's own decomposition scores 34.6 and free step-by-step reasoning loops in two thirds of the puzzles; the imposed procedure scores 84–97 (A12). |
| No rule has to be named for the Verifier | Without any rule list 83.7; with the families listed 85.1 (A12). The list is kept in the RAVEN image system but is not what makes it work. |
| Candidates come from the options, each checked in a separate context | The Verifier cannot rank candidates or count how often a value occurs, so the answer-set shortcut is impossible. A variant in which the model first names the rule, or writes a line per row before answering, was worse. |
| Only columns in which the options differ are checked | Other columns cannot change the answer. |
| Support from first-token log-probabilities | One-token answers are cheap and give a graded signal. Self-reported confidence in text was useless. |
| The Judge (v3) only for ties and uncovered layouts | Alone it does not beat direct on matrices, but there was no better tie-break. |
| No fallback to direct, no blending with it | The claim is about agents; blending hides which part works. |
| Development and test items kept apart; scripts frozen before one test run; paired exact McNemar tests with fixes and breaks | The direct baseline moves by several points between runs and prompts; only paired comparisons on the same items are trustworthy. |
| Two direct baselines, always named | The prompt format alone moves direct by 5–8 points. |

### MaRs-VQA

| Choice | Why |
|---|---|
| Grey divider lines never enter the table | The Describer sometimes listed them as objects: 33 development puzzles, 11 right. Dropping them: 55.2 → 60.4. |
| A Layout agent decides how panels are read | Y-divided panels need place-wise reading; free and sub-block panels are read better whole. On development items 51 of 59 Y puzzles were routed correctly and none wrongly. |
| Y panels read one place at a time on blanked-out views | In one call the model drifts in which sector it assigns an object to. Views 66.7; a red circle marking the place 65.6; one call with four fields 60.4; checking occupancy first 60.4; a generous disc view 49.0. |
| Four fixed place centres | Measured once on development panels. This is benchmark-specific geometry. |
| Answer by adding log-supports of each option's own values | The Selector saw only the single best value per column and lost information when the table was noisy. 66.7 → 72.9 on development. On the cleaner RAVEN tables the Selector call was kept. |
| Sizes ignored | The Describer's size words were inconsistent between panels. |
| Extra columns "which place holds the blue object" not used | No gain (71.9 against 72.9): with a noisy table, more columns add as many wrong votes as right ones. |

### RAVEN

| Choice | Why |
|---|---|
| Route from the Describer's position pattern in at least 15 of 16 panels | One misread panel should not change the route; two suggests a different layout. |
| Crop each component with a fixed box | Turns two-component layouts into two single-shape problems. Covered layouts went from 14 to 74 of 140 test puzzles. |
| Size by drawn rings, not by naming or pairwise comparison | Naming: about a quarter right. Pairwise across shape types: equal sizes called different up to 80 % of the time. Rings: 96 % of panels right. |
| Ring question on an erased view, two renderings, either may say yes | A ring drawn over the shape gave about 50 %. Erasing the inside makes it "is anything left?". The white rendering fails when a large part is left, the red-disc rendering when little is left; together 78–100 % on polygons. |
| Circles get a different question ("which is larger?") | The erased view fails on circles (18 %); the comparison is 97–100 %. |
| Size = 1 + the largest ring passed | Robust to a spurious "no" on a small ring. |
| Shade from a centre patch edge to edge with a grey, both orders | Side-by-side panels: 59 % for one-level differences. Edge-to-edge patches: 93 %. Both orders cancel the model's position bias. |
| Tie rule: support rounded to 4 decimals must exceed 0.5 | Two runs of one recipe differed by 5 points only because answers at exactly 0.5 were counted differently. |
| Marks between the renderer's levels | A mark that falls on a level turns that question into a coin flip. This is the benchmark-specific part; see A9 for what it costs to remove. |
| Calculator plus arithmetic Verifiers | The plain Verifier gets sum columns 48 % and difference columns 21 % right on true tables. |
| No "holds / does not hold" written by code | That is code deciding whether a rule holds. Cost: 2 points (65.7 → 63.6), and a thin margin for the Verifier (see `06_open_problems_and_next_steps.md`). |
| A value's support = the highest among its Verifiers | Each Verifier tests one family of rules; the right value needs only one to hold. |
| Outer shape of outer-plus-inner panels: type and size only | Its centre is covered by the inner shape, so no centre patch exists. |

## Part C. Things that did not work

- Rule-proposing loops on matrices (A2, A4), with or without memory, in one conversation or several.
- A holistic pairwise Judge on matrices (A5), also when given comparison sentences ("larger than the previous panel").
- Quoting a proposed rule to the Judge as "a first guess".
- Free-form chain of thought with this model.
- A describe-everything table for crowded RAVEN panels (2×2, 3×3 grids): 28.7 against 29.7 for the Judge on development items.
- Letting the model write the rule of a column in words and checking candidates against that sentence (A12): worse than asking only whether the rows share a rule.
- Letting the model decompose the puzzle itself, or reason freely in one call (A12).
- A fully generic Describer on RAVEN (A11); sizes and shades as numbers in one description line.
- Size comparison across shape types: four wordings, an overlay of the two shapes, a reference outline of the same shape type, "imagine the smallest circle that fits round each shape".
- The model numbering sizes and shades itself from one image of the whole puzzle.
- One Verifier per named rule family instead of the general Verifier (worse: such Verifiers reject true progression, sum and difference statements), and a yes/no "row checker" for sums.
- Renumbering untuned ladder values by rank within the puzzle (63.5 against 68.7 on development).
- Enlarging images further (`probes/resolution_probe.py`): 2× is used everywhere; beyond that, seeing that two near-identical options differ was not the bottleneck.
- Choosing CogSense variants on a 100-item development split: too small, the development gain was about four times the held-out gain.
