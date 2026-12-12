"""Propose -> verify -> select -> final check, in rounds.

One schedule serves two conditions, which differ only in what context the
model sees at each step:

  full     every step is a fresh, single-message conversation. The verifier
           gets the rule and the grid, never the proposer's explanation or
           the options.
  control  the same steps, in the same order, with the same message text and
           the same images, appended to ONE growing conversation, so the
           model keeps all of its earlier reasoning.

Ablations of the full system (cfg flags):
  verifier_sees_rationale  the verifier is also given the proposer's explanation
  no_history               no memory across rounds: each round after a failed
                           final check is an independent restart. The proposer
                           is not told what was examined, rules are not
                           de-duplicated against earlier rounds, selection uses
                           only the current round's rules, and options rejected
                           by earlier final checks are not remembered. Because a
                           memoryless greedy restart would repeat round 1
                           exactly, the proposer of a restart samples at
                           restart_temperature (seeded by round); every other
                           step stays greedy. Round 1 is identical in both
                           variants.

Calls per round: 1 propose + up to max_rules verify + predict + match + final
check. With the defaults that is at most 8 per round, 24 over three rounds,
plus at most one fallback choice. n_calls counts distinct requests: a step
whose prompt repeats an earlier step of the same item is answered from the
cache and not counted again.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

import prompts
from data import Item, grid_parts, option_parts
from llm import assistant, user
from parsing import norm_cells, parse_choice, parse_json

DEFAULTS = {
    "max_rounds": 3,
    "max_rules": 4,
    "max_tokens": 768,
    "choice_max_tokens": 16,
    "verifier_sees_rationale": False,
    "no_history": False,
    "restart_temperature": 0.7,   # proposer of a no_history restart (rounds >= 2)
}


# ---- contexts ---------------------------------------------------------------
class Fresh:
    """Every step starts a new conversation."""

    def __init__(self, llm, item_id: str, method: str) -> None:
        self.llm, self.item_id, self.method = llm, item_id, method
        self.n_calls = 0
        self._seen: set[str] = set()

    def ask(self, step: str, parts: list, max_tokens: int,
            temperature: float = 0.0, sample_idx: int = 0) -> str:
        fingerprint = json.dumps([[str(p) for p in parts], max_tokens, temperature, sample_idx])
        if fingerprint not in self._seen:   # a repeated prompt is a cache hit, not a new call
            self._seen.add(fingerprint)
            self.n_calls += 1
        return self.llm.chat([user(*parts)], item_id=self.item_id, method=self.method,
                             step=step, max_tokens=max_tokens, temperature=temperature,
                             sample_idx=sample_idx, seed=sample_idx if temperature > 0 else None)


class SingleConversation(Fresh):
    """Every step is appended to one conversation that keeps all earlier turns."""

    def __init__(self, llm, item_id: str, method: str) -> None:
        super().__init__(llm, item_id, method)
        self.history: list[dict] = []

    def ask(self, step: str, parts: list, max_tokens: int,
            temperature: float = 0.0, sample_idx: int = 0) -> str:
        self.n_calls += 1   # the conversation grows, so no two requests are identical
        self.history.append(user(*parts))
        out = self.llm.chat(self.history, item_id=self.item_id, method=self.method,
                            step=step, max_tokens=max_tokens, temperature=temperature,
                            sample_idx=sample_idx, seed=sample_idx if temperature > 0 else None)
        self.history.append(assistant(out))
        return out


# ---- rule record ------------------------------------------------------------
@dataclass
class Rule:
    id: int
    round: int
    attribute: str
    direction: str
    rule: str
    rationale: str
    verdict: str = "unverified"          # accepted | rejected | uncertain | duplicate
    cited_cells: list[str] = field(default_factory=list)
    contradicting_cells: list[str] = field(default_factory=list)
    checks: list = field(default_factory=list)
    parse_error: bool = False
    duplicate_of: int | None = None

    def key(self) -> tuple:
        return (self.direction, " ".join(self.attribute.lower().split()),
                " ".join(self.rule.lower().split()))

    def line(self) -> str:
        return f"[{self.id}] attribute: {self.attribute}; direction: {self.direction}; rule: {self.rule}"


class Tracker:
    def __init__(self) -> None:
        self.rules: list[Rule] = []
        self.contradictions: set[tuple[str, int]] = set()   # (option, rule id) from final checks
        self.failed_options: list[str] = []                 # options a final check rejected
        self.snapshots: list[list[dict]] = []               # rule history after each round

    def add(self, round_: int, raw: dict, across_rounds: bool = True) -> Rule:
        """across_rounds=False (no memory): de-duplicate only within this round."""
        direction = str(raw.get("direction", "")).strip().lower()
        direction = "column" if direction.startswith("col") else "row"
        r = Rule(len(self.rules) + 1, round_, str(raw.get("attribute", "")).strip(),
                 direction, str(raw.get("rule", "")).strip(), str(raw.get("rationale", "")).strip())
        prior = next((p for p in self.rules if p.key() == r.key()
                      and (across_rounds or p.round == round_)), None)
        if prior is not None:   # a rule that reappears keeps its earlier verdict
            r.verdict, r.duplicate_of = "duplicate", prior.id
        self.rules.append(r)
        return r

    def accepted(self, only_round: int | None = None) -> list[Rule]:
        return [r for r in self.rules if r.verdict == "accepted"
                and (only_round is None or r.round == only_round)]

    def history_text(self) -> str:
        seen = [r for r in self.rules if r.verdict in ("accepted", "rejected", "uncertain")]
        if not seen:
            return ""
        lines = "\n".join(f"- {r.verdict.upper()}: {r.line()[len(str(r.id)) + 3:]}"
                          + (f" (contradicted at {', '.join(r.contradicting_cells)})"
                             if r.contradicting_cells else "")
                          for r in seen)
        return prompts.HISTORY_HEADER.format(lines=lines)

    def snapshot(self) -> None:
        self.snapshots.append([asdict(r) for r in self.rules])


# ---- steps ------------------------------------------------------------------
def _rules_text(rules: list[Rule]) -> str:
    return "\n".join(r.line() for r in rules)


def propose(ctx, item: Item, tracker: Tracker, round_: int, cfg: dict) -> tuple[list[Rule], str]:
    history = "" if cfg["no_history"] else tracker.history_text()
    text = prompts.PROPOSE.format(max_rules=cfg["max_rules"], history=history)
    restart = cfg["no_history"] and round_ > 1      # memoryless restart: sample, seeded by round
    out = ctx.ask(f"r{round_}.propose", [text, *grid_parts(item)], cfg["max_tokens"],
                  temperature=cfg["restart_temperature"] if restart else 0.0,
                  sample_idx=round_ if restart else 0)
    data = parse_json(out)
    raw_rules = data.get("rules", []) if isinstance(data, dict) else data if isinstance(data, list) else []
    rules = [tracker.add(round_, r, across_rounds=not cfg["no_history"]) for r in raw_rules[: cfg["max_rules"]]
             if isinstance(r, dict) and str(r.get("rule", "")).strip()]
    return rules, out


def verify(ctx, item: Item, rule: Rule, round_: int, cfg: dict) -> str:
    plural = "rows" if rule.direction == "row" else "columns"
    text = prompts.VERIFY.format(
        attribute=rule.attribute, direction=rule.direction, rule=rule.rule,
        rationale=(prompts.VERIFY_RATIONALE.format(rationale=rule.rationale)
                   if cfg["verifier_sees_rationale"] and rule.rationale else ""),
        lines=f"first two {plural}", line_example=f"{rule.direction} 1",
    )
    out = ctx.ask(f"r{round_}.verify.{rule.id}", [text, *grid_parts(item)], cfg["max_tokens"])
    data = parse_json(out)
    verdict = str(data.get("verdict", "")).strip().lower() if isinstance(data, dict) else ""
    if verdict not in ("accepted", "rejected", "uncertain"):
        rule.verdict, rule.parse_error = "uncertain", True
        return out
    rule.verdict = verdict
    rule.checks = data.get("checks", []) if isinstance(data.get("checks"), list) else []
    rule.cited_cells = norm_cells([c.get("cells", []) for c in rule.checks if isinstance(c, dict)])
    rule.contradicting_cells = norm_cells(data.get("contradicting_cells", []))
    return out


def predict(ctx, item: Item, rules: list[Rule], round_: int, cfg: dict) -> tuple[str, str]:
    text = prompts.PREDICT.format(rules=_rules_text(rules))
    out = ctx.ask(f"r{round_}.predict", [text, *grid_parts(item)], cfg["max_tokens"])
    data = parse_json(out)
    desc = ""
    if isinstance(data, dict):
        desc = str(data.get("description", "")).strip()
        feats = [f"{f.get('attribute', '')}: {f.get('predicted', '')}"
                 for f in data.get("features", []) if isinstance(f, dict)]
        if feats:
            desc = (desc + " " if desc else "") + "(" + "; ".join(feats) + ")"
    return desc or out.strip()[:600], out


def match(ctx, item: Item, rules: list[Rule], prediction: str, round_: int, cfg: dict):
    example = ", ".join(f"\"{label}\": [{rules[0].id}]" for label in item.labels[:2]) + ", ..."
    text = prompts.MATCH.format(rules=_rules_text(rules), prediction=prediction,
                                satisfied_example=example)
    out = ctx.ask(f"r{round_}.match", [text, *option_parts(item)], cfg["max_tokens"])
    data = parse_json(out)
    ids = {r.id for r in rules}
    satisfied = {label: set() for label in item.labels}
    choice = None
    if isinstance(data, dict):
        table = data.get("satisfied", {})
        if isinstance(table, dict):
            for label, vals in table.items():
                label = str(label).strip().upper()[-1:]
                if label in satisfied and isinstance(vals, list):
                    satisfied[label] = {int(v) for v in vals
                                        if str(v).strip().lstrip("-").isdigit() and int(v) in ids}
        choice = parse_choice(str(data.get("choice", "")), item.labels)
    return satisfied, choice, out


def final_check(ctx, item: Item, option: str, rules: list[Rule], round_: int, cfg: dict):
    text = prompts.FINAL_CHECK.format(rules=_rules_text(rules))
    out = ctx.ask(f"r{round_}.final_check", [text, item.completed[option]], cfg["max_tokens"])
    data = parse_json(out)
    ids = {r.id for r in rules}
    failed, cells, parse_error = [], [], True
    if isinstance(data, dict) and isinstance(data.get("results"), list):
        parse_error = False
        for res in data["results"]:
            if not isinstance(res, dict) or not str(res.get("rule_id", "")).strip().isdigit():
                continue
            rid = int(res["rule_id"])
            if rid in ids and res.get("holds") is False and rid not in failed:
                failed.append(rid)
                cells += norm_cells(res.get("cells", []))
    return failed, cells, parse_error, out


def choose(ctx, item: Item, labels: list[str], step: str, cfg: dict) -> tuple[str | None, str]:
    text = prompts.CHOOSE.format(labels=", ".join(labels))
    out = ctx.ask(step, [text, *grid_parts(item, with_cells=False), *option_parts(item, labels)],
                  cfg["choice_max_tokens"])
    return parse_choice(out, labels), out


def _candidates(item: Item, tracker: Tracker, cfg: dict) -> list[str]:
    """With memory, options a final check already rejected are out of the running
    (unless every option has been rejected). Without memory, all options remain."""
    if cfg["no_history"]:
        return item.labels
    left = [label for label in item.labels if label not in tracker.failed_options]
    return left or item.labels


def _best(item: Item, satisfied: dict[str, set], tracker: Tracker,
          candidates: list[str]) -> tuple[list[str], dict[str, int]]:
    scores = {label: len({r for r in satisfied.get(label, set())
                          if (label, r) not in tracker.contradictions})
              for label in item.labels}
    top = max(scores[label] for label in candidates)
    return [label for label in candidates if scores[label] == top], scores


# ---- the schedule -----------------------------------------------------------
def solve(llm, item: Item, cfg: dict, method: str, single_conversation: bool) -> dict:
    cfg = {**DEFAULTS, **cfg}
    ctx = (SingleConversation if single_conversation else Fresh)(llm, item.id, method)
    tracker = Tracker()
    rounds: list[dict] = []
    satisfied: dict[str, set] = {}
    fallbacks: list[str] = []
    pred, stop = None, "max_rounds"

    for rnd in range(1, cfg["max_rounds"] + 1):
        log: dict = {"round": rnd}
        rounds.append(log)
        new_rules, log["propose_output"] = propose(ctx, item, tracker, rnd, cfg)
        log["verify_outputs"] = {r.id: verify(ctx, item, r, rnd, cfg)
                                 for r in new_rules if r.verdict != "duplicate"}
        log["reappeared"] = [r.id for r in new_rules if r.verdict == "duplicate"]
        tracker.snapshot()

        accepted = tracker.accepted(only_round=rnd if cfg["no_history"] else None)
        log["accepted"] = [r.id for r in accepted]
        if not accepted:
            continue

        prediction, log["predict_output"] = predict(ctx, item, accepted, rnd, cfg)
        satisfied, stated, log["match_output"] = match(ctx, item, accepted, prediction, rnd, cfg)
        tied, log["scores"] = _best(item, satisfied, tracker, _candidates(item, tracker, cfg))
        if len(tied) == 1:
            choice = tied[0]
        elif stated in tied:          # tie: the selector's own pick among the tied options
            choice = stated
            log["tie"] = tied
        else:
            choice, log["tiebreak_output"] = choose(ctx, item, tied, f"r{rnd}.tiebreak", cfg)
            log["tie"] = tied
            choice = choice or tied[0]
        log["choice"] = choice

        failed, cells, perr, log["final_check_output"] = final_check(ctx, item, choice, accepted, rnd, cfg)
        log["final_check"] = {"contradicted_rules": failed, "cells": cells, "parse_error": perr}
        if perr:
            # The check gave no usable answer; a repeat of the same prompt would give the
            # same output. Keep the rule-based choice, but do not report it as verified.
            pred, stop = choice, "final_check_unparsed"
            fallbacks.append("final_check_unparsed")
            if "tie" in log:
                fallbacks.append("tie")
            break
        if not failed:
            pred, stop = choice, "verified"
            if "tie" in log:
                fallbacks.append("tie")
            break
        tracker.contradictions |= {(choice, r) for r in failed}
        if choice not in tracker.failed_options:
            tracker.failed_options.append(choice)

    if pred is None:
        have_rules = bool(satisfied) and bool(tracker.accepted())
        if have_rules:
            tied, scores = _best(item, satisfied, tracker, _candidates(item, tracker, cfg))
            if len(tied) == 1:
                pred = tied[0]
            else:
                fallbacks.append("tie")
                pred, out = choose(ctx, item, tied, "final.tiebreak", cfg)
                rounds.append({"final_tiebreak": tied, "output": out, "scores": scores})
        else:
            stop = "no_rule_survived"
            fallbacks.append("no_rule")
            pred, out = choose(ctx, item, item.labels, "final.no_rule", cfg)
            rounds.append({"final_no_rule_output": out})

    return {
        "id": item.id, "method": method, "pred": pred, "n_calls": ctx.n_calls,
        "trace": {
            "stop": stop, "fallbacks": fallbacks, "n_rounds": sum("round" in r for r in rounds),
            "rules": [asdict(r) for r in tracker.rules],
            "rule_history_by_round": tracker.snapshots,
            "contradictions": [list(c) for c in sorted(tracker.contradictions)],
            "failed_options": tracker.failed_options,
            "rounds": rounds,
        },
    }


def full(llm, item, cfg):
    return solve(llm, item, cfg, "full", single_conversation=False)


def control(llm, item, cfg):
    return solve(llm, item, cfg, "control", single_conversation=True)


def full_verifier_rationale(llm, item, cfg):
    return solve(llm, item, {**cfg, "verifier_sees_rationale": True}, "full_verifier_rationale", False)


def full_no_history(llm, item, cfg):
    return solve(llm, item, {**cfg, "no_history": True}, "full_no_history", False)
