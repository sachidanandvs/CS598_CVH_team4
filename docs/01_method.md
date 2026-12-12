# 1. The method

This document explains the final system: what each step receives, what it returns, and who does it (the model or plain code). Two worked puzzles use the model's real answers.

Terms used below:

| Term | Meaning |
|---|---|
| panel | one of the 8 visible grid cells, or one answer option |
| model call | one request to Qwen3-VL-8B-Instruct in a fresh context (no memory of other calls) |
| support | the probability the model puts on its answer, read from the log-probabilities of the first generated token. For a yes/no question, support = P("yes") |
| code | plain Python. It never looks at the pixel values of a puzzle |
| direct | the baseline: one call with the grid and all options, "answer with the letter" |

## 1.1 The rule that shapes everything

> **Code may change what the model sees, never what it concludes.**

- Allowed for code: crop, enlarge, blank out a fixed region, draw a fixed mark, put two images side by side, copy the model's answers into a table, count or add up the model's answers by a rule fixed in advance.
- Not allowed for code: measure an attribute from pixels, decide whether a rule holds, predict a value, choose an option.

Two more rules:

- **No answer-set shortcut.** No call may see all the options together and pick the one that "looks most like the others". Direct answering does exactly that (see `05_results.md`), and it proves nothing about reasoning.
- **The answer comes from the agents.** No fallback to the direct call and no blending with its probabilities.

## 1.2 The pipeline

```
panels ──> perception agents ──> table (code) ──> Verifier ──> selection ──> answer
            one panel, one        one row per      one column,                 │
            question per call     panel, one       one candidate               └─ ties ──> Judge
                                  column per       value per call
                                  attribute
```

| # | Step | Who | Input | Output | Used by |
|---|---|---|---|---|---|
| 1 | Perception | model, many small calls | one panel (or one crop of it) | a word, a short line, or a support | step 2 |
| 2 | Table | code | all perception answers | one value per panel and attribute | step 3 |
| 3 | Verifier | model, one call per candidate value | one column as text, with one option's value in the empty cell | support that all three rows follow one rule | step 4 |
| 4 | Selection | model (RAVEN) or code tally (MaRs-VQA) | best-supported value per column; every option's table row | a letter | answer, unless options tie |
| 5 | Judge | model, pairwise | two options with identical table rows | the better-fitting one | answer |

The Verifier prompt (RAVEN wording; `check()` in `raven_v5b_frozen_2026-12-11.py`):

```
A 3x3 puzzle. The values below are the size level of the shape (a number; larger = larger). One rule must hold
along every row, the same rule in all three rows (constant in a row; goes up or down from left to right by a fixed
step; the same three values in every row in some order; or the third value is the sum or the difference of the
first two).
Row 1: 1, 3, 4
Row 2: 3, 2, 5
Row 3: 2, 1, 3
Do all three rows follow one common rule? Answer yes or no.
```

It is asked once for every value the options take in that column. Each call is separate, so the Verifier cannot compare candidates or count how often a value occurs among the options.

## 1.3 RAVEN, step by step

Worked example: test puzzle `raven_d830edba25` (answer D).

![puzzle](img/200118_question.png)
![options A to H](img/200118_options.png)

### Step 1a: Describer and route

One call per panel: "List every shape in this panel … `<position>: <shape type>`". All 16 panels answered `center: <shape>`.

Code then picks a route from the position pattern, which must appear in at least 15 of the 16 panels:

| Pattern in the Describer's lines | Route | Components |
|---|---|---|
| `center` | single | the shape |
| `top` + `bottom` | up_down | top, bottom |
| `left` + `right` | left_right | left, right |
| `center` + `center`, or `outer` + `inner` | in_center | outer, inner |
| anything else (2×2 grids, 3×3 grids, outer shape with an inner grid) | judge | none: every option goes straight to the Judge |

For a routed puzzle, code cuts one square crop per component with a fixed box for that layout (`raven_v5_views_frozen_2026-12-11.py`), so each crop shows one shape in its centre.

### Step 1b: type

A Reader call per crop: "What is the shape? Answer with one word: triangle, square, pentagon, hexagon or circle."

### Step 1c: size and shade

The model cannot name a size or grey level (it is right for about a quarter of panels). It can compare. There are three versions of this step.

**Version A, tuned reference marks (the main system).**

- *Size.* Code draws a red ring round the centre of the crop and erases everything inside it. The model is asked "Is any part of a shape visible outside the red circle?" This is asked for four rings, small to large. Two renderings of the erased region are shown (white, and a solid red disc) and a ring counts as passed if either call says yes. For circles, whose outline can coincide with the ring, the ring is drawn on top and the question is "Which is larger: the red circle or the shape with the black outline?" **Size = 1 + the number of the largest ring passed.**

  ![ring views of the large grey square](img/200118_13_rings_white.png)

  For the large grey square (row 1, column 3) the supports were 0.99, 1.00, 0.99, 0.00, so it passes three rings: size 4.

- *Shade.* Code cuts a small patch from the centre of the shape and places it edge to edge with a plain reference grey. The model is asked "Which half is darker?", in both left-right orders. This is done for four greys. **Shade = the number of reference greys the patch is darker than.**

  ![centre patch next to four reference greys](img/200118_13_greys.png)

  The patch was judged darker than the two lightest greys only: shade 2.

- *Tie rule.* An answer counts only if its support, rounded to four decimals, is above 0.5.
- *Where the marks sit.* Four rings and four greys, placed halfway between the five sizes and five greys this benchmark's renderer uses. Those positions were measured on development panels with an offline tool. This is knowledge of the benchmark; versions B and C remove it.

**Version B, untuned marks.** The same questions with one evenly spaced ladder for every layout: nine rings at 5 %, 10 %, …, 45 % of the crop side and nine greys at 255·k/10. The table holds the ladder index.

**Version C, no marks.** For each component, the 16 crops of the puzzle are compared with each other, all 120 pairs, both orders: "In which panel is the shape larger?" (two crops side by side) and "Which half is darker?" (two centre patches edge to edge). Code turns the answers into rank levels: support above 0.75 means "above", below 0.25 "below", otherwise "same"; panels are sorted by wins minus losses; a panel joins the current level if it was "same" as at least half of that level's members.

### Step 2: the table

| Column | Row 1 | Row 2 | Row 3 | Options A–H |
|---|---|---|---|---|
| type | pentagon, hexagon, square | hexagon, square, pentagon | square, pentagon, ? | hexagon, square, hexagon, hexagon, pentagon, hexagon, hexagon, hexagon |
| size | 1, 3, 4 | 3, 2, 5 | 2, 1, ? | 5, 3, 4, 3, 3, 2, 3, 1 |
| shade | 3, 0, 2 | 0, 2, 3 | 2, 3, ? | 0, 0, 0, 0, 0, 0, 3, 0 |

### Step 3: Verifiers

Only columns in which the options differ are checked.

- **General Verifier** (prompt in §1.2). Type: hexagon 0.98, square 0.18, pentagon 0.15. Shade: 0 → 0.98, 3 → 0.01.
- On the size column the general Verifier fails: 0.01, 0.01, 0.18, 0.32, 0.22 for sizes 1–5. It would pick 4. The model does not add inside a one-word answer.
- **Arithmetic Verifiers** (size and shade columns only): one for "third = first + second", one for "third = first − second". A **Calculator** call answers "What is 2 plus 1? Answer with the number only." for each row. The Verifier then reads

  ```
  Row 1: 1, 3, 4 | first plus second = 4 | third value = 4
  Row 2: 3, 2, 5 | first plus second = 5 | third value = 5
  Row 3: 2, 1, 3 | first plus second = 3 | third value = 3
  The rule holds in a row when the calculated number is the same as the third value. Does the rule hold in all three rows?
  ```

  and gave 0.977, 0.998, 1.000, 0.999, 0.500 for sizes 1–5.
- A value's support is the highest among its Verifiers. Best values: type hexagon, size 3, shade 0.

**The "code mark" variant.** An earlier version had code compare the Calculator's number with the third value and append `| holds` or `| does not hold` to each row. That gives 0, 0, 1, 0, 0 here and scores two points higher on the test set, but it lets code state whether a rule holds. The team decided it is not the reported system. It is still available as `VERIFIER=arith`.

### Step 4: Selector

One text call: "The missing panel must have: shape type: hexagon; shape size: 3; shape shade: 0. Options: A: … H: … Which option matches best?" It answered D. Only D has that row, so no Judge was needed.

### Step 5: Judge

For options with identical rows, and for every puzzle on the judge route. For each pair of candidates, a Contraster call states how the two differ; the Judge is shown the first two rows and row 3 completed with each candidate, in both display orders, and says which fits. A round-robin over the pairwise supports picks the winner. The Judge is the project's earlier system ("v3"); the scripts read its stored answers from `version2/runs/vcog_*_v3/traces/`.

## 1.4 MaRs-VQA, step by step

Worked example: test puzzle `mars_40d3891784` (answer C).

![puzzle](img/mars_40d3891784_question.png)
![options A to D](img/mars_40d3891784_options.png)

MaRs panels hold a few coloured objects in one of three arrangements: three sectors split by thin grey lines that meet like a Y, a 3×3 arrangement of sub-blocks, or one to three free objects.

1. **Layout agent** (model, 3 calls). Shown one panel: "Which describes the thin light-grey lines? A: three lines that meet like the letter Y; B: a 3×3 grid; C: no grey lines." Asked for two grid cells and one option; majority wins. Here: A, A, A.
2. **Describer.**
   - *Y panels:* four fixed places (top, bottom-left, bottom-right, centre). For each place, code blanks out everything nearer to another place and enlarges the rest; the model answers "empty" or "number colour shape" (for example "1 green circle with one notch").

     ![the four place views of the first panel](img/mars_40d3891784_cell11_views.png)

   - *Other panels:* one call per panel listing every object as "position: colour size shape". Code numbers the objects in reading order and drops the grey divider lines. Sizes are not used.
3. **Table** (code). One column per place (or object) and attribute: count, colour, shape.
4. **Verifier.** Same idea as on RAVEN, with a generic rule list ("the same value across the row; the same three values in every row, in the same or a different order; a steady change from left to right"). For the colour column here (green, blue, red / blue, red, green / red, green, ?): blue 1.00, red 0.62, green 0.15, purple 0.08.
5. **Selection by tally** (code). For each option, add the logarithm of the support its own values received over all checked columns (floor 0.001). Highest total wins. Here: A −3.20, B −4.93, C −0.01, D −3.23, so C. Options with equal totals go to the Judge.

A known weakness shows in this very example: the centre view catches a sliver of the neighbouring circle and the Describer calls it "1 green arc". The answer survives because the options are misread the same way.

## 1.5 What differs between the two benchmarks

The pipeline shape, the general Verifier question and the Judge are shared. These parts are written per benchmark:

| Part | MaRs-VQA | RAVEN |
|---|---|---|
| attributes | count, colour, shape per place or object | type, size, shade per component |
| views | four fixed places of a Y panel | crop boxes per layout; rings; grey patches |
| rule list in the Verifier prompt | constant, same three values, steady change | adds sum and difference, with the Calculator |
| final choice | code tally of supports | Selector call |

So the method uses more knowledge of each benchmark than a single generic prompt does, and no training. A single prompt set that runs unchanged on both has not been built. See `06_open_problems_and_next_steps.md`.

## 1.6 The predict-then-match variant, and the agents by name

Steps 3 and 4 (Verifier, then tally or Selector) can be replaced by a plainer reasoning step. For every column in which the options differ, a **Predictor** is shown the eight known values with "?" in the empty cell and writes the missing value itself:

```
In a 3x3 puzzle, <what the column holds> follows one rule along every row, the same rule in all three rows (<rule list>).
Row 1: green | blue | red
Row 2: blue | red | green
Row 3: red | green | ?
What is the missing value (?). Answer with ONLY the value.
```

It sees no candidate value and no probability is read. A **Selector** call then gets the predicted values and the table rows of all options and returns the matching letter; ties go to the Judge as before. This is closer to how a person works (find the value, then look for it among the options), and it is the basic variant in the course report; the Verifier of step 3 is reported there as "candidate verification". On the two example puzzles of this document the Predictor is right (blue; hexagon, size 3, shade 0). Over a whole benchmark the Verifier is clearly better on images, because it tolerates errors in the table (`05_results.md` §5.9).

The agents, counted by role (a prompt to the same model; every call is a new context; agents never talk to each other, code passes answers on in a fixed order):

| Agent | Answers | MaRs-VQA | RAVEN |
|---|---|---|---|
| Layout agent | which arrangement a panel has | yes | |
| Describer | which objects a panel (or one place of it) contains | yes | yes |
| Reader | which shape this is | | yes |
| Comparer | does the shape reach beyond the ring; which half is darker | | yes |
| Predictor (predict-then-match only) | the missing value of one column | yes | yes |
| Verifier (candidate scoring only) | do all rows follow one rule with this value | yes | yes |
| Calculator (candidate scoring only) | sum or difference of two values | | yes |
| Selector | which option has the predicted values | predict-then-match only | yes |
| Judge | which of two options completes row 3 (ties, grid layouts) | yes | yes |

The proposal's original design had five agents of a different kind (Proposer, Verifier, Predictor, Matcher, Final check), all looking at whole images; see `04_what_we_tried_and_why.md` A2 and A13.

## 1.7 Cost

| | calls per puzzle | wall time on one H100 |
|---|---|---|
| direct | 1 | – |
| MaRs-VQA | about 42 | 384 items in 5 minutes |
| RAVEN, tuned marks | 330 (one shape) to 650 (two components) | 140 items in 11 minutes |
| RAVEN, untuned marks or no marks | about twice that | 140 items in 25 to 40 minutes |

Almost every call returns one token. Identical calls are cached on disk, so re-runs are free.
