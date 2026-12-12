# 6. Open problems, next steps, and how to work on this project

## 6.1 Rules of the project (keep them)

**On the method**

1. The answer comes from the agents. No fallback to the direct call, no blending with its probabilities. Direct is a baseline only.
2. Code may change what the model sees, never what it concludes. Allowed: crops, enlargement, blanking, fixed drawn marks, side-by-side layout, parsing answers into a table, counting or adding up the model's answers by a rule fixed in advance. Not allowed: measuring attributes from pixels, deciding whether a rule holds, predicting a value, picking an option.
3. No answer-set shortcut: no call may pick the option that looks most like the other options.
4. The offline measuring tool (`cs598_cvh/symbolic/`) is for ground truth and diagnosis only.

**On evaluation**

5. Choose every variant on development items. Freeze the script. Run it once on test items. Report that run.
6. Compare systems on the same items with paired exact McNemar tests; give fixes and breaks.
7. Name the direct prompt in every comparison. Follow a published baseline's protocol exactly; any change to its prompt or decoding is "our method".
8. Never report one score that mixes two methods. If a method does not cover a whole benchmark, say what happens to the rest (here: grid layouts go to the Judge).
9. After a test run, write down the issues. Do not tune on test results.

## 6.2 What has been used up

- **RAVEN-140** has been run with seven frozen systems (Judge alone, first table pipeline, tuned marks, code-mark variant, untuned marks, no marks, the generic system). All are reported. Each further variant run on it weakens it as a test set.
- **The RAVEN development pool has no untouched items left.** The 247-item confirmation set has been run with four frozen systems (tuned marks with and without the code mark, untuned marks, no marks), but only in aggregate; the per-puzzle errors of its grid-layout puzzles have not been inspected, so those 116 puzzles can still serve as a check for a grid-layout method if nobody looks at them first.
- **MaRs-VQA test (384)** has been run with the Judge, the earlier pipeline, the final system and the generic system; on 2026-12-12 also with predict-then-match, the same-budget vote (two temperatures) and the proposal's loop (two variants).
- **RAVEN-140 and the confirmation set** were each run twice more on 2026-12-12 (predict-then-match with tuned and with untuned marks); the confirmation set also with team-prompt direct.
- **The text-only study** used puzzles 0–169 of each layout's 2,000-puzzle test file; the rest, and the train and validation files, are untouched.
- A fresh RAVEN test set would have to be generated with the RAVEN generator; the benchmark release has only 560 items.

## 6.3 What the data support, and what they do not

**Supported**
- Decomposing the puzzle into a table is what lifts the model off chance on MaRs-VQA, even with the plainest reasoning step (predict-then-match 48.4 against 25.5 / 29.9); scoring candidate values adds robustness to errors in the table (65.9).
- Spreading reasoning steps over agents without a table is not enough (the proposal's loop: 35.7 on MaRs-VQA).
- With correct attribute values, the model solves RAVEN puzzles when it checks one attribute and one candidate at a time (84 % with no hints, 88 % when it also builds the table itself, 97 % with a Calculator), against 25 % in one call.
- It does not need to be told the attributes or the rules.
- The same procedure on images, with no benchmark-specific help, lifts MaRs-VQA from 25.5 % to 56.0 %.
- On RAVEN images the limit is the perception of fine size and shade levels, not rule reasoning.
- Direct answering on RAVEN is mostly the answer set, on images and in text.

**Not supported**
- That the model organises the procedure itself. Its own decomposition scores 35 %, and its free step-by-step reasoning, though right 93 % of the time when it ends, loops without an answer in most puzzles. The procedure is imposed by code.
- Anything about MaRs-VQA reasoning with perfect perception: MaRs-VQA has no generator metadata, so there is no true-table experiment for it.
- That the gain comes from independent contexts as such. One same-budget control exists (a vote over 42 direct answers on MaRs-VQA: 30.5, no gain), but it is weak; the same steps in one conversation and a chain-of-thought vote were not run on the image systems.
- That the model shows human-like visual cognition. Accuracy stays below the human figures, and which attributes to read, where to look and which rules to test are supplied by the decomposition.
- "At least twice the direct score" for predict-then-match: it is 1.9 times the benchmark-prompt direct on MaRs-VQA and far less on RAVEN.
- Generality beyond one model and these two benchmarks.

## 6.4 Open problems, largest first

### RAVEN

1. **Grid layouts are the whole remaining gap.** 66 of 140 test puzzles (2×2, 3×3, outer shape with an inner grid) have no perception route and are answered by the Judge at 42.4 %, below both direct prompts. A first attempt (one description per panel, then a table of counts, positions and types) did not beat the Judge on development items. *Idea not yet tried:* read one grid slot at a time ("empty or shape"), then ask the single-shape questions per occupied slot, with count and position as columns.
2. **Size needs a reference tuned to the renderer.** Untuned marks cost 11 points overall, no marks 17. The model has no stable notion of "same size" across shape types. *Not yet found:* a size question that works across types without drawn marks. Shade already works without any reference, so the no-marks variant could use pairwise shade today.
3. **The arithmetic check is fragile without the code mark.** On RAVEN-140 the two best candidates of a size or shade column are within 0.05 of each other in 31 of 189 columns (9 with the mark). *Idea:* a separate one-token call per row, "Is 3 the same number as 4?", which keeps the comparison with the model.
4. **Outer + inner panels** are the weakest covered layout (70.6 %): the outer shape's fill is not read, inner shapes are small, and some puzzles with an off-centre inner shape are routed here.
5. **Type progressions that wrap round** (triangle … circle and back) account for most remaining Verifier errors on development items.

### MaRs-VQA

6. **3×3 sub-block panels: 48.7 % on 115 test items.** They are still read with one description per panel: objects overflow cells, groups of bars are listed one by one, position is not in the table.
7. **Tied options: 53 test puzzles at 43 %.** Options that differ in a detail the Describer does not name (a notch count, an arc against a half circle) get identical rows. *Idea:* compare the tied options with each other, name the differing place, then ask same/different questions between panels for that place instead of relying on names.
8. **Fine shape names are unstable between panels** of one puzzle. Same remedy: identity by same/different comparison plus a tally.
9. **Large single objects are cut into pieces** by the four place views.
10. **Sizes are ignored.**

### Both, and the study as a whole

11. **Most of the proposal's controls are still not run on the final system.** Done on 2026-12-12: a vote over as many sampled direct answers as the MaRs-VQA system makes calls (30.5, no gain; `05_results.md` §5.9). Not done: the same steps in one conversation, the structured chain-of-thought prompt, a vote over chain-of-thought answers, and any control on RAVEN. The team code has these methods (`cs598_cvh/src/baselines.py`, `pipeline.control`), but they were written for the proposal's loop, not for the table pipelines.
12. **The tuned systems' perception is hand-built per benchmark:** crop boxes, the four place centres, attribute vocabularies, ring and grey positions. The generic system (one prompt set for both) keeps most of the MaRs-VQA gain and fails on RAVEN. What is missing is a *generic* way to read fine graded attributes: comparison between panels works for shade, not for size. For comparison, the benchmark paper uses one generic prompt for its zero-shot numbers and gets its high number by fine-tuning on the benchmark.
12b. **The procedure is imposed.** On true tables the model follows "one attribute, one candidate at a time" well but cannot run it by itself. An agent that plans and keeps to such a procedure (a controller model, or a larger model) is untested.
12c. **No true-table experiment for MaRs-VQA**, and the balanced answer sets of the RAVEN text study vary only type, size and shade.
13. **One model.** Nothing was tried with a larger or a different model.
14. **Cost.** Tens to hundreds of calls per puzzle against one. Many ring and grey calls could be saved by a binary search over the ladder.
15. **Not done from the proposal:** the 60-item verifier-context ablation, bootstrap confidence intervals over source puzzles, accuracy by difficulty level (the release has no difficulty labels), and the two-reviewer audit of disagreements.

## 6.5 Engineering loose ends

- The final pipelines are standalone scripts under `version2/probes/`, not methods of `version2/run.py`. They read the Judge's answers from stored v3 runs instead of calling the Judge. Moving them into the harness (`--method v5`) with the Judge called directly would make one command per benchmark.
- `raven_devS.jsonl` has no builder script; the file itself is the definition.
- Cached reruns are slow (about 40 cached calls per second) because PNG encoding in `agentic/llm.py` sits behind one lock.
- `cs598_cvh/eval/score.py` fails on run folders that lack the `full` method; read `preds_*.jsonl` directly in that case.
- The team proposer writes prose before its JSON and is cut off in 10–23 % of calls at 1536 tokens.
- vLLM answers are not bit-identical between runs under concurrent load, even at temperature 0.
- The course report is not part of this repository. Its terms differ from the ones used here; the mapping is in `05_results.md` §5.1.
- The predict-then-match scripts carry "v7" in their file names, like the generic system; they are unrelated (`02_code_map.md` §2.1).

## 6.6 Suggested order of work

1. Run the remaining same-budget controls on MaRs-VQA with the final system (the direct-answer vote is done; a single-conversation version of the table pipeline and a chain-of-thought vote are not).
2. RAVEN grid layouts, slot by slot, developed on the grid puzzles of `raven_devA`, checked once on the grid puzzles of the confirmation set.
3. MaRs-VQA ties and shape identity by comparison; then sub-block panels.
4. A generic size comparison, or an honest fallback: report the no-marks system with pairwise shade and no size column.
5. Move the pipelines into the harness and try a second model.

## 6.7 Practical advice

- Start by re-scoring the stored outputs (`03_reproduce.md` §3.2) and reading a few records: each line of an output file holds the whole table, the supports and the Describer's lines for one puzzle. Most questions about a failure can be answered from that line without running anything.
- To study perception, use the measured values in `out/raven_v5_truth_dev.json` and the scale-free check in `raven_v6_check.py`; to study reasoning, feed true tables through the Verifier (`raven_v5_verifier_probe.py`, `ruler_end2end.py truth`).
- A change that helps by one or two puzzles on 96 or 115 development items is noise. Only steps of several points held up on test items.
- Ask one question per call. Ask forced choices in both display orders. Prefer comparison to naming. These three habits account for most of what worked.
