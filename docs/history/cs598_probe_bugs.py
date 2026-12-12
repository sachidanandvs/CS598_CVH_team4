"""Probe suspected bugs in cs598_cvh with a scripted fake model (no real model calls).

Usage: python3 -I probe_bugs.py <repo root>
"""
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(sys.argv[1])
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import pipeline  # noqa: E402
from data import load_manifest  # noqa: E402
from parsing import parse_choice  # noqa: E402
from test_methods import FakeLLM  # noqa: E402

item = load_manifest(ROOT / "data/processed/manifest_mars.jsonl", limit=1)[0]

print("== 1. parse_choice case-insensitive letter")
for t in ["The answer is a triangle with two dots.", "Answer: a larger shape", "<answer>Answer: B</answer>"]:
    print(f"   {t!r:50} -> {parse_choice(t, list('ABCD'))}")

RULE = {"rules": [{"attribute": "color", "direction": "row", "rule": "each color once per row", "rationale": "r1"}]}


def brain_factory(final_check_reply):
    def brain(kind, text, req):
        if kind == "propose":
            return json.dumps(RULE)
        if kind == "verify":
            return json.dumps({"checks": [], "verdict": "accepted", "contradicting_cells": []})
        if kind == "predict":
            return json.dumps({"features": [], "description": "blue"})
        if kind == "match":
            return json.dumps({"satisfied": {"A": [1], "B": [1], "C": [], "D": []}, "choice": "A"})
        if kind == "final_check":
            return final_check_reply
        return "C"
    return brain


print("\n== 2. final check that does not parse counts as verified")
with tempfile.TemporaryDirectory() as d:
    llm = FakeLLM(Path(d), brain_factory('{"results": [{"rule_id": 1, "holds": fal'))  # truncated JSON
    row = pipeline.full(llm, item, {})
    fc = row["trace"]["rounds"][0]["final_check"]
    print(f"   stop={row['trace']['stop']} pred={row['pred']} final_check={fc}")

print("\n== 3. no_history ablation: rounds 2-3 re-propose the same rules, which become 'duplicate'")
contradict = json.dumps({"results": [{"rule_id": 1, "holds": False, "cells": ["r3c3"]}]})
with tempfile.TemporaryDirectory() as d:
    llm = FakeLLM(Path(d), brain_factory(contradict))
    row = pipeline.full_no_history(llm, item, {})
    calls = [json.loads(l) for l in (Path(d) / "calls.jsonl").read_text().splitlines()]
    print(f"   rules: {[(r['id'], r['round'], r['verdict']) for r in row['trace']['rules']]}")
    print(f"   accepted per round: {[r.get('accepted') for r in row['trace']['rounds'] if 'round' in r]}")
    print(f"   propose calls cached: {[c['cached'] for c in calls if c['step'].endswith('propose')]}")
    print(f"   stop={row['trace']['stop']} fallbacks={row['trace']['fallbacks']} n_calls={row['n_calls']}")

print("\n== 4. full: identical predict/match prompts across rounds are cache hits but count as calls")
state = {"n": 0}


def brain4(kind, text, req):
    if kind == "propose":
        state["n"] += 1
        if state["n"] == 1:
            return json.dumps(RULE)
        return json.dumps({"rules": [{"attribute": "size", "direction": "row", "rule": f"bogus {state['n']}",
                                      "rationale": "x"}]})
    if kind == "verify":
        ok = "each color" in text
        return json.dumps({"checks": [], "verdict": "accepted" if ok else "rejected", "contradicting_cells": []})
    return brain_factory(contradict)(kind, text, req)


with tempfile.TemporaryDirectory() as d:
    llm = FakeLLM(Path(d), brain4)
    row = pipeline.full(llm, item, {})
    calls = [json.loads(l) for l in (Path(d) / "calls.jsonl").read_text().splitlines()]
    print(f"   n_calls={row['n_calls']}  real model requests={len(llm.requests)}  "
          f"cached={sum(c['cached'] for c in calls)}")
    print(f"   cached steps: {[c['step'] for c in calls if c['cached']]}")

print("\n== 5. tie-break can re-pick an option the final check already contradicted")
state["n"] = 0
with tempfile.TemporaryDirectory() as d:
    llm = FakeLLM(Path(d), brain4)
    row = pipeline.full(llm, item, {})
    for r in row["trace"]["rounds"]:
        if "round" in r:
            print(f"   round {r['round']}: scores={r.get('scores')} tie={r.get('tie')} choice={r.get('choice')} "
                  f"contradicted={r.get('final_check', {}).get('contradicted_rules')}")
    print(f"   final pred={row['pred']} stop={row['trace']['stop']} contradictions={row['trace']['contradictions']}")
