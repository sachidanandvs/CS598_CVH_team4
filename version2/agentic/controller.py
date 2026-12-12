"""The propose -> verify -> predict loop for one question (plan §3)."""
from __future__ import annotations

import math

from .agents import FAMILIES, PASS
from .data import family
from .llm import letter_dist
from .protocol import answer_letters, extract_answer, protocol_parts


def direct(entry, root, client) -> dict:
    """B0: the paper's protocol prompt, greedy, max 4096 new tokens (eval_lvip settings).
    The same call's logprobs give P_direct over the option letters."""
    letters = answer_letters(entry)
    out = client.chat(protocol_parts(entry, root), max_tokens=4096, temperature=0.0, top_logprobs=20)
    ans, ok = extract_answer(out["text"], len(entry["options"]))
    dist = letter_dist(out["logprobs"], letters)
    return {"response": out["text"], "answer": ans, "extracted": ok, "dist": dist,
            "pt": out["pt"], "ct": out["ct"], "cached": out["cached"]}


def _softmax(xs, beta):
    m = max(xs)
    e = [math.exp(beta * (x - m)) for x in xs]
    z = sum(e)
    return [v / z for v in e]


def aggregate(fam, recs, letters, beta=5.0) -> dict[str, float] | None:
    alive = [r for r in recs if r["valid"] and r.get("option_p")]
    if not alive:
        return None
    w = _softmax([r["support"] for r in alive], beta)
    if fam.combine == "mixture":
        P = {L: 0.0 for L in letters}
        for wi, r in zip(w, alive):
            d = fam.option_dist(r)
            for L in letters:
                P[L] += wi * d[L]
        return P
    # conjunction: every accepted rule must hold -> weighted product of per-rule distributions
    logp = {L: 0.0 for L in letters}
    for wi, r in zip(w, alive):
        d = fam.option_dist(r)
        for L in letters:
            logp[L] += wi * len(alive) * math.log(max(d[L], 1e-6))
    m = max(logp.values())
    e = {L: math.exp(v - m) for L, v in logp.items()}
    z = sum(e.values())
    return {L: v / z for L, v in e.items()}


def solve(entry, root, client, pool, cfg, fam=None) -> dict:
    fam_name = family(entry)
    if fam is None:  # v3 passes its own family object (Verifier tolerance set)
        fam = FAMILIES[fam_name](entry, root, client, pool, k=cfg["k"])
    letters = fam.letters
    recs: list[dict] = []
    seen: set[str] = set()
    feedback: list[str] = []
    ties: list[str] = []
    rounds = []
    P = None
    stop_round = None
    for rnd in range(1, cfg["rounds"] + 1):
        new = [t for t in fam.propose(feedback, ties, rnd) if t.lower() not in seen]
        for t in new:
            seen.add(t.lower())
        # Verifier: every new theory on every example (fresh context per check)
        round_recs = []
        for t in new:
            checks = fam.verify(t)
            rec = {"theory": t, "round": rnd, "checks": checks,
                   "valid": fam.valid(checks), "support": fam.support(checks), "option_p": None}
            round_recs.append(rec)
        recs += round_recs
        # keep the top-M valid theories across rounds; only those reach the Predictor
        survivors = sorted([r for r in recs if r["valid"]], key=lambda r: -r["support"])[:cfg["m"]]
        for r in survivors:
            if r["option_p"] is None:
                r["option_p"] = fam.predict(r["theory"])
        P = aggregate(fam, survivors, letters, cfg["beta"])
        top2 = sorted(P.items(), key=lambda kv: -kv[1])[:2] if P else []
        conf = bool(P) and top2[0][1] >= cfg["tau"] and (top2[0][1] - top2[1][1]) >= cfg["margin"]
        rounds.append({"round": rnd, "new": len(new), "valid_new": sum(r["valid"] for r in round_recs),
                       "survivors": [r["theory"] for r in survivors], "P": P, "confident": conf})
        if conf:
            stop_round = rnd
            break
        # feedback for the next round: every theory tested so far, plus the tied options
        feedback = [fam.describe(r) for r in recs if r["option_p"] is not None or not r["valid"]][-10:]
        if P:
            ranked = sorted(P.items(), key=lambda kv: -kv[1])
            ties = [L for L, p in ranked if p >= 0.5 * ranked[0][1]][:3]
            if len(ties) < 2:
                ties = []
            if fam_name == "odd":
                ties = []  # the Proposer already sees all four images
        else:
            ties = []
            feedback.append("No theory so far holds for all the examples. Propose simpler, more general theories.")
    loop_answer = max(P, key=P.get) if P else None
    return {"family": fam_name, "theories": recs, "rounds": rounds, "P_loop": P,
            "loop_answer": loop_answer, "confident": stop_round is not None, "stop_round": stop_round,
            "calls": fam.calls}
