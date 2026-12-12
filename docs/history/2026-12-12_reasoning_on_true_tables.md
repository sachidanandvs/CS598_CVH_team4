# Reasoning on true attribute tables, text only: how much structure does the model need? (2026-12-12, afternoon)

Status: **frozen scripts, one run each on 1,050 test puzzles. With perfect perception and shortcut-free answer sets, one call scores 25.4%, the model's own free decomposition 34.6%, and one-attribute-at-a-time checking 83.7% with no hints, 88.1% when the model also builds the table itself, 97.2% with rule families listed and a Calculator. Issues in §6.**

These are steps 1 and 3 of the three steps the user approved on 2026-12-12 at 13:25. Step 2 (one generic image system for both benchmarks) is in [2026-12-12_generic_system_results.md](2026-12-12_generic_system_results.md): MaRs-VQA 56.0% (direct 25.5%), RAVEN-140 24.3% (direct 42.9%).

**Why this experiment.** The image systems leave two objections open: their perception is tuned per benchmark, and we (not the model) decided which attributes exist and which rules to consider. Here perception is removed altogether: every panel is written out from the RAVEN generator's own attribute values, so no rendering, crop, ring or vocabulary is involved. What is varied is how much structure the model is given.

Code: `version2/probes/reasoning_2026-12-12/` — `raven_meta.py` (reads the generator metadata), `reasoning_text.py` and its frozen copy `reasoning_text_frozen_2026-12-12.py`, `reasoning_text_E.py` and `reasoning_text_E_frozen_2026-12-12.py`, `reasoning_report.py`. Outputs in `out/`. Server: h100a only.

## 1. Data

- Public RAVEN release with generator metadata: Hugging Face dataset `HuggingFaceM4/RAVEN`, test split, one parquet per layout (7 layouts × 2,000 puzzles), downloaded to `CS598_cvh/data_raven_hf/` (about 410 MB; images in the files are never read). The XML metadata gives, for all 16 panels (8 grid cells, 8 options), every shape's type, size, colour and place, and the rule of every attribute.
- Development: puzzles 0–19 of each layout (140). Test: puzzles 20–169 of each layout (1,050). The script was frozen before any test puzzle was run.
- **Panel text**, per component: `number N, positions p,q, type T, size S, shade C` (number and positions only for grid components; size shown as level 1–6, shade 0–9; a component whose shapes differ is written `2+2+5`). Checked on 1,400 puzzles: every Arithmetic rule holds as plain "third = first ± second" in this text (size, shade, number) or as set union / difference (positions).
- **Two answer sets.**
  - *Original*: the release's 8 options. RAVEN's distractors each change one attribute of the answer, so the answer is the most typical option.
  - *Balanced*: options rebuilt in the style of I-RAVEN's attribute bisection tree. Three rule-governed attributes of the answer each get one wrong value; the 8 options are all combinations, shuffled. Every value occurs in exactly half of the options. (Two attributes when only two are available; 44 of 1,050 puzzles with fewer are skipped.) Only type, size and shade are varied, so number and position rules are tested only by the original sets. This is our own re-implementation, not the official I-RAVEN files.

## 2. Conditions

All see the same text and answer the same 8-way multiple choice.

| | Condition | What the model is given | Calls |
|---|---|---|---|
| A0 | options only | the 8 options, no puzzle rows | 1 |
| A | one call | puzzle rows + options, "answer with the letter" | 1 |
| Acot | one call with reasoning | same, "work through the attributes, then `Answer: X`", 2,500 tokens | 1 |
| D | the model's own decomposition (the proposal's design in text form) | a Proposer writes one rule per attribute in its own words; a Predictor in a fresh context reads the puzzle and those rules and describes the missing panel; a Selector matches it to an option | 3 |
| C | columns given, rule written by the model | a Rule-writer sees rows 1–2 of one column and states the rule in a sentence; a Checker says per candidate value whether row 3 follows that sentence | per column |
| C0 | columns given, **no rule list** | per column and candidate value: "do all three rows follow one common rule?" | per candidate |
| E | **nothing given but the procedure** | an Attribute-namer lists the attributes from the puzzle text; an Extractor reads each attribute's value from one panel at a time (the model's own table); then C0's check on that table, with the column named only by the model's own word; numeric columns also get the two arithmetic checks with the Calculator | per candidate |
| B | columns + rule families + Calculator (the reasoning stage of our image systems) | C0's check with the rule families listed in the prompt, plus the two arithmetic Verifiers (no code mark) | per candidate |

For C, C0, E and B the option is chosen by the fixed tally (sum over checked columns of log support of the option's own values). `B_noarith` and `E_noarith` are the same runs scored without the arithmetic Verifiers.

## 3. Test results (one run of the frozen scripts; chance 12.5%)

### Balanced answer sets (no answer-set shortcut), 1,006 puzzles

| Layout | n | A0 | A | Acot | D | C | C0 | E | B_noarith | B |
|---|---|---|---|---|---|---|---|---|---|---|
| one centred shape | 150 | 13.3 | 24.0 | 80.0 | 52.7 | 59.3 | 78.7 | 88.0 | 77.3 | 94.7 |
| 2×2 grid | 131 | 7.6 | 21.4 | 35.9 | 34.4 | 53.4 | 77.9 | 91.6 | 77.9 | 96.9 |
| 3×3 grid | 125 | 12.0 | 19.2 | 23.2 | 30.4 | 60.8 | 79.2 | 84.8 | 80.0 | 96.0 |
| left + right | 150 | 15.3 | 22.0 | 11.3 | 20.7 | 66.0 | 82.0 | 94.7 | 85.3 | 97.3 |
| top + bottom | 150 | 11.3 | 26.7 | 10.7 | 25.3 | 60.7 | 86.0 | 73.3 | 84.0 | 96.7 |
| outer + inner | 150 | 10.0 | 30.0 | 40.7 | 45.3 | 71.3 | 92.7 | 93.3 | 94.0 | 100.0 |
| outer + inner 2×2 grid | 150 | 12.7 | 33.3 | 20.0 | 32.7 | 74.0 | 88.0 | 90.7 | 95.3 | 98.7 |
| **all** | 1006 | **11.8** | **25.4** | **31.8** | **34.6** | **63.9** | **83.7** | **88.1** | **85.1** | **97.2** |

Paired exact McNemar (fixes / breaks): B vs A 724 / 2; C0 vs A 604 / 18; E vs A 646 / 16; E vs D 570 / 32; D vs A 200 / 108 (p = 2e-07); Acot vs A 222 / 158 (p = 0.001); C0 vs C 240 / 41; B vs C0 148 / 12; B vs B_noarith 132 / 10; **B_noarith vs C0 69 / 55 (p = 0.24)**; B vs E 97 / 5; E vs E_noarith 104 / 6 (E_noarith 78.3). All unmarked p < 1e-20.

### Original RAVEN answer sets, 1,050 puzzles

| | A0 | A | Acot | D | C | C0 | E | B_noarith | B |
|---|---|---|---|---|---|---|---|---|---|
| **all** | **69.1** | **73.4** | 28.1 | 67.9 | 49.1 | 77.8 | 81.6 | 78.0 | **90.8** |

A vs A0 155 / 110 (p = 0.007); B vs A 237 / 55 (p = 4e-28); C0 vs A 193 / 147 (p = 0.015); E vs A 215 / 129; D vs A 114 / 172. By layout in `reasoning_report.py test original`.

### Best-supported value is the correct value, by the generator's rule for the column (balanced sets)

| Condition | Constant | Progression | Distribute three | Arithmetic |
|---|---|---|---|---|
| C (rule written by the model) | 92.9 | 89.1 | 88.7 | 68.1 |
| C0 (no rule list) | 100.0 | 94.6 | 99.9 | 73.3 |
| B without arithmetic Verifiers | 100.0 | 98.4 | 99.5 | 71.1 |
| B | 100.0 | 98.0 | 99.2 | 97.6 |

(n = 813 / 816 / 842 / 457 columns.)

### Other measurements

- **Acot:** no final answer within 2,500 tokens in 662 of 1,006 puzzles (balanced) and 739 of 1,050 (original). Among those that finish: 93.0% and 94.9% right. On the development puzzles with an 8,000-token budget: 60 of 126 finish (93.3% right), 44.4% overall; the unfinished ones repeat "Wait — perhaps …" until the budget ends.
- **E, the model's own table:** it names 6.1 attributes per puzzle (5.6 true columns); 87.1% of true columns are reproduced exactly; every true column is reproduced in 78.7% of puzzles (balanced).

## 4. What it shows

1. **One call fails with perfect perception.** With no answer-set shortcut, the whole puzzle in one call scores 25.4%. On the original answer sets the same call scores 73.4%, but the options alone, with no puzzle, already give 69.1%: RAVEN's one-call score is mostly the answer set.
2. **One attribute at a time, one candidate at a time, works, and needs no hints.** With the columns given and no rule named, 83.7% (C0). Listing the rule families in the prompt adds nothing measurable (85.1%, p = 0.24).
3. **The model can find the structure itself if the procedure is imposed.** When it names the attributes and builds its own table, and only the procedure is ours, it scores 88.1% (E, with the generic Calculator; 78.3% without).
4. **Left to organise the work itself, it fails.** Its own free decomposition (D) scores 34.6%. Free step-by-step reasoning in one call is right 93% of the time when it terminates, but it terminates in a third of the puzzles (half with 8,000 tokens). The weakness is control of the process, not the individual inferences.
5. **Saying the rule in words hurts.** A rule sentence written by the model and then checked (C) scores 63.9%, below the wordless check (83.7%).
6. **Arithmetic is the one real reasoning gap**, and one Calculator call per row closes it: arithmetic columns 73% → 98%; overall 85% → 97%.
7. Together with step 2 (the generic image system: MaRs-VQA 56.0%, RAVEN-140 24.3%), this locates the RAVEN image failure in perception of fine size and shade levels, not in rule reasoning.

A sentence the data support: *with correct attribute values, the model solves these puzzles when it is made to check one attribute and one candidate at a time, without being told the attributes or the rules; it fails when asked for the answer in one call and when left to organise its own reasoning.*

## 5. Development (140 puzzles, 20 per layout)

- First run, original answer sets: A0 68.6, A 67.1, Acot 10.0 (700 tokens), D 64.3, C0 79.3, C 54.3, B 92.9. No prompt of conditions A–D, C, C0, B was changed afterwards.
- Added after it: the balanced answer sets (the options-only score showed the shortcut), and a larger chain-of-thought budget (2,500 tokens: 26.4 on original).
- Balanced, 126 puzzles: A0 13.5, A 19.0, Acot 27.0, D 30.2, C 69.0, C0 88.1, B 99.2.
- E, three variants (balanced / original): a whole column copied per call 82.5 / 71.4; names and values taken from one panel 78.6 / 63.6 (the model mixes names and values); names from the whole puzzle and values one panel per call 91.3 / 82.9 (frozen).

## 6. Issues and limits (nothing changed after the test runs)

1. **The procedure is still ours.** E removes our attribute names and rule lists, but "one attribute at a time, one candidate value from the options at a time, then add up" is imposed by code. D and Acot are the conditions without it, and they fail.
2. **Candidates come from the options.** In the balanced sets each checked column has two candidate values (four in a few), so a column is a two-way choice; the 8-way answer needs three of them right.
3. **The balanced sets test type, size and shade only.** Number and position rules are covered only by the original sets, where the shortcut helps the one-call conditions.
4. **The balanced answer sets are our re-implementation** in the style of I-RAVEN, built from the RAVEN release; they are not the official I-RAVEN files.
5. **RAVEN only.** MaRs-VQA has no generator metadata, so there is no true-table experiment for it.
6. **Text, not images.** This isolates reasoning; it says nothing about perception.
7. **Acot's budget** is 2,500 tokens on the test puzzles; the 8,000-token check was run on development puzzles only.
8. **E's Extractor** miscopies 13% of the true columns even one panel at a time; the top + bottom layout is weakest (73.3%).
9. One model, one sample of 150 puzzles per layout, one run.
10. The B condition lists RAVEN's rule families and uses the Calculator; C0 and E are the conditions free of RAVEN-specific wording (E's Calculator applies to any numeric column).

## 7. How to reproduce

```
# data (about 410 MB): one parquet per layout into CS598_cvh/data_raven_hf/<layout>_test.parquet
for c in center_single distribute_four distribute_nine left_center_single_right_center_single up_center_single_down_center_single \
         in_center_single_out_center_single in_distribute_four_out_center_single; do
  curl -L -o data_raven_hf/${c}_test.parquet https://huggingface.co/datasets/HuggingFaceM4/RAVEN/resolve/main/$c/test-00000-of-00001.parquet
done
cd version2/probes/reasoning_2026-12-12          # needs pyarrow
ANS=balanced python reasoning_text_frozen_2026-12-12.py   test out/test_balanced.jsonl  <server>
ANS=original python reasoning_text_frozen_2026-12-12.py   test out/test_original.jsonl  <server>
ANS=balanced python reasoning_text_E_frozen_2026-12-12.py test out/testE_balanced.jsonl <server>
ANS=original python reasoning_text_E_frozen_2026-12-12.py test out/testE_original.jsonl <server>
python reasoning_report.py test                  # both answer sets, all conditions, paired tests
```

Text-only calls are fast: conditions other than Acot take about 5 minutes per 1,000 puzzles on one H100; Acot's long outputs take about 50 minutes.
