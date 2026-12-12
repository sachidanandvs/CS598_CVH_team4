"""All prompt text. Develop on practice puzzles only, then freeze: every results
file records PROMPT_HASH, and a run refuses to resume under a different hash.

Baseline prompts follow Cao et al. (arXiv 2406.10424). The paper does not print
its prompt; Sec. 5.1 describes a two-stage <think>/<answer> format whose think
stage gives a task overview, a structured description of the visual elements,
rule identification and a test of every option. COT below implements that
description. Replace it with the authors' template if it becomes available.
"""
from __future__ import annotations

import hashlib

TASK = (
    "This is a visual matrix reasoning puzzle. A 3x3 grid of panels follows hidden "
    "rules along its rows and/or columns. The bottom-right panel is missing. "
    "Exactly one of the answer options completes the grid."
)

# ---- baselines ------------------------------------------------------------
DIRECT = (
    TASK + " Choose the option that completes the grid.\n"
    "Reply with the letter of the option only."
)

COT = (
    TASK + "\n\n"
    "Respond in two sections.\n"
    "<think>\n"
    "1. Briefly state the task.\n"
    "2. Describe the relevant visual elements of each panel in a structured way "
    "(color, shape, size, number, position, orientation).\n"
    "3. Identify the rule or rules that govern the rows and columns.\n"
    "4. Test every answer option against the identified rules.\n"
    "</think>\n"
    "<answer>\n"
    "A single statement of the form \"Answer: X\", where X is the letter of the correct option.\n"
    "</answer>"
)

# ---- agent steps (shared verbatim by the full system and the single-conversation control)
TRANSFORMATIONS = (
    "constant (an attribute stays the same along the line); "
    "progression (number, size or shade increases or decreases by a fixed step); "
    "distribution of three (three values each appear once in every line); "
    "rotation or reflection; position shift; "
    "overlay or combination (the third panel is the union, intersection or difference of the first two); "
    "color change"
)

PROPOSE = (
    TASK + "\n\n"
    "Your job: propose candidate rules. Do not pick an answer.\n"
    "Propose up to {max_rules} candidate rules that the grid may follow. Each rule must concern ONE "
    "attribute (for example shape, color, number, size, position, orientation), state the direction "
    "to inspect (\"row\" or \"column\"), and state the change expected along that direction precisely "
    "enough that someone else could check it cell by cell.\n"
    "Common transformations: " + TRANSFORMATIONS + ".\n"
    "{history}"
    "Reply with JSON only:\n"
    "{{\"rules\": [{{\"attribute\": \"...\", \"direction\": \"row\", \"rule\": \"...\", "
    "\"rationale\": \"which cells suggested this rule\"}}]}}"
)

HISTORY_HEADER = (
    "Rules already examined for this puzzle are listed below. Do not repeat rejected rules; "
    "propose different ones.\n{lines}\n"
)

VERIFY = (
    "A 3x3 grid of panels is shown; its bottom-right cell (r3c3) is missing.\n"
    "Your job: test ONE proposed rule against the grid. Be skeptical: look for a cell that contradicts it.\n\n"
    "Proposed rule: attribute = {attribute}; direction = {direction}; rule = {rule}\n"
    "{rationale}"
    "Check every complete {direction} (the {lines}). For each, state what the rule predicts and "
    "what the cells actually show. Cite cells as r<row>c<column>.\n"
    "Verdict: \"accepted\" if every complete {direction} obeys the rule, \"rejected\" if any cell "
    "contradicts it, \"uncertain\" if you cannot tell.\n"
    "Reply with JSON only:\n"
    "{{\"checks\": [{{\"line\": \"{line_example}\", \"cells\": [\"r1c1\", \"r1c2\", \"r1c3\"], "
    "\"observed\": \"...\", \"consistent\": true}}], "
    "\"verdict\": \"accepted\", \"contradicting_cells\": []}}"
)
VERIFY_RATIONALE = "The proposer's explanation: {rationale}\n"

PREDICT = (
    TASK + "\n\n"
    "Your job: predict the missing panel. The answer options are not shown at this step.\n"
    "These rules have been checked against the grid and accepted:\n{rules}\n"
    "Apply each rule to the last row and last column and describe what the missing cell r3c3 must "
    "contain. Reply with JSON only:\n"
    "{{\"features\": [{{\"rule_id\": 1, \"attribute\": \"...\", \"predicted\": \"...\"}}], "
    "\"description\": \"one sentence describing the missing panel\"}}"
)

MATCH = (
    "Your job: compare the answer options with the prediction for the missing panel (r3c3).\n"
    "Accepted rules:\n{rules}\n"
    "Predicted missing panel: {prediction}\n\n"
    "For every option, list the ids of the accepted rules that the option satisfies. Then name the "
    "option that fits best. Reply with JSON only:\n"
    "{{\"satisfied\": {{{satisfied_example}}}, \"choice\": \"A\"}}"
)

FINAL_CHECK = (
    "A complete 3x3 grid of panels is shown.\n"
    "Your job: test each rule below against the LAST row and LAST column of this grid. "
    "Be skeptical: look for a cell that contradicts a rule. Cite cells as r<row>c<column>.\n"
    "Rules:\n{rules}\n"
    "Reply with JSON only:\n"
    "{{\"results\": [{{\"rule_id\": 1, \"holds\": true, \"cells\": [\"r3c1\", \"r3c2\", \"r3c3\"], "
    "\"observed\": \"...\"}}]}}"
)

CHOOSE = (
    TASK + "\n"
    "Choose among the options shown ({labels}).\n"
    "Reply with the letter of the option only."
)


def _hash() -> str:
    names = sorted(k for k, v in globals().items() if k.isupper() and isinstance(v, str) and k != "PROMPT_HASH")
    blob = "\n".join(f"{k}={globals()[k]}" for k in names)
    return hashlib.sha256(blob.encode()).hexdigest()[:12]


PROMPT_HASH = _hash()
