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

- **RAVEN-140** has been run with six frozen systems (Judge alone, first table pipeline, tuned marks, code-mark variant, untuned marks, no marks). All are reported. Each further variant run on it weakens it as a test set.
- **The RAVEN development pool has no untouched items left.** The 247-item confirmation set has been run with four frozen systems (tuned marks with and without the code mark, untuned marks, no marks), but only in aggregate; the per-puzzle errors of its grid-layout puzzles have not been inspected, so those 116 puzzles can still serve as a check for a grid-layout method if nobody looks at them first.
- **MaRs-VQA test (384)** has been run with the Judge, the earlier pipeline and the final system.
- A fresh RAVEN test set would have to be generated with the RAVEN generator; the benchmark release has only 560 items.

## 6.3 Open problems, largest first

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

11. **The proposal's controls were never run on the final system:** the same steps in one conversation, the structured chain-of-thought prompt, and a vote over as many sampled answers as the system makes calls. Without them the study shows what the decomposition achieves, not that independent contexts (as opposed to extra computation) are the cause. The team code has these methods (`cs598_cvh/src/baselines.py`, `pipeline.py`) for the first design only.
12. **Perception is hand-built per benchmark:** crop boxes, the four place centres, attribute vocabularies, rule lists, ring and grey positions. The pipeline shape, the general Verifier and the Judge are shared. A single prompt set that runs unchanged on both benchmarks has not been built or measured. For comparison, the benchmark paper uses one generic prompt for its zero-shot numbers and gets its high number by fine-tuning on the benchmark.
13. **One model.** Nothing was tried with a larger or a different model.
14. **Cost.** Tens to hundreds of calls per puzzle against one. Many ring and grey calls could be saved by a binary search over the ladder.
15. **Not done from the proposal:** the 60-item verifier-context ablation, bootstrap confidence intervals over source puzzles, accuracy by difficulty level (the release has no difficulty labels), and the two-reviewer audit of disagreements.

## 6.4 Engineering loose ends

- The final pipelines are standalone scripts under `version2/probes/`, not methods of `version2/run.py`. They read the Judge's answers from stored v3 runs instead of calling the Judge. Moving them into the harness (`--method v5`) with the Judge called directly would make one command per benchmark.
- `raven_devS.jsonl` has no builder script; the file itself is the definition.
- Cached reruns are slow (about 40 cached calls per second) because PNG encoding in `agentic/llm.py` sits behind one lock.
- `cs598_cvh/eval/score.py` fails on run folders that lack the `full` method; read `preds_*.jsonl` directly in that case.
- The team proposer writes prose before its JSON and is cut off in 10–23 % of calls at 1536 tokens.
- vLLM answers are not bit-identical between runs under concurrent load, even at temperature 0.
- The course report draft is not part of this repository.

## 6.5 Suggested order of work

1. Run the proposal's same-budget controls on MaRs-VQA with the final system (cheap, and the main gap in the argument).
2. RAVEN grid layouts, slot by slot, developed on the grid puzzles of `raven_devA`, checked once on the grid puzzles of the confirmation set.
3. MaRs-VQA ties and shape identity by comparison; then sub-block panels.
4. A generic size comparison, or an honest fallback: report the no-marks system with pairwise shade and no size column.
5. Move the pipelines into the harness and try a second model.

## 6.6 Practical advice

- Start by re-scoring the stored outputs (`03_reproduce.md` §3.2) and reading a few records: each line of an output file holds the whole table, the supports and the Describer's lines for one puzzle. Most questions about a failure can be answered from that line without running anything.
- To study perception, use the measured values in `out/raven_v5_truth_dev.json` and the scale-free check in `raven_v6_check.py`; to study reasoning, feed true tables through the Verifier (`raven_v5_verifier_probe.py`, `ruler_end2end.py truth`).
- A change that helps by one or two puzzles on 96 or 115 development items is noise. Only steps of several points held up on test items.
- Ask one question per call. Ask forced choices in both display orders. Prefer comparison to naming. These three habits account for most of what worked.
