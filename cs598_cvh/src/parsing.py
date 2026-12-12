"""Strict parsers for model output. Anything that does not parse is invalid."""
from __future__ import annotations

import json
import re

# The option letter itself must be upper case, so "the answer is a triangle" is not read as A.
_ANSWER = re.compile(r"answer\s*(?:is)?\s*[:：]?\s*[\(\[\*\s]*(?:option\s+)?((?-i:[A-H]))\b", re.IGNORECASE)
_BARE = re.compile(r"^\W*(?:option\s+)?([A-H])\W*$", re.IGNORECASE)


def parse_choice(text: str, labels: list[str]) -> str | None:
    """Return the chosen option label, or None.

    Accepts a bare letter ("B", "(B).", "Option B") or the *last* "Answer: B"
    style statement. A letter outside `labels` is invalid.
    """
    if not text:
        return None
    if "<answer>" in text.lower():   # two-section format: only the answer section counts
        text = re.split(r"<answer>", text, flags=re.IGNORECASE)[-1]
        text = re.split(r"</answer>", text, flags=re.IGNORECASE)[0]
    m = _BARE.match(text.strip())
    if m:
        letter = m.group(1).upper()
    else:
        found = _ANSWER.findall(text)
        if not found:
            return None
        letter = found[-1].upper()
    return letter if letter in labels else None


def parse_json(text: str):
    """Return the first JSON object or array found in `text`, or None."""
    if not text:
        return None
    text = re.sub(r"```(?:json)?", "", text)
    dec = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch in "{[":
            try:
                obj, _ = dec.raw_decode(text[i:])
                return obj
            except json.JSONDecodeError:
                continue
    return None


_CELL = re.compile(r"r\s*([1-3])\s*c\s*([1-3])", re.IGNORECASE)


def norm_cells(value) -> list[str]:
    """Normalise cited cells to ['r1c2', ...]; drops anything unrecognised."""
    if isinstance(value, str):
        value = [value]
    out = []
    for v in value or []:
        for r, c in _CELL.findall(str(v)):
            cell = f"r{r}c{c}"
            if cell not in out:
                out.append(cell)
    return out
