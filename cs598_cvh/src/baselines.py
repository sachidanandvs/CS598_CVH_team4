"""Single-call baselines and the chain-of-thought vote.

Each function returns a result row: {"id", "method", "pred", "n_calls", "trace"}.
`pred` is an option label or None (invalid, scored as incorrect).
"""
from __future__ import annotations

from collections import Counter

import prompts
from data import Item, grid_parts, option_parts
from llm import user
from parsing import parse_choice

DIRECT_MAX_TOKENS = 16
VOTE_TEMPERATURE = 0.7


def _question(item: Item, instruction: str) -> list[dict]:
    # Baselines see what Cao et al. give the model: the question image and the option images.
    return [user(instruction, *grid_parts(item, with_cells=False), *option_parts(item))]


def direct(llm, item: Item, cfg: dict) -> dict:
    out = llm.chat(_question(item, prompts.DIRECT), item_id=item.id, method="direct",
                   step="answer", max_tokens=DIRECT_MAX_TOKENS, temperature=0.0)
    return {"id": item.id, "method": "direct", "pred": parse_choice(out, item.labels),
            "n_calls": 1, "trace": {"output": out}}


def cot(llm, item: Item, cfg: dict) -> dict:
    out = llm.chat(_question(item, prompts.COT), item_id=item.id, method="cot",
                   step="answer", max_tokens=cfg["max_tokens"], temperature=0.0)
    return {"id": item.id, "method": "cot", "pred": parse_choice(out, item.labels),
            "n_calls": 1, "trace": {"output": out}}


def vote(llm, item: Item, cfg: dict) -> dict:
    """Majority vote over n independent CoT samples, n = the number of calls the
    full system made on this item. Unparseable samples do not vote. Ties go to
    the tied option that was sampled first."""
    n = cfg["vote_calls"][item.id]
    votes = []
    for i in range(n):
        out = llm.chat(_question(item, prompts.COT), item_id=item.id, method="vote",
                       step="sample", max_tokens=cfg["max_tokens"],
                       temperature=VOTE_TEMPERATURE, sample_idx=i, seed=i)
        votes.append(parse_choice(out, item.labels))
    pred = majority(votes)
    return {"id": item.id, "method": "vote", "pred": pred, "n_calls": n,
            "trace": {"votes": votes}}


def majority(votes: list[str | None]) -> str | None:
    valid = [v for v in votes if v is not None]
    if not valid:
        return None
    counts = Counter(valid)
    top = max(counts.values())
    return next(v for v in valid if counts[v] == top)
