"""full_v2img: the team's proposer with version2's image-only checks and fusion.

Image-only: every check is a yes/no question the VLM answers by looking at
panels. No measured attributes, no symbolic solver.

What is kept from the team pipeline (pipeline.py)
  * PROPOSE prompt and the rule Tracker (attribute / direction / rule, dedup,
    history of accepted / rejected rules shown to the next round's proposer).
    Round 1 is byte-identical to `full`, so it is served from the call cache;
    rounds >= 2 sample at temperature 0.7 (version2), seeded by the round.

What comes from version2 (../version2/agentic, plan §3)
  * Verifier: for each rule, ONE image per check: a strip of the three panels of
    line 1 and of line 2 (rows, or columns if the rule's direction is column).
    Question: "Rule: ... Do these three panels follow this rule? Yes or No".
    P(Yes) is read from the first-token logprobs. Valid when every check has
    P >= 0.3 and the mean >= 0.5 (version2 PASS / REJECT).
  * Predictor: the same question on line 3 with each option pasted in as the
    third panel, one call per option. Replaces the text MATCH agent.
  * Aggregation: top-M valid rules (by support), conjunction = weighted product of
    the per-rule option distributions (odds-normalised P(Yes)), softmax(beta*support)
    weights. Stop when P(top) >= tau and margin >= m, else the next round.
  * Decision: fusion = argmax P_loop(o) * P_direct(o), where P_direct comes from the
    letter logprobs of the team's DIRECT prompt (same prompt and images as the
    `direct` baseline). No surviving rule -> the direct answer.
  * Dropped: text MATCH, FINAL_CHECK, CHOOSE tie-break.

The prediction (`pred`) is the fusion answer; the trace also stores the loop-only,
gated and direct answers so score_v2img.py can report them from the same run.
"""
from __future__ import annotations

import math
import threading
from pathlib import Path

from PIL import Image

import baselines
import prompts
from data import Item
from llm import user
from parsing import parse_choice
from data import grid_parts
from parsing import parse_json
from pipeline import DEFAULTS, Fresh, Rule, Tracker

V2 = {"rounds": 3, "m": 3, "tau": 0.7, "margin": 0.3, "beta": 5.0}
PASS, REJECT = 0.5, 0.3
STRIP_DIR: Path | None = None          # set by run.py to <run>/strips
_strip_lock = threading.Lock()


# ---- probabilities from logprobs (same logic as version2/agentic/llm.py) -------
def yes_from_logprobs(lp: list[dict]) -> float:
    if not lp:
        return 0.5
    y = n = 0.0
    for tok, l in lp[0]["top"]:
        w = tok.strip().strip("*").lower()
        if w in ("yes", "true"):
            y += math.exp(l)
        elif w in ("no", "false"):
            n += math.exp(l)
    return 0.5 if y + n < 1e-6 else y / (y + n)


def letter_dist(lp: list[dict], letters: list[str]) -> dict[str, float] | None:
    for pos in lp:
        if pos["t"].strip().lstrip("(").strip() in letters:
            mass = {L: 0.0 for L in letters}
            for tok, l in pos["top"]:
                t = tok.strip().lstrip("(").strip()
                if t in mass:
                    mass[t] += math.exp(l)
            z = sum(mass.values())
            return {L: v / z for L, v in mass.items()} if z > 0 else None
    return None


def odds_norm(p: dict[str, float]) -> dict[str, float]:
    w = {}
    for k, v in p.items():
        v = min(max(v, 1e-4), 1 - 1e-4)
        w[k] = v / (1 - v)
    z = sum(w.values())
    return {k: x / z for k, x in w.items()}


# ---- image tool: three panels as one strip (version2 data.strip) -------------
def _strip(paths: list[Path], vertical: bool, cell: int = 0, gap: int = 6) -> Image.Image:
    ims = [Image.open(p).convert("RGB") for p in paths]
    cell = cell or max(max(i.size) for i in ims)
    tiles = []
    for im in ims:
        im = im.copy()
        im.thumbnail((cell, cell))
        t = Image.new("RGB", (cell, cell), "white")
        t.paste(im, ((cell - im.width) // 2, (cell - im.height) // 2))
        tiles.append(t)
    n = len(tiles)
    long_side = n * cell + (n + 1) * gap
    size = (cell + 2 * gap, long_side) if vertical else (long_side, cell + 2 * gap)
    canvas = Image.new("RGB", size, "black")
    for i, t in enumerate(tiles):
        off = gap + i * (cell + gap)
        canvas.paste(t, (gap, off) if vertical else (off, gap))
    return canvas


def line_image(item: Item, direction: str, k: int, option: str | None = None) -> Path:
    """Line k (1-3) of the grid as a strip; for k = 3 the option fills the missing cell."""
    if direction == "row":
        rcs = [f"{k}{c}" for c in (1, 2, 3)]
    else:
        rcs = [f"{r}{k}" for r in (1, 2, 3)]
    name = f"{item.id}_{direction}{k}" + (f"_{option}" if option else "") + ".png"
    out = STRIP_DIR / item.id / name
    if out.exists():
        return out
    paths = [item.cells[rc] if rc != "33" else item.options[option] for rc in rcs]
    cell = max(max(Image.open(item.cells["11"]).size), 1)
    img = _strip(paths, vertical=(direction == "column"), cell=cell)
    with _strip_lock:
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(f".{threading.get_ident()}.tmp.png")
        img.save(tmp)
        tmp.replace(out)
    return out


# ---- agents ------------------------------------------------------------------
def _rule_text(r: Rule) -> str:
    return f"{r.attribute}: {r.rule}" if r.attribute else r.rule


def _yes(llm, item: Item, step: str, rule: Rule, img: Path) -> float:
    what = ("Three panels of a visual puzzle row, left to right:" if rule.direction == "row"
            else "Three panels of a visual puzzle column, top to bottom:")
    parts = [what, img, f"\nRule: {_rule_text(rule)}\nDo these three panels follow this rule?"
             "\nAnswer with a single word: Yes or No."]
    out = llm.chat_full([user(*parts)], item_id=item.id, method="full_v2img", step=step,
                        max_tokens=1, temperature=0.0, top_logprobs=20)
    return yes_from_logprobs(out.get("logprobs", []))


def direct_dist(llm, item: Item) -> dict:
    out = llm.chat_full(baselines._question(item, prompts.DIRECT), item_id=item.id,
                        method="full_v2img", step="direct", max_tokens=baselines.DIRECT_MAX_TOKENS,
                        temperature=0.0, top_logprobs=20)
    return {"output": out["text"], "answer": parse_choice(out["text"], item.labels),
            "dist": letter_dist(out.get("logprobs", []), item.labels)}


def aggregate(recs: list[dict], letters: list[str], beta: float) -> dict[str, float] | None:
    alive = [r for r in recs if r["valid"] and r.get("option_p")]
    if not alive:
        return None
    sup = [r["support"] for r in alive]
    mx = max(sup)
    e = [math.exp(beta * (s - mx)) for s in sup]
    w = [v / sum(e) for v in e]
    logp = {L: 0.0 for L in letters}
    for wi, r in zip(w, alive):
        d = odds_norm(r["option_p"])
        for L in letters:
            logp[L] += wi * len(alive) * math.log(max(d[L], 1e-6))
    m = max(logp.values())
    ex = {L: math.exp(v - m) for L, v in logp.items()}
    z = sum(ex.values())
    return {L: v / z for L, v in ex.items()}


def propose(ctx, item: Item, tracker: Tracker, round_: int, cfg: dict) -> tuple[list[Rule], str]:
    """The team PROPOSE prompt + rule history. As in version2, round 1 is greedy (identical
    to `full`, so cached) and later rounds sample at 0.7 seeded by the round, so a round
    whose history is unchanged (e.g. nothing parsed) is not an exact repeat."""
    text = prompts.PROPOSE.format(max_rules=cfg["max_rules"], history=tracker.history_text())
    out = ctx.ask(f"r{round_}.propose", [text, *grid_parts(item)], cfg["max_tokens"],
                  temperature=0.0 if round_ == 1 else 0.7, sample_idx=0 if round_ == 1 else round_)
    data = parse_json(out)
    raw = data.get("rules", []) if isinstance(data, dict) else data if isinstance(data, list) else []
    rules = [tracker.add(round_, r) for r in raw[: cfg["max_rules"]]
             if isinstance(r, dict) and str(r.get("rule", "")).strip()]
    return rules, out


def solve(llm, item: Item, cfg: dict) -> dict:
    cfg = {**DEFAULTS, **V2, **cfg, "no_history": False}
    ctx = Fresh(llm, item.id, "full_v2img")       # used only by the team proposer
    letters = item.labels
    d = direct_dist(llm, item)
    tracker = Tracker()
    recs: list[dict] = []
    rounds: list[dict] = []
    P, stop_round, n_yes = None, None, 0
    for rnd in range(1, cfg["rounds"] + 1):
        new_rules, prop_out = propose(ctx, item, tracker, rnd, cfg)
        new = [r for r in new_rules if r.verdict != "duplicate"]
        for r in new:
            checks = [(f"{r.direction} {k}", _yes(llm, item, f"r{rnd}.verify.{r.id}", r,
                                                  line_image(item, r.direction, k))) for k in (1, 2)]
            n_yes += 2
            support = sum(p for _, p in checks) / len(checks)
            valid = all(p >= REJECT for _, p in checks) and support >= PASS
            r.verdict = "accepted" if valid else "rejected"
            recs.append({"rule_id": r.id, "round": rnd, "direction": r.direction, "text": _rule_text(r),
                         "checks": checks, "support": support, "valid": valid, "option_p": None})
        tracker.snapshot()
        survivors = sorted([x for x in recs if x["valid"]], key=lambda x: -x["support"])[: cfg["m"]]
        for x in survivors:
            if x["option_p"] is None:
                rule = next(r for r in tracker.rules if r.id == x["rule_id"])
                x["option_p"] = {L: _yes(llm, item, f"r{rnd}.predict.{rule.id}.{L}", rule,
                                         line_image(item, rule.direction, 3, L)) for L in letters}
                n_yes += len(letters)
        P = aggregate(survivors, letters, cfg["beta"])
        top2 = sorted(P.values(), reverse=True)[:2] if P else []
        conf = bool(P) and top2[0] >= cfg["tau"] and top2[0] - top2[1] >= cfg["margin"]
        rounds.append({"round": rnd, "propose_output": prop_out, "new": [x.id for x in new],
                       "survivors": [x["rule_id"] for x in survivors], "P": P, "confident": conf})
        if conf:
            stop_round = rnd
            break

    loop = max(P, key=P.get) if P else None
    if P and d["dist"]:
        f = {L: P[L] * d["dist"].get(L, 1e-6) for L in letters}
        fusion = max(f, key=f.get)
    else:
        fusion = loop or d["answer"]
    answers = {"direct": d["answer"], "loop": loop or d["answer"],
               "gated": loop if (stop_round and loop) else d["answer"], "fusion": fusion}
    return {"id": item.id, "method": "full_v2img", "pred": fusion,
            "n_calls": 1 + ctx.n_calls + n_yes,
            "trace": {"answers": answers, "direct": d, "P_loop": P, "confident": stop_round is not None,
                      "stop_round": stop_round, "n_rounds": len(rounds), "checks": recs,
                      "rules": [{"id": r.id, "round": r.round, "attribute": r.attribute,
                                 "direction": r.direction, "rule": r.rule, "verdict": r.verdict}
                                for r in tracker.rules],
                      "rounds": rounds}}
