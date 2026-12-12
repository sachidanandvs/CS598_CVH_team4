# Why matrices fail, three probes, and plan v4 for MaRs-VQA and RAVEN (2026-12-11)

Status: **v4b approved (user: code may tally the Comparer's answers; no option-analyst agent). Step 2a passed, step 2b failed, step 2c is not clearly better (§9). Perception fixes were probed (§10); the fix plan in §11 is awaiting user approval.**

Context: v3 ties direct on MaRs-VQA (27.9 vs 25.2) and loses on RAVEN-140 (22.9 vs 42.9); see [2026-12-11_v3_vcog_mars_raven_results.md](2026-12-11_v3_vcog_mars_raven_results.md). The user wants better results on these two benchmarks because they are the ones named in the team proposal.

Probe code and outputs: `version2/probes/matrix_2026-12-11/`.

## 1. What the probes show

### 1.1 Direct does not use the puzzle grid (`blind_vcog.py`; baseline diagnostic on the test items)

| Benchmark | chance | direct (grid + options) | **options only (grid removed)** | pixel shortcut, no model |
|---|---|---|---|---|
| RAVEN-140 | 12.5 | 42.9 | **48.6** | 49.3 |
| MaRs-VQA, all 480 | 25.0 | 25.2 | **36.5** | 43.8 |
| MaRs-VQA, `md` distractors (240) | 25.0 | 25.8 | 46.2 | – |
| MaRs-VQA, `pd` distractors (240) | 25.0 | 24.6 | 26.7 | – |

- Removing the grid makes direct *better* on both benchmarks. Direct's RAVEN score comes from the answer set (the correct option is the one most like the other options), not from the pattern.
- On MaRs `pd` items, which are built to defeat that shortcut, every method is at chance: direct 24.6, options-only 26.7, v3 29.2.

### 1.2 Where the v3 Judge fails (`pair_by_attribute.py`; from existing traces, no calls)

Share of pairs in which the Judge prefers the correct option, by what separates the two options (from the benchmark's option descriptions):

| Difference between correct option and distractor | RAVEN-140 | MaRs-VQA |
|---|---|---|
| several attributes | 84.0% (399 pairs) | 50.4% (782) |
| colour / shade only | 67.6% (148) | 60.2% (314) |
| shape only | 62.9% (170) | 54.4% (57) |
| size only | 61.5% (143) | 50.0% (16) |
| position / layout only | 57.1% (21) | 47.1% (210) |
| too fine for the description | 54.1% (98) | 38.8% (49) |

- RAVEN: the Judge is good when the options differ a lot and weak when they differ in one attribute. In RAVEN every distractor is a one-attribute change of the answer, so those are the pairs that decide the question.
- MaRs: the Judge is at chance even when the options differ in several attributes. It is not inferring the rule at all.

### 1.3 The model reads differences far better than values (`comparer_probe.py`; 200 option pairs from the 420 unused RAVEN items, both orders)

Two single-shape panels side by side at 2×; the model fills three lines (type same/different, size larger/smaller/same, shade darker/lighter/same). Ground truth from the option descriptions.

| Question | Accuracy |
|---|---|
| Shade: which panel is darker (1-step to 4-step differences) | 100% (140/140) |
| Size: which shape is larger, 1-step difference | 87.5% (56/64) |
| Size: which shape is larger, 2- and 3-step differences | 98% (53/54) |
| Type: same or different | 100% (400/400) |
| Size reported "same" when only shade or shape differs | 83–84% |

Earlier measurement for comparison ([2026-12-10_cs598_symbolic_feasibility.md](2026-12-10_cs598_symbolic_feasibility.md)): when the model reads each panel's value on its own, size is right 14–33% of the time and shade 17–38%.

**So the model cannot say what size or shade a panel is, but it can say how two panels differ, almost always in the right direction.** No agent pipeline so far uses that: the team method and v1 ask for rules in words and check them panel by panel; v3 asks one holistic "which version fits" question.

## 2. Plan v4 for matrices: transcribe by comparison, then reason

The human process is the same: "bigger, bigger; same colour all along; so the last one is bigger again and the same colour".

| Agent | Input | Job |
|---|---|---|
| **Comparer** | two panels side by side, 2× | States how panel B differs from panel A, attribute by attribute, in a fixed vocabulary (type same/different; size larger/smaller/same; shade darker/lighter/same; count more/fewer/same; position same/moved). Run on the steps 1→2 and 2→3 of rows 1 and 2, on 1→2 of row 3, and on 2→candidate for every option. |
| **Rule proposer** | the Comparer's table for rows 1 and 2 (text) plus the row images | States, per attribute, the row rule and what the last step of row 3 must therefore be ("size: larger than panel 2; shade: same; type: a type not yet in the row"). |
| **Independent verifier** | fresh context: the rule and one complete row | Applies the rule to a row whose last panel is known and checks it against that row's actual last step, citing the cells. A rule that fails is sent back. |
| **Selector** | the requirement and each candidate's Comparer line | Says which candidates meet the requirement. Candidates that fail are eliminated. |
| **Judge (v3 duel)** | rows plus two candidates | Only for the options the Selector cannot separate. |

- These are the roles of the proposal (pattern proposer, independent verifier, selector that predicts the missing features before matching options, cited cells), built on comparisons instead of descriptions.
- Rule 1 holds: every conclusion comes from an agent; no direct call is used. Rule 2 holds: code only crops, pairs and enlarges panels and passes agent outputs on; it does not measure or decide anything.
- About 25–40 calls per RAVEN question, against 112 for v3.

### Steps (each on development items only; test items untouched until the freeze)

| Step | What | Development data | Keep if |
|---|---|---|---|
| 1 | Give the v3 Judge the Comparer's lines for the rows and the two candidates. Smallest change; tests whether comparison facts fix the one-attribute pairs. | 60 of the 420 unused RAVEN items | one-attribute pair accuracy rises clearly above 62–68% |
| 2 | Full pipeline: Rule proposer → Verifier → Selector, Judge for ties. | same 60, then a fresh 60 | beats step 1 and options-only on the fresh 60 |
| 3 | Panels with several shapes (left/right, nested, 2×2, 3×3): the Comparer is asked per component, plus count and position. | another slice of the 420 | no layout below the single-shape layouts by a wide margin |
| 4 | Freeze; one run on RAVEN-140. | – | – |
| 5 | MaRs-VQA: same pipeline with steps along rows and columns. Development on 16 of the 80 source puzzles (96 items); test on the other 384, and report all 480 as well. | 96 MaRs items | better than 25% on `pd` items |

### Honest expectations

- RAVEN: I expect a clear gain over v3 (22.9). Beating team direct (51.4) is possible but not likely to be easy, because direct gets most of that from the answer-set shortcut and v4 would get its score from the pattern. I would report options-only next to direct so that is visible.
- MaRs-VQA: lower odds. Its rules are harder (several features changing along rows and columns), GPT-4o is reported at 34% and o1 at 52%, and on `pd` items nothing we have is above chance. Any real gain there would be a result in itself.
- Not covered by this design: arithmetic rules on count and position.

## 3. Other options considered

| Option | Verdict |
|---|---|
| An "option analyst" agent that picks the option most like the others. | Would probably reach about 49 on RAVEN and 46 on MaRs `md` quickly. Not recommended as the method: it uses the answer set, not the puzzle, and the proposal's selector is designed to predict before seeing the options. The user's call. |
| Judge sees all options at once (option B of the earlier write-up). | Would recover the answer-set effect that pairs hide; same objection, and it cannot exceed direct by much. |
| More zoom, more samples, voting. | The resolution probe showed 3× adds nothing over 2×; voting does not fix a judgment that is at chance. |

## 4. Note on what the proposal commits to

The proposal asks a question ("can an independent verifier improve...?") and promises a controlled comparison: full system vs a one-conversation control with the same budget, direct, the structured chain-of-thought prompt and a vote, on MaRs-VQA (480) and RAVEN-140, with corrected-vs-overturned counts, a 60-item ablation and a 30-item audit. None of those runs exists on the two native benchmarks yet (only on CogSense Fluid-276). The three probes above already answer its analysis question (seeing vs testing vs applying): the obstacle is reading attribute values, not comparing or reasoning.

## 5. Caveats

- The Judge breakdown in §1.2 and the options-only numbers in §1.1 come from the test items in aggregate. They chose the direction of plan v4; all development of v4 uses the 420 unused RAVEN items and a MaRs development split.
- The Comparer probe covers single-shape panels only; multi-shape panels are untested.
- Option descriptions use five size words for six size levels, so some "same size" ground truth is inexact.

## 6. Step 1 result (2026-12-11): Comparer lines given to the v3 Judge

Development items only: 173 of the 420 unused VCog RAVEN items (120 random = `benches/vcog/raven_devA.jsonl`, plus the 53 other single-shape items = `raven_devS.jsonl`; 75 single-shape and 98 multi-shape in total). Code: `step1_facts_duel.py`, `step1_score.py`, `step1_comparer_check.py`; baseline runs `runs/vcog_ravendevA_v3`, `runs/vcog_ravendevS_v3`.

The Comparer answered five lines per pair of panels (count, type, size, shade, position) for the steps within rows 1–2, within row 3, and from row 3's panels to each option.

| 173 development items | v3 Judge (frozen) | Judge + Comparer lines + images | Judge, Comparer lines only |
|---|---|---|---|
| Gold beats a distractor, all 1211 pairs | 71.6% | 72.9% | 58.6% |
| – several attributes differ (398) | 82.4% | 84.7% | 72.9% |
| – shade only (244) | 63.5% | 69.3% | 58.2% |
| – shape only (224) | 73.7% | 73.2% | 50.0% |
| – size only (194) | 68.6% | 66.0% | 54.1% |
| Gold ranked first (round-robin) | 25.4% | 26.6% | 19.7% |
| Gold in top two | 50.3% | 49.1% | 38.2% |
| Gold ranked first, single-shape (75) | 18.7% | 25.3% | 14.7% |
| Gold ranked first, multi-shape (98) | 30.6% | 27.6% | 23.5% |

Top-1 with lines vs without: 16 fixes, 14 breaks, p = 0.86. **Keep-if test failed**: one-attribute pairs did not rise clearly above 62–68%.

For reference, direct on the same items: 35.3% overall, 17.3% on single-shape and 49.0% on multi-shape.

### Issues found

1. **Direction words cannot separate options on the same side.** Two options that are both "larger than panel 2" get the same line. Of option pairs whose descriptions differ in size, only 50% got different size lines; for shade, 63%.
2. **The count and position lines were wrong.** On single-shape panels both should always be "same"; count was "same" 63% of the time and position 6%. The type, size and shade lines were consistent with the option descriptions (contradictions: size 5.2%, shade 2.0%; type consistent 98.7%).
3. **Multi-shape panels got uninformative lines** ("mixed" for size or shade in about 20% of lines, type "different" in 90%).
4. **"The last step of row 3 repeats the last step of rows 1 and 2" is not how RAVEN works.** A perfect reasoner applying that to the lines would keep the gold option in only 62–66% of single-shape items and score about 25%. Many RAVEN rules put the same three values in every row in a different order.
5. **Harness bug, fixed:** one probe job crashed with a PIL error because the same image object was encoded by several threads at once. `agentic/llm.py` now takes a lock around PNG encoding (bytes unchanged, so cache keys are unchanged). The v3 runs were exposed to the same race but logged no errors.

## 7. Reasoning-ceiling check (diagnostic only, not a method)

`reasoning_ceiling.py`: the 58 single-shape RAVEN puzzles of CogSense, with every panel replaced by its code-measured type, size level and shade level as text (no images). Qwen3-VL-8B answers from text alone.

| Perfect perception given as text | Accuracy |
|---|---|
| Whole table in one call, answer with the letter | 27.6% |
| One attribute at a time (model writes the missing value), then a Selector call matches the options | **74.1%** |
| – missing value correct: type / shade / size | 93.1% / 79.3% / 63.8% |
| For comparison on these puzzles from images: direct 27.6%, v3 29.3% | |

- With perception solved, the model still cannot solve the puzzle in one step, but it can when the reasoning is split by attribute.
- The per-attribute step is imperfect (size 64%), which leaves room for a proposer–verifier loop on each attribute.
- So the method needs two things: **values per attribute** (levels, not step directions) and **one attribute at a time**.

## 8. Revised plan v4b (awaiting approval)

| Stage | Agent | Job |
|---|---|---|
| Perception | **Comparer** (the three-line version that scored 87–100% in §1.3) | For pairs of panels drawn from the 8 grid cells and 8 options: same or different type; larger / smaller / same size; darker / lighter / same shade. |
| Bookkeeping | code | Tallies the Comparer's answers into a relative level per panel and attribute ("size level 2 of 4"). It looks at no pixels and applies no puzzle rule. **This is a rule-2 question for the user**; the precedent is v3's round-robin, where code already counts the Judge's pairwise answers. |
| Reasoning | **Rule proposer**, per attribute | From the level table (text): states the row rule and the missing value. |
| | **Independent verifier**, fresh context | Checks the stated rule against rows 1 and 2 of the table, citing cells; a failed rule goes back to the proposer. |
| | **Selector** | Marks which options have the predicted value, per attribute. |
| Tie-break | **Judge** (v3 duel) | Only among options the Selector cannot separate. |

Steps, each on development items only:

| Step | What | Data | Keep if |
|---|---|---|---|
| 2a | Reasoning half on measured tables: add the verifier loop to the per-attribute step. Text only, minutes. | 58 CogSense single-shape puzzles | above 74.1%, size above 64% |
| 2b | Perception half: Comparer → levels. Check the levels against the option descriptions. | 75 single-shape development items | levels order options correctly in at least 85% of described differences |
| 2c | End to end on single-shape puzzles. | same 75 | clearly above v3 (18.7–25.3%) and direct (17.3%) |
| 3 | Multi-shape layouts: Comparer asked per component, plus count and position. | the 247 untouched pool items | – |
| 4 | Freeze; RAVEN-140 once. Then MaRs-VQA with its own development split. | – | – |

Expectations: on single-shape puzzles the ceiling with perfect perception is 74%; with comparison-based levels I expect well below that but well above the current 17–25%. Multi-shape layouts are about six in seven RAVEN-140 questions and are untested, and direct scores 49% on them through the answer set, so an overall win on RAVEN-140 depends on step 3.

## 9. v4b step 2 results (2026-12-11, single-shape puzzles only, development items)

User decisions before this step: code may tally the Comparer's pairwise answers into levels (bookkeeping only; fixed majority rule; no pixels, no rule, no prediction, no choice of option); no option-analyst agent.

### 9.1 Step 2a, reasoning half on measured text tables (58 CogSense single-shape puzzles): passed

Scripts: `step2a_reasoning.py`, `step2a2_reasoning_variants.py`. Every design works one attribute at a time and ends in the same Selector call.

| Design | true levels | rank levels |
|---|---|---|
| whole table, one call (§7) | 27.6% | – |
| R2: model writes the missing value | 75.9% | 65.5% |
| R3: Verifier picks a rule from a list, Predictor applies it | 60.3% | 62.1% |
| R4: one short line per row, then the value | 69.0% | 63.8% |
| **R5: each candidate value (the distinct values among the options) is put into row 3; an independent Verifier says whether all three rows follow one rule; best-supported value wins** | **81.0%** | **69.0%** |

- R5 on true levels gets the missing value right for type 100%, size 93.1%, shade 86.2%. It sees one candidate at a time and never how often a value occurs among the options, so it is not the answer-set shortcut.
- Rule mix in these puzzles: "third = first ± second" is 21 of 58 shade rules and about 13 of 58 size rules. Rank levels cannot represent it (shade accuracy on those rules 20–27% with ranks). This is a ceiling of ordinal perception.

### 9.2 Step 2b, perception half: failed

Scripts: `step2b_perception.py` (Reader for type; three-line Comparer on all 120 pairs of the 16 panels, one display order), `v4b_common.tally` (score = larger-than count minus smaller-than count; sort; a panel joins a level if called "same" as at least half of its members). Checked against measured values on the 58 CogSense puzzles.

| | Reader / Comparer answer right | truly same | one level apart | after tally: panel level right | whole table right |
|---|---|---|---|---|---|
| type | 100% | – | – | – | – |
| size | 68.7% | 84.9% | 30.5% | 36.5% | 1.7% |
| shade | 90.3% | 99.9% | 45.0% | 42.7% | 12.1% |

The Comparer calls most one-level differences "same". The earlier probe (§1.3) had measured steps between description words, which are coarser than one level.

### 9.3 Step 2c, end to end: not clearly better

Script: `step2c_end2end.py` (tally → R5 per attribute → Selector → frozen v3 Judge among options with identical table rows).

| Single-shape puzzles | n | direct | frozen v3 | **v4b** | v4b vs v3 |
|---|---|---|---|---|---|
| VCog RAVEN development items | 75 | 17.3 | 18.7 | **28.0** | 16 fixes / 9 breaks, p = 0.23 |
| CogSense RAVEN center_single | 58 | 27.6 | 29.3 | **24.1** | 7 / 10, p = 0.63 |

Selector alone, without the Judge tie-break: 32.0% and 31.0%. The gold option's table row is unique among the options in only 45% and 29% of puzzles.

## 10. Perception fixes probed (pairs with measured truth; `comparer_variants.py`, `comparer_size_variants.py`)

"Forced choice" = the model must answer 1 or 2, asked in both display orders; "same" is declared when the two orders do not agree clearly (|support − 0.5| < 0.25).

| Shade | truly same | one level apart | two or more |
|---|---|---|---|
| three-line Comparer (as run) | 100% | 52.0% | 97–100% |
| forced choice, panels side by side | 99.3% | 58.7% | 99–100% |
| **forced choice on the two centre patches placed edge to edge** | **97.3%** | **93.3%** | **100%** |

| Size | truly same | one level apart | two apart | three or more |
|---|---|---|---|---|
| same shape type, three-line Comparer | 99.2% | 43.3% | 90.8% | 98.3% |
| **same shape type, forced choice** | **87.5%** | **76.7%** | **100%** | **100%** |
| different shape types, three-line Comparer | 80.8% | 29.2% | 48.3% | 84.2% |
| different shape types, forced choice | 20.0% | 62.5% | 80.8% | 95.8% |
| different shape types, shapes drawn on top of each other (red / blue) | 46.7% | 50.0% | 65.8% | 75.8% |

- Shade is solved by showing the two fills edge to edge.
- Size is good between shapes of the same type and unreliable between different types: equal-size shapes of different types are called different 80% of the time under forced choice. In 42 of the 58 puzzles the type changes along the row, so most puzzles need cross-type size comparisons.

## 11. Issues and fix plan (awaiting approval)

Issues:
1. One-level shade differences missed: fix tested (edge-to-edge patches).
2. One-level size differences missed within a type: mostly fixed by forced choice (77%).
3. Size across different shape types: not solved.
4. "Third = first ± second" rules cannot be read from rank levels (about a third of shade rules, a fifth of size rules).
5. The frozen v3 Judge as tie-break lowered accuracy compared with the Selector alone (small numbers; needs a look).
6. Cost: both display orders and separate size / shade questions mean up to 480 small perception calls per puzzle; pairs can be pruned.
7. Scope: everything so far is single-shape puzzles, about one in seven RAVEN-140 questions. Multi-shape layouts and MaRs-VQA are untested.

Fix plan:
- **A.** Comparer v2: shade by edge-to-edge patches, size by forced choice, both orders; tally from the support values. Rerun steps 2b and 2c on the same two single-shape sets. Keep if end to end is clearly above v3 and direct on both.
- **B.** One more attempt at cross-type size (for example asking which shape would fit inside the other); if it fails, treat size as unknown between types and leave those options to the Judge.
- **C.** Only if A passes: multi-shape layouts by cropping each component (left / right, top / bottom, inner / outer, grid slots), then a frozen run on RAVEN-140, then MaRs-VQA with its own development split.

Outlook: with A, single-shape puzzles may reach roughly 40–50% (now 17–29%); the perfect-perception ceiling with rank levels is 69%. An overall win on RAVEN-140 still depends on C.
