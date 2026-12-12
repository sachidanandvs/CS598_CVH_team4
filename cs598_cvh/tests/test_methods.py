"""Baselines, pipeline, control, runner and scorer, driven by a scripted fake model.

The fake replaces only the HTTP call, so caching and call logging are the real code.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))

import baselines  # noqa: E402
import pipeline  # noqa: E402
import score  # noqa: E402
from data import load_manifest  # noqa: E402
from llm import LLM  # noqa: E402
from parsing import norm_cells, parse_choice, parse_json  # noqa: E402
from run import METHODS, run_method  # noqa: E402

MANIFEST = ROOT / "data/processed/manifest_mars.jsonl"
needs_data = pytest.mark.skipif(not MANIFEST.exists(), reason="run build_manifest.py first")


def step_kind(text: str) -> str:
    for kind, marker in [("propose", "propose candidate rules"), ("verify", "test ONE proposed rule"),
                         ("predict", "predict the missing panel"), ("match", "compare the answer options"),
                         ("final_check", "LAST row and LAST column"), ("choose", "Choose among the options"),
                         ("cot", "Respond in two sections"), ("direct", "Reply with the letter")]:
        if marker in text:
            return kind
    raise AssertionError(f"unrecognised prompt: {text[:80]}")


class FakeLLM(LLM):
    """`brain(kind, text, request)` returns the reply for the latest user turn."""

    def __init__(self, tmp: Path, brain):
        super().__init__("http://unused", "fake", tmp / "cache", tmp / "calls.jsonl")
        self.brain = brain
        self.requests: list[dict] = []

    def _post(self, body):
        last = body["messages"][-1]["content"]
        parts = last if isinstance(last, list) else [{"type": "text", "text": last}]
        text = "\n".join(p["text"] for p in parts if p["type"] == "text")
        n_images = sum(p["type"] == "image_url" for p in parts)
        req = {"kind": step_kind(text), "text": text, "n_images": n_images,
               "n_messages": len(body["messages"]), "body": body}
        self.requests.append(req)
        reply = self.brain(req["kind"], text, req)
        return {"choices": [{"message": {"content": reply}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 1000 * req["n_messages"], "completion_tokens": 50}}


RULES = {"rules": [
    {"attribute": "color", "direction": "row", "rule": "each color appears once per row",
     "rationale": "SECRET-RATIONALE row 1 has red, green, blue"},
    {"attribute": "number", "direction": "column", "rule": "count increases by one down each column",
     "rationale": "column 1 goes 1, 2, 3"},
]}


def happy_brain(kind, text, req):
    if kind == "propose":
        return "```json\n" + json.dumps(RULES) + "\n```"
    if kind == "verify":
        ok = "each color appears once" in text
        return json.dumps({"checks": [{"line": "row 1", "cells": ["r1c1", "R1C2", "r1c3"],
                                       "observed": "x", "consistent": ok}],
                           "verdict": "accepted" if ok else "rejected",
                           "contradicting_cells": [] if ok else ["r2c1"]})
    if kind == "predict":
        return json.dumps({"features": [{"rule_id": 1, "attribute": "color", "predicted": "blue"}],
                           "description": "a blue shape"})
    if kind == "match":
        return json.dumps({"satisfied": {"A": [], "B": [1], "C": [], "D": [99]}, "choice": "B"})
    if kind == "final_check":
        return json.dumps({"results": [{"rule_id": 1, "holds": True, "cells": ["r3c3"], "observed": "ok"}]})
    return "C"


@pytest.fixture()
def item():
    return load_manifest(MANIFEST, limit=1)[0]


# ---- parsers ----------------------------------------------------------------
@pytest.mark.parametrize("text,want", [
    ("B", "B"), (" (c). ", "C"), ("Option D", "D"), ("**Answer: A**", "A"),
    ("I think A... wait.\nAnswer: B", "B"), ("<think>Answer: A is tempting</think><answer>Answer: D</answer>", "D"),
    ("<answer>\nC\n</answer>", "C"), ("The answer is (B).", "B"),
    ("Answer: E", None), ("no idea", None), ("", None), ("A or B", None),
])
def test_parse_choice(text, want):
    assert parse_choice(text, list("ABCD")) == want


def test_parse_json_and_cells():
    assert parse_json('sure:\n```json\n{"a": [1, 2]}\n```') == {"a": [1, 2]}
    assert parse_json("nothing here") is None
    assert norm_cells(["R1C2", "cell r3c1 and r3c2", "x9"]) == ["r1c2", "r3c1", "r3c2"]


def test_majority_ties_go_to_first_sampled():
    assert baselines.majority(["B", None, "A", "A", "B"]) == "B"
    assert baselines.majority([None, None]) is None


# ---- pipeline ---------------------------------------------------------------
@needs_data
def test_full_system_happy_path(tmp_path, item):
    llm = FakeLLM(tmp_path, happy_brain)
    row = pipeline.full(llm, item, {})
    assert row["pred"] == "B" and row["trace"]["stop"] == "verified"
    kinds = [r["kind"] for r in llm.requests]
    assert kinds == ["propose", "verify", "verify", "predict", "match", "final_check"]
    assert row["n_calls"] == 6 == len(llm.requests)
    # every step is a fresh single-message conversation
    assert all(r["n_messages"] == 1 for r in llm.requests)
    # images per step: grid + 8 cells; the options only at match; the completed grid at the check
    assert [r["n_images"] for r in llm.requests] == [9, 9, 9, 9, 4, 1]
    # the verifier never sees the proposer's explanation
    assert not any("SECRET-RATIONALE" in r["text"] for r in llm.requests if r["kind"] == "verify")
    rules = row["trace"]["rules"]
    assert [r["verdict"] for r in rules] == ["accepted", "rejected"]
    assert rules[0]["cited_cells"] == ["r1c1", "r1c2", "r1c3"]
    assert rules[1]["contradicting_cells"] == ["r2c1"]
    assert row["trace"]["fallbacks"] == []


@needs_data
def test_verifier_rationale_ablation(tmp_path, item):
    llm = FakeLLM(tmp_path, happy_brain)
    pipeline.full_verifier_rationale(llm, item, {})
    assert all("SECRET-RATIONALE" in r["text"] for r in llm.requests
               if r["kind"] == "verify" and "each color" in r["text"])


@needs_data
def test_control_runs_same_steps_in_one_conversation(tmp_path, item):
    full_llm = FakeLLM(tmp_path / "f", happy_brain)
    ctrl_llm = FakeLLM(tmp_path / "c", happy_brain)
    a = pipeline.full(full_llm, item, {})
    b = pipeline.control(ctrl_llm, item, {})
    assert a["pred"] == b["pred"] and a["n_calls"] == b["n_calls"]
    # identical text and images at every step...
    assert [(r["kind"], r["text"], r["n_images"]) for r in full_llm.requests] == \
           [(r["kind"], r["text"], r["n_images"]) for r in ctrl_llm.requests]
    # ...but the control carries the whole conversation: user, assistant, user, ...
    assert [r["n_messages"] for r in ctrl_llm.requests] == [1, 3, 5, 7, 9, 11]
    roles = [m["role"] for m in ctrl_llm.requests[-1]["body"]["messages"]]
    assert roles == ["user", "assistant"] * 5 + ["user"]


@needs_data
def test_contradiction_triggers_new_round_with_history(tmp_path, item):
    state = {"proposals": 0, "checks": 0}

    def brain(kind, text, req):
        if kind == "propose":
            state["proposals"] += 1
            if state["proposals"] == 1:
                return json.dumps(RULES)
            assert "REJECTED: attribute: number" in text and "contradicted at r2c1" in text
            assert "ACCEPTED: attribute: color" in text
            # one repeat of a rejected rule, one new rule
            return json.dumps({"rules": [RULES["rules"][1],
                                         {"attribute": "shape", "direction": "column",
                                          "rule": "shape is constant down each column"}]})
        if kind == "verify":
            bad = "count increases" in text
            return json.dumps({"checks": [], "verdict": "rejected" if bad else "accepted",
                               "contradicting_cells": ["r2c1"] if bad else []})
        if kind == "match":
            if "[4]" in text:   # ids: 1 color, 2 number, 3 the repeat of 2, 4 shape
                return json.dumps({"satisfied": {"A": [1, 4], "B": [1]}, "choice": "A"})
            return json.dumps({"satisfied": {"B": [1]}, "choice": "B"})
        if kind == "final_check":
            state["checks"] += 1
            holds = state["checks"] > 1
            return json.dumps({"results": [{"rule_id": "1", "holds": holds, "cells": ["r3c2", "r3c3"]}]})
        return happy_brain(kind, text, req)

    llm = FakeLLM(tmp_path, brain)
    row = pipeline.full(llm, item, {})
    t = row["trace"]
    assert t["n_rounds"] == 2 and t["stop"] == "verified" and row["pred"] == "A"
    assert t["contradictions"] == [["B", 1]]
    assert t["rounds"][0]["final_check"] == {"contradicted_rules": [1], "cells": ["r3c2", "r3c3"],
                                            "parse_error": False}
    # the repeated rule is recorded but not sent to the verifier again
    assert [r["verdict"] for r in t["rules"]] == ["accepted", "rejected", "duplicate", "accepted"]
    assert t["rounds"][1]["reappeared"] == [3]
    assert [r["kind"] for r in llm.requests].count("verify") == 3
    assert len(t["rule_history_by_round"]) == 2


@needs_data
def test_no_rule_survives_falls_back_to_direct_choice(tmp_path, item):
    def brain(kind, text, req):
        if kind == "propose":
            n = sum(r["kind"] == "propose" for r in req_log)
            return json.dumps({"rules": [{"attribute": "a", "direction": "row", "rule": f"rule {n}"}]})
        if kind == "verify":
            return "I cannot produce JSON" if "rule 1" in text else json.dumps({"verdict": "rejected"})
        return "D"

    llm = FakeLLM(tmp_path, brain)
    req_log = llm.requests
    row = pipeline.full(llm, item, {})
    assert row["pred"] == "D" and row["trace"]["stop"] == "no_rule_survived"
    assert row["trace"]["fallbacks"] == ["no_rule"]
    assert [r["kind"] for r in llm.requests] == ["propose", "verify"] * 3 + ["choose"]
    assert row["n_calls"] == 7
    # an unparseable verdict is recorded as uncertain, never as accepted
    assert [(r["verdict"], r["parse_error"]) for r in row["trace"]["rules"]] == \
           [("uncertain", True), ("rejected", False), ("rejected", False)]


@needs_data
def test_tie_uses_selectors_pick(tmp_path, item):
    def brain(kind, text, req):
        if kind == "match":
            return json.dumps({"satisfied": {"A": [1], "C": [1]}, "choice": "C"})
        return happy_brain(kind, text, req)

    row = pipeline.full(FakeLLM(tmp_path, brain), item, {})
    assert row["pred"] == "C" and row["trace"]["fallbacks"] == ["tie"]
    assert row["trace"]["rounds"][0]["tie"] == ["A", "C"]


# ---- runner + scorer, end to end ---------------------------------------------
@needs_data
def test_run_all_methods_and_score(tmp_path):
    items = load_manifest(MANIFEST, limit=12)
    key = {k["id"]: k for k in score.jsonl(ROOT / "data/processed/key.jsonl")}
    gold = {i.id: key[i.id]["gold"] for i in items}
    current = {}

    def brain(kind, text, req):
        # full system: always right. control and baselines: right on some items only.
        g = gold[current["id"]]
        wrong = "A" if g != "A" else "B"
        if kind == "match":
            pick = g if current["method"].startswith("full") or current["n"] % 3 == 0 else wrong
            return json.dumps({"satisfied": {pick: [1]}, "choice": pick})
        if kind in ("direct", "choose"):
            return g if current["n"] % 2 == 0 else "?"
        if kind == "cot":
            return f"<think>...</think><answer>Answer: {g if current['n'] % 4 else wrong}</answer>"
        return happy_brain(kind, text, req)

    llm = FakeLLM(tmp_path, brain)
    real_chat = llm.chat

    def chat(messages, **kw):
        current.update(id=kw["item_id"], method=kw["method"],
                       n=[i.id for i in items].index(kw["item_id"]))
        return real_chat(messages, **kw)

    llm.chat = chat
    run = tmp_path
    for method in ("direct", "cot", "full", "control", "full_no_history", "full_verifier_rationale"):
        run_method(llm, method, items, run, {"max_tokens": 768}, workers=1)
    calls = {r["id"]: r["n_calls"] for r in score.jsonl(run / "preds_full.jsonl")}
    run_method(llm, "vote", items, run, {"max_tokens": 768, "vote_calls": calls}, workers=1)
    assert set(METHODS) == {p.stem[6:] for p in run.glob("preds_*.jsonl")}

    # resuming does not rerun or duplicate anything
    n_requests = len(llm.requests)
    run_method(llm, "full", items, run, {"max_tokens": 768}, workers=1)
    assert len(llm.requests) == n_requests
    assert len(score.jsonl(run / "preds_full.jsonl")) == 12
    # ...and refuses to mix settings in one run directory
    with pytest.raises(SystemExit):
        run_method(llm, "full", items, run, {"max_tokens": 256}, workers=1)

    preds = score.load_preds(run)
    acc = {r["method"]: r for r in score.accuracy_table(preds, key)}
    assert acc["full"]["accuracy"] == 1.0
    assert acc["control"]["accuracy"] == pytest.approx(4 / 12)
    assert acc["direct"]["accuracy"] == 0.5 and acc["direct"]["invalid"] == 6
    assert acc["cot"]["accuracy"] == pytest.approx(9 / 12)

    p = score.paired(preds, key, "full", "control", n_boot=500, seed=1)[0]
    assert (p["corrected"], p["overturned"], p["both_right"], p["both_wrong"]) == (8, 0, 4, 0)
    assert p["diff"] == pytest.approx(8 / 12) and p["ci95"][0] <= p["diff"] <= p["ci95"][1]
    assert p["mcnemar_p"] == pytest.approx(2 / 2 ** 8)

    cost = {r["method"]: r for r in score.cost_table(run, preds)}
    assert cost["direct"]["calls_per_item"] == 1
    assert cost["full"]["calls_per_item"] == cost["control"]["calls_per_item"] == 6
    assert cost["vote"]["calls_per_item"] == 6
    # the control re-reads its whole conversation, so it costs more input tokens per call
    assert cost["control"]["input_tokens_per_item"] > cost["full"]["input_tokens_per_item"]

    proc = {r["method"]: r for r in score.process_table(preds)}
    assert proc["full"]["verdicts"] == {"accepted": 12, "rejected": 12}

    sample = score.audit_sample(preds, key, "full", "control", n=6, seed=1)
    assert len(sample) == 6 and {s["kind"] for s in sample} == {"corrected"}


def test_statistics():
    assert score.mcnemar_exact(0, 0) == 1.0
    assert score.mcnemar_exact(5, 5) == 1.0
    assert score.mcnemar_exact(10, 0) == pytest.approx(2 / 1024)
    # all clusters identical -> zero-width interval at the mean
    lo, hi = score.cluster_bootstrap([1, 0] * 10, [f"c{i // 2}" for i in range(20)], 200, 0)
    assert lo == hi == 0.5
