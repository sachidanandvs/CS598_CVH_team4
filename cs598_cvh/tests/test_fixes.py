"""Regression tests for the fixes made on 2026-12-10 (see session_logs plan, section 2)."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "tests"))

import pipeline  # noqa: E402
import score  # noqa: E402
from llm import summarize_costs  # noqa: E402
from parsing import parse_choice  # noqa: E402
from test_methods import FakeLLM, item, needs_data  # noqa: E402,F401

RULE = {"rules": [{"attribute": "color", "direction": "row", "rule": "each color once per row", "rationale": "r1"}]}
CONTRADICT = "contradict every listed rule"   # sentinel: the fake final check rejects all rule ids shown


def contradict_all(text):
    ids = sorted({int(x) for x in re.findall(r"\[(\d+)\] attribute", text)})
    return json.dumps({"results": [{"rule_id": i, "holds": False, "cells": ["r3c3"]} for i in ids]})


def brain_factory(final_check_reply, match_reply=None):
    def brain(kind, text, req):
        if kind == "propose":
            return json.dumps(RULE)
        if kind == "verify":
            return json.dumps({"checks": [], "verdict": "accepted", "contradicting_cells": []})
        if kind == "predict":
            return json.dumps({"features": [], "description": "blue"})
        if kind == "match":
            return match_reply or json.dumps({"satisfied": {"A": [1], "B": [1], "C": [], "D": []}, "choice": "A"})
        if kind == "final_check":
            return contradict_all(text) if final_check_reply == CONTRADICT else final_check_reply
        return "C"
    return brain


def test_parse_choice_letter_must_be_upper_case():
    assert parse_choice("The answer is a triangle with two dots.", list("ABCD")) is None
    assert parse_choice("Answer: a larger shape", list("ABCD")) is None
    assert parse_choice("so the answer is B", list("ABCD")) == "B"
    assert parse_choice(" (c). ", list("ABCD")) == "C"      # a bare letter is unambiguous


@needs_data
def test_unparsed_final_check_is_not_reported_as_verified(tmp_path, item):
    row = pipeline.full(FakeLLM(tmp_path, brain_factory('{"results": [{"rule_id": 1, "holds": fal')), item, {})
    assert row["pred"] == "A"
    assert row["trace"]["stop"] == "final_check_unparsed"
    assert "final_check_unparsed" in row["trace"]["fallbacks"]
    assert row["trace"]["n_rounds"] == 1


@needs_data
def test_no_history_restarts_are_sampled_and_reverified(tmp_path, item):
    llm = FakeLLM(tmp_path, brain_factory(CONTRADICT))
    row = pipeline.full_no_history(llm, item, {})
    t = row["trace"]
    # the same rule re-proposed in a restart is verified again, not dropped as a duplicate
    assert [(r["round"], r["verdict"]) for r in t["rules"]] == [(1, "accepted"), (2, "accepted"), (3, "accepted")]
    assert [x["accepted"] for x in t["rounds"] if "round" in x] == [[1], [2], [3]]
    calls = [json.loads(line) for line in (tmp_path / "calls.jsonl").read_text().splitlines()]
    props = [c for c in calls if c["step"].endswith("propose")]
    assert [(c["temperature"], c["sample_idx"]) for c in props] == [(0.0, 0), (0.7, 2), (0.7, 3)]
    # every other step stays greedy
    assert all(c["temperature"] == 0.0 for c in calls if not c["step"].endswith("propose"))
    # without memory, an option rejected in round 1 may be picked again
    assert [x["choice"] for x in t["rounds"] if "round" in x] == ["A", "A", "A"]


@needs_data
def test_round_one_is_identical_with_and_without_memory(tmp_path, item):
    a = FakeLLM(tmp_path / "a", brain_factory(CONTRADICT))
    b = FakeLLM(tmp_path / "b", brain_factory(CONTRADICT))
    pipeline.full(a, item, {})
    pipeline.full_no_history(b, item, {})
    first = lambda llm: [(r["kind"], r["text"]) for r in llm.requests][:5]  # noqa: E731  (round 1: 5 calls)
    assert first(a) == first(b)


@needs_data
def test_with_memory_a_rejected_option_is_not_picked_again(tmp_path, item):
    row = pipeline.full(FakeLLM(tmp_path, brain_factory(CONTRADICT)), item, {})
    choices = [x["choice"] for x in row["trace"]["rounds"] if "round" in x]
    assert len(set(choices)) == len(choices), choices
    assert row["trace"]["failed_options"] == choices
    assert row["pred"] not in row["trace"]["failed_options"]


@needs_data
def test_n_calls_counts_distinct_requests(tmp_path, item):
    llm = FakeLLM(tmp_path, brain_factory(CONTRADICT))
    row = pipeline.full(llm, item, {})
    assert row["n_calls"] == len(llm.requests)        # cache hits are not counted again
    costs = summarize_costs(tmp_path / "calls.jsonl")
    assert costs[("full", item.id)]["calls"] == len(llm.requests)


def test_missing_items_count_as_invalid():
    preds = {"full": {"a": {"id": "a", "pred": "A", "trace": {}}}}
    key = {"a": {"id": "a", "dataset": "d", "gold": "A"}, "b": {"id": "b", "dataset": "d", "gold": "B"}}
    assert score.add_missing(preds, ["a", "b"]) == {"full": 1}
    row = score.accuracy_table(preds, key)[0]
    assert (row["n"], row["accuracy"], row["invalid"], row["missing"]) == (2, 0.5, 1, 1)
