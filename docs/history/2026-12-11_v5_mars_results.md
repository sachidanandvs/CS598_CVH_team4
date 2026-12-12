# Plan v5 on MaRs-VQA ("v5m"): development and the frozen test run (2026-12-11, night)

Status: **v5m frozen and run once on the 384 untouched test items: 65.9% (v4m 60.4%, direct 25.5%). Issues and next steps in §5–§6, awaiting the user.**

Background and diagnosis: [2026-12-11_improvement_diagnosis_and_plan_v5.md](2026-12-11_improvement_diagnosis_and_plan_v5.md). The user approved the plan on 2026-12-11 ("go ahead with what you think is best").

Code: `version2/probes/improve_2026-12-11/mars_v5.py` (development, env switches), frozen copy `mars_v5m_frozen_2026-12-11.py` (read-only). Outputs in `out/`.

## 1. Headline

| MaRs-VQA | n | direct | team direct | frozen v3 | v4m | **v5m** | v5m vs v4m (fixes / breaks) | v5m vs direct |
|---|---|---|---|---|---|---|---|---|
| **test, untouched** | 384 | 25.5 | 29.9 | 27.6 | 60.4 | **65.9** | 46 / 25, p = 0.017 | 182 / 27, p = 2e-29 |
| test, `pd` | 192 | 25.0 | 24.5 | 28.1 | 66.7 | **74.0** | 25 / 11, p = 0.029 | 103 / 9 |
| test, `md` | 192 | 26.0 | 35.4 | 27.1 | 54.2 | **57.8** | 21 / 14, p = 0.31 | 79 / 18 |
| development (variants chosen here) | 96 | 24.0 | 31.2 | 29.2 | 55.2 | 72.9 | 21 / 4 | 51 / 4 |

Exact McNemar tests, paired on the same items. v5m against team direct on the test items: 167 / 29, p = 9e-25.

## 2. What v5m does

| Agent | Job |
|---|---|
| Layout agent | Sees three panels of the puzzle (two cells, one option): do thin grey lines split the panel like a Y, form a 3 x 3 grid, or are there none? Majority of the three answers. |
| Describer, sector panels (Y) | The panel has four fixed places: top, bottom-left, bottom-right sector and the centre. One call per place: code blanks everything that is nearer to another place (fixed geometry, no pixel reading) and the model answers "empty" or "number colour shape" (two entries if one object sits inside another). |
| Describer, other panels | As v4m: one call per panel, objects numbered in reading order; grey lines are left out of the table. |
| bookkeeping (code) | One column per place (or object) and attribute: how many, colour, shape. |
| Verifier | Unchanged: for every column in which the options differ, each option value is put into row 3 and an independent call says whether all three rows follow one rule (P(yes)). |
| Selection | New: code adds up, for each option, the Verifier's log-support of that option's own values over the checked columns; the best total is the answer. Replaces the Selector call, which only saw the single best value per column. |
| Judge (frozen v3) | Only for options with identical table rows. |

About 42 calls per puzzle; the 384-item run took 5 minutes.

## 3. Development (96 items): what was tried

| Variant | Development % | Sector puzzles (51) |
|---|---|---|
| frozen v4m | 55.2 | 43.1 |
| v4m, grey divider lines left out of the table | 60.4 | – |
| sector panels: one call per panel with one field per place | 60.4 | 52.9 |
| sector panels: red circle drawn round the place on the whole panel | 65.6 | 62.7 |
| **sector panels: one blanked-out view per place** | 66.7 | 64.7 |
| – border moved 8 / 14 px towards the place | 62.5 / 66.7 | 56.9 / 64.7 |
| – only if a check of the innermost 18 px says the place is occupied | 60.4 | 52.9 |
| – generous disc view, "what sits in the middle" | 49.0 | 31.4 |
| – plus one column per colour saying at which place that colour sits | 63.5 | 58.8 |
| **blanked-out views + selection by adding up the Verifier's supports (frozen)** | **72.9** | 74.5 |
| – same, plus the per-colour place columns | 71.9 | 72.5 |

Differences of one or two points between variants are one or two puzzles; only the two bold steps are clear. Eleven variants were compared on 96 items, so the development number is optimistic; the test number is the one to report.

Site occupancy against the benchmark's option descriptions (185 option panels of sector puzzles): field-per-place 48.6% exactly right, red circle 54.1%, blanked-out views 63.8%. The check under-counts for groups of dots, which the key places differently.

## 4. Checks on the test run

| | n | v5m | v4m | direct |
|---|---|---|---|---|
| sector layout (by the key) | 158 | 65.8 | 57.0 | 26.6 |
| 3 x 3 sub-block layout | 115 | 48.7 | 45.2 | 25.2 |
| free layout (one to three objects, rings) | 111 | 83.8 | 81.1 | 24.3 |
| routed to the site views by the Layout agent | 134 | 64.9 | 56.7 | 29.1 |
| routed to the panel Describer | 250 | 66.4 | 62.4 | 23.6 |

- Layout agent against the key: 129 of 158 sector puzzles routed to site views, 29 not (most have no drawn divider and three objects close together, which the panel Describer handles); 5 of 226 other puzzles routed to site views.
- Tied puzzles: 53, of which 23 right (43%). Untied: 230 of 331 right (69%).
- When exactly one option equals every single best value (160 puzzles), it is the correct one in 151 (94%).
- Answer letters balanced (A 90, B 92, C 99, D 103; gold A 101, B 97, C 92, D 94).

## 5. Issues

1. **3 x 3 sub-block puzzles are the weakest group: 48.7% on 115 test items (30% of the test set, 21% of development).** They still use the panel Describer; objects overflow the cells, groups of bars are listed one by one, and position is not in the table.
2. **Ties: 53 test puzzles at 43%.** 46 of them are in the panel-Describer route. `md` items (57.8%) suffer most: their distractors differ in details the Describer does not name.
3. **Fine shape names are unstable** (notch counts, "arc" against "half circle") between panels of one puzzle; the plan's step M3 (identity by same/different comparison) was not built.
4. **Large objects break the site views.** A single large object in the middle is cut into pieces across the four views. Nine development puzzles have one object per panel and were still mostly right, but the reading is wrong.
5. **Sizes are still ignored.**
6. **The site centres (four points in a 224-px panel) were measured on development panels** with a diagnostic script, like the RAVEN references.
7. **Selection is now a code tally of the Verifier's answers**, not an agent call. It is the same kind of bookkeeping as adding up the Judge's duels, but it is a change to how the answer is formed and should be stated in any write-up.
8. **Per-colour place columns did not help** although they make moving-object rules readable; with a noisy table more columns add as many wrong votes as right ones.
9. **Development and test differ in layout mix** (sector 61% against 41%), so development over-weights the part that improved most.
10. **Probe-style code** as before: the Judge's answers are read from the v3 run.

## 6. Proposed next steps (not started)

| # | Step | Why |
|---|---|---|
| A | Sub-block layout: site views per grid cell with a rule for objects that span cells, plus position columns. | 115 test puzzles at 48.7%; the largest remaining group. |
| B | Shape identity by comparison (M3): same/different questions between site crops, tallied into labels. | Unstable fine names; `md` items. |
| C | Tied options (M4): compare the tied options, name the differing place, verify that place by identity labels. | 53 puzzles at 43%. |
| D | The proposal's controls on MaRs (one-conversation control, chain-of-thought, vote with the same number of calls) and moving v5m into `run.py`. | Still missing from earlier. |

## 7. How to reproduce

```
cd CS598_cvh/version2
CMD="../improve_2026-12-11/mars_v5m_frozen_2026-12-11.py test ../improve_2026-12-11/out/mars_v5m_test.jsonl h100a" \
  PERC=views OBJCOL=0 TALLY=1 MARGIN=0 QWORKERS=6 CWORKERS=32 sbatch --export=ALL probes/matrix_2026-12-11/probe.sbatch
# paired report against v4m / direct / team direct
python probes/improve_2026-12-11/mars_v5_report.py probes/improve_2026-12-11/out/mars_v5m_test.jsonl probes/matrix_2026-12-11/out/mars_v4m_test_order_0.jsonl
```

Development variants: `mars_v5.py dev out/<name>.jsonl h100a` with env `PERC=slots|views|mark|gate|disc`, `MARGIN`, `OBJCOL`, `TALLY`. All calls are cached.
