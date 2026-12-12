# Where v4 loses points on MaRs-VQA and RAVEN, and plan v5 (2026-12-11, late evening)

Status: **diagnosis and development-only probes done; plan v5 below is awaiting the user's approval. Nothing in the frozen pipelines or the harness was changed. No test item (MaRs 384, RAVEN-140) was touched.**

Starting point: [2026-12-11_v4_mars_raven_results.md](2026-12-11_v4_mars_raven_results.md) (v4m 60.4 vs direct 25.5 on MaRs test; v4r 27.1 vs direct 42.9 on RAVEN-140).

Code and outputs of this session: `version2/probes/improve_2026-12-11/` (outputs in `out/`).

## 1. MaRs-VQA: the errors come from the Describer's table, not from the reasoning

All numbers on the 96 development items (`out/mars_v4m_dev_order_0.jsonl` of the frozen run, 55.2%).

| Group | Puzzles | Right |
|---|---|---|
| exactly one option fits every predicted value | 39 | 35 (90%) |
| no option fits every predicted value | 53 | 15 (28%, chance) |
| table is clean: no grey "object", same number of objects in all 12 panels | 37 | 30 (81%) |
| a grey divider line is listed as an object | 33 | 11 (33%) |
| number of objects differs between panels | 57 | 21 (37%) |

By panel layout (from the benchmark's option descriptions):

| Layout | Puzzles | Right |
|---|---|---|
| one object, two or three free objects, ring | 17 | 15 (88%) |
| three sectors (panel split by three rays; objects at top / left-bottom / right-bottom / centre) | 59 | 28 (47%) |
| 3 x 3 sub-blocks | 20 | 10 (50%) |

What goes wrong in the three-sector and sub-block layouts (seen in the failing items):
1. The grey Y-shaped divider is listed as one to three "gray line" objects, which shifts the reading-order slots.
2. Position words drift between panels ("center", "left", "bottom-left" for the same site), and position is not an attribute at all in the frozen variant, so options that differ only in position cannot be separated.
3. Groups of small dots or bars are listed one by one with a different count each time.
4. Fine shape names are not stable: the same shape is "circle with two notches" in a cell and "circle with three notches" in an option; arcs and nested shapes get different names.

Probe (`mars_v4m_variants.py`, env `DROP_GREY=1`): the frozen pipeline with grey lines left out of the table scores **60.4% on the development items (was 55.2%)**. One bookkeeping line; confirms point 1.

Not helpful: adding up the Verifier's supports per option instead of the Selector call (56.3% vs 55.2%).

## 2. RAVEN: the reasoning half is fine; size perception was the gap, and a fixed reference closes most of it

Single-shape puzzles, 58 CogSense development puzzles with measured truth (`ruler_end2end.py truth`): with correct type / size / shade levels the unchanged Verifier + Selector score **79.3%** (direct 27.6%). With the frozen pairwise levels: 43.1%. So the loss is perception.

A table has 16 panels and two level attributes; one wrong panel in a row or in the correct option usually breaks the puzzle, so per-panel accuracy has to be in the high nineties.

### 2.1 Reading a level against a fixed reference (`ruler_probe.py`, `circle_ring_probe.py`)

Code draws a fixed reference; the model answers one yes/no or forced-choice question per reference; code counts the answers. Code never looks at the puzzle's pixels.

| Attribute | View and question | Panel level right (58 puzzles, 928 panels) |
|---|---|---|
| shade, frozen v4r (pairwise + tally, rank levels) | – | 88.0% (rank) |
| shade, ladder of 9 reference greys, centre patch edge to edge with each, "which half is darker", both orders | | **89.2%** absolute level, 100% within one |
| size, frozen v4r (pairwise + tally) | – | 28.3% |
| size, thin red ring drawn on the panel, "does any part of the shape lie outside" (3 puzzles only) | | 50% |
| size, inside of the ring erased, "is any part of a shape visible outside the red circle" | right when the shape is inside (100%) and when it pokes out by one level (polygons 78–100%); fails when a large part is left (24%) and on circles (18%) | 52.5% |
| size, erased disc painted solid red, "is anything else drawn outside the red disc" | right when two or more levels beyond (94–100%); weak at one level (14–49%) | 42.3% |
| size, yes if either erased view says yes | polygons 78–100% in every case; circles 18–84% | 78.0% |
| size, circles only: ring drawn on top, "which is larger: the red circle or the shape with the black outline" | 97–100% in every case | 97.1% (273 circle panels) |
| **size, routed by the Reader's shape type (circle → ring question; others → the two erased views)** | | **96.0%** (whole 16-panel table right 63.8%, was 0%) |

Wordings that failed: "is the area outside the red circle completely empty" (always yes); "any black or grey marks just outside" (says yes on blank panels).

### 2.2 End to end on single-shape puzzles (development items)

| Set | n | direct | frozen v3 | v4r route (pairwise levels) | **reference levels** | vs direct |
|---|---|---|---|---|---|---|
| CogSense center_single (question wordings were tuned here) | 58 | 27.6 | 29.3 | 43.1 | **63.8 / 69.0** (two runs, see caveat 2) | 27 fixes / 6 breaks, p = 0.0003 |
| VCog RAVEN development, references spaced for CogSense | 75 | 17.3 | 18.7 | 30.7 | 38.7 | 19 / 3, p = 0.0009 |
| VCog RAVEN development, references placed between VCog's own levels | 75 | 17.3 | 18.7 | 30.7 | **41.3** | 22 / 4, p = 0.0005 |

Script: `ruler_single.py cogsense|vcog`. Ceiling with perfect perception on the CogSense set: 79.3%.

Why VCog is lower:
- VCog's RAVEN is rendered with **5 size levels and 5 greys** (0 / 64 / 128 / 192 / 255); CogSense's with 6 sizes and 10 greys. References spaced for one sit exactly on a level of the other (grey 126 against 128; rings at 23.5% and 38.5% of the side against sizes 23.5% and 38.5%), which turns those questions into coin flips. Matching the references raised shade agreement from 58.7% to 74.7%.
- The 75 include puzzles that are not truly one centred shape (the centre of the shape varies, std 5.7% of the side; type agreement 89.3%). The rings assume a centred shape. On RAVEN-140 the route is chosen by the Describer (14 puzzles), not by this list.
- VCog cells are cut from the grid image and carry border lines at their edges; a 3% white frame is painted over the edge before the ring questions.

### 2.3 Caveats

1. The four ring wordings were compared on the 58 CogSense puzzles and the reference positions were set from measured levels of development panels, so both development numbers are optimistic. The 247 untouched RAVEN pool items and RAVEN-140 are clean.
2. Two runs of the same recipe on the 58 puzzles gave 69.0% and 63.8%. They differ in 14 size and 4 shade values of 928, all answers at exactly 50% support (the two display orders cancel), counted differently by the two scripts. The tie rule has to be fixed before any frozen run.
3. Reference drawing is new under rule 2 (so far: crop, enlarge, side by side, paste, edge to edge). It needs the user's decision, as does placing the references per benchmark.
4. Only single-shape puzzles were probed: 14 of the 140 test puzzles.

## 3. Plan v5 (awaiting approval)

### MaRs-VQA (development 96, then the 384 test items once)

| Step | What | Why | Expected |
|---|---|---|---|
| M1 | Table hygiene: dividers never enter the table; a group of identical small objects becomes one entry with a count. | 33 puzzles list a divider and are 33% right; the probe already gives +5 points. | small, certain |
| M2 | Describe by site instead of by panel: a Layout agent names the layout (three sectors / 3 x 3 sub-blocks / free), code crops each site, the Describer answers "empty" or colour + shape for one site per call. The site is the slot, so position becomes an attribute. | Slot drift and missing position are the largest group of errors (57 puzzles with differing object counts, 37% right). | largest |
| M3 | Shape identity by comparison: where two site crops get different fine names (notch counts, arcs, nested shapes), a Comparer is asked "same shape or different", and code groups the answers into labels (the tally already approved for RAVEN). | Naming is unstable between panels; same/different judgments were 100% on RAVEN types. | medium |
| M4 | Tied options (step C of the earlier list): Comparer states the difference between the tied options, the Verifier checks that attribute. | 60 of 384 test puzzles tie and are 47% right. | medium |

Ceiling to expect: puzzles with a clean table are 81% right today, so roughly 70–75% overall if M1–M3 work; it is 60.4% now.

### RAVEN

| Step | What | Why |
|---|---|---|
| R1 | Single-shape route with reference levels (as probed), tie rule fixed, references placed between the benchmark's levels; clean check on single-shape puzzles from the 247 untouched pool items. | 41–64% against 31–43% on development items. |
| R2 | Two-component layouts (left / right, top / bottom, outer / inner; about 60 of 140): code crops each component, R1 runs per component, rings centred on the component. | Extends R1 from 14 to about 80 of the 140 puzzles. |
| R3 | Grid layouts (2 x 2, 3 x 3, outer + inner grid; about 60 of 140): Describer per grid slot (count and position from "empty or not"), R1's size / shade / type questions per occupied slot. | The rest of the benchmark; hardest and least certain. |
| R4 | Freeze; one run on RAVEN-140. | – |

Honest outlook for RAVEN-140: if R1 holds near 40–60% and R2 comes close to it, and grids stay near 25–30%, the whole benchmark lands around 35–40%, against 27.1% now and direct at 42.9% (team prompt 51.4%). Direct's score comes mostly from the answer set (options-only 48.6%), which the method may not use, so a clear win over direct on RAVEN-140 is not something this plan promises. Reporting options-only beside direct makes the comparison fair.

### Decisions needed from the user

1. May code draw fixed references (a ring; a reference grey) for the model to compare against? The model gives every answer; code only counts them.
2. May the reference positions be set per benchmark from development items (5 or 6 sizes, 5 or 10 greys)?
3. Order: MaRs steps M1–M3 first (cheaper, more certain) or RAVEN R1–R2 first?

## 4. Files

| File (`version2/probes/improve_2026-12-11/`) | What |
|---|---|
| `mars_v4m_variants.py` | frozen v4m plus `DROP_GREY=1`; output `out/mars_dev_dropgrey.jsonl` |
| `truth_sizes.py` | measured type / size / shade of the 58 CogSense single-shape puzzles (diagnostic) → `out/truth_cogsense_single.json` |
| `ruler_probe.py ring|mask|shade` | perception probes against fixed references; env `SCALE`, `WORD` (a, b, c, e) |
| `circle_ring_probe.py` | circle panels: "which is larger, red circle or shape" |
| `ruler_end2end.py ruler|truth` | reasoning half on the probe outputs or on measured levels (58 CogSense puzzles) |
| `ruler_single.py cogsense|vcog` | whole single-shape route with reference levels; env `REFS=vcog_unmatched` for the unmatched references |

Jobs ran through `probes/matrix_2026-12-11/probe.sbatch` with `CMD="../improve_2026-12-11/<script> ..."`; one job per GPU server.
