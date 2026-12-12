"""Shared pieces of the plan v4b probes: puzzle loading and the code tally.

The tally is bookkeeping only (user decision 2026-12-11): it counts the Comparer's own pairwise answers and
sorts panels by the count. It never looks at an image, never decides a rule, predicts a value or picks an option.
"""
import json, os, re, sys
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
sys.path.insert(0, V)
from agentic import data as D

CELLS = ["11", "12", "13", "21", "22", "23", "31", "32"]


def _single(k):
    return all(re.match(r"^(One|A|An)\b", o["description"]) and not re.search(r"\b(two|three|four|five|six|seven|eight|nine|\d) ", o["description"].lower())
               for o in k["options"])


def load_puzzles(name):
    """-> [{'id', 'gold', 'cells': {'11': PIL, ...}, 'opts': {'A': PIL, ...}}] (single-shape puzzles only)."""
    out = []
    if name == "cogsense":
        P = T + "/data/processed_cogsense/"
        key = {r["id"]: r for r in map(json.loads, open(P + "key_cogsense.jsonl"))}
        for l in open(P + "manifest_cogsense_fluid.jsonl"):
            m = json.loads(l)
            if key[m["id"]]["source"] != "raven_center_single":
                continue
            out.append({"id": m["id"], "gold": key[m["id"]]["gold"],
                        "cells": {cc: D._open(P + m["cells"][cc]) for cc in CELLS},
                        "opts": {o["label"]: D._open(P + o["image"]) for o in m["options"]}})
    elif name == "vcog":
        key = {r["id"]: r for r in map(json.loads, open(T + "/data/processed/key.jsonl"))}
        B = V + "/benches/vcog/"
        for f in ("raven_devA.jsonl", "raven_devS.jsonl"):
            for l in open(B + f):
                e = json.loads(l); k = key[e["vcog_id"]]
                if not _single(k):
                    continue
                cells = D.grid_cells(B + e["path"][0])
                out.append({"id": e["vcog_id"], "problem_id": e["problem_id"], "gold": k["gold"],
                            "cells": dict(zip(CELLS, cells[:8])),
                            "opts": {L: D._open(B + o) for L, o in zip("ABCDEFGH", e["options"])}})
    else:
        raise ValueError(name)
    return out


UP = {"larger": 1, "darker": 1, "smaller": -1, "lighter": -1, "same": 0}


def tally(rec, attr, same_share=0.5):
    """Comparer answers -> a level (1 = smallest / lightest) for each of the 16 panels.
    Rule, fixed before any end-to-end run:
      1. score(panel) = (# panels it was called larger/darker than) - (# it was called smaller/lighter than);
      2. sort panels by score;
      3. walk up the sorted list: a panel joins the current level if the Comparer called it 'same' as at least
         `same_share` of that level's members, otherwise it opens the next level."""
    names = CELLS + sorted(n for n in rec["types"] if n not in CELLS)
    rel = {}
    for p in rec["pairs"]:
        v = UP.get(p[attr])
        if v is None:
            continue
        rel[(p["first"], p["second"])] = -v      # answer describes panel 2 (second) relative to panel 1 (first)
        rel[(p["second"], p["first"])] = v
    score = {n: sum(rel.get((n, m), 0) for m in names if m != n) for n in names}
    order = sorted(names, key=lambda n: (score[n], n))
    levels, group = {}, []
    lvl = 0
    for n in order:
        if group:
            same = sum(rel.get((n, m)) == 0 for m in group)
            if same / len(group) >= same_share:
                group.append(n); levels[n] = lvl
                continue
        lvl += 1; group = [n]; levels[n] = lvl
    return levels
