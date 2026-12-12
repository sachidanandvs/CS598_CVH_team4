"""Plan v3: hypothesise -> eliminate -> contrast -> duel.

    Stage 1  Proposer + Verifier (the v1 loop; the Verifier tolerates one failing example).
             The Predictor becomes an ELIMINATOR: a verified theory may only remove options
             it clearly rejects (P(yes) < elim); it never ranks the options that pass.
    Stage 2  Judge: head-to-head duels among the surviving options, each pair in both
             orders (round-robin). For matrices a Contraster first states, in one sentence,
             what differs between the two candidates, and the Judge sees that sentence.
    Stage 3  (optional, cfg["round2"]) if the top two are unresolved, the Contraster states
             their difference, the Proposer proposes theories that separate them, the
             Verifier checks them on the examples, and a verified theory that accepts one
             and rejects the other decides between the two.

Every judgement is a model call. Code only crops / enlarges / lays out images and adds
up the agents' votes. The direct prompt is never consulted.

Family settings (fixed before the dev run; see session_logs/2026-12-11_duel_probes_and_plan_v3.md):
    concept, arc     theories eliminate, then duels among the survivors
    matrix           no theories; Contraster + Judge over all options (row strips, 2x)
    odd (CVR)        no theories; Judge compares "groups of three" (which group is uniform)
    kiva, generic    v1 loop answer when it stops confident; otherwise duels among its tied options
"""
from __future__ import annotations

import math

from PIL import Image

from . import data as D
from .agents import FAMILIES, PASS
from .controller import solve as v1_solve
from .data import family

ASK = "\nAnswer with a single digit: 1 or 2."


def up(im, s: int = 2) -> Image.Image:
    if isinstance(im, str):
        im = D._open(im)
    return im.resize((im.width * s, im.height * s), Image.BICUBIC)


def p_first(lp: list[dict]) -> float:
    """P('1') / (P('1') + P('2')) from the first generated token."""
    if not lp:
        return 0.5
    a = b = 0.0
    for tok, l in lp[0]["top"]:
        w = tok.strip().strip("*").strip(".")
        if w == "1":
            a += math.exp(l)
        elif w == "2":
            b += math.exp(l)
    return a / (a + b) if a + b > 1e-9 else 0.5


class Duels:
    """Contraster + Judge for one question. duel(a, b) -> P(candidate a beats candidate b)
    when a is shown first."""

    def __init__(self, fam, fam_name: str) -> None:
        self.f, self.name = fam, fam_name
        self.c = fam.c
        self.contrasts: dict[str, str] = {}
        if fam_name == "matrix":
            self.cells = fam.cells
            self.cell = max(self.cells[0].size)
            self.r1 = up(D.strip(self.cells[0:3], self.cell))
            self.r2 = up(D.strip(self.cells[3:6], self.cell))
        if fam_name == "odd":
            self.imgs = [D._open(o) for o in fam.opts]

    # -- bookkeeping -----------------------------------------------------
    def _chat(self, role, parts, max_tokens, top_logprobs=0):
        out = self.c.chat(parts, max_tokens=max_tokens, temperature=0.0, top_logprobs=top_logprobs)
        self.f.calls.append({"role": role, "pt": out["pt"], "ct": out["ct"], "cached": out["cached"]})
        return out

    # -- Contraster --------------------------------------------------------
    def contrast_matrix(self, a: int, b: int) -> str:
        o = self.f.opts
        pair = up(D.strip([D._open(o[a]), D._open(o[b])], self.cell))
        txt = self._chat("contraster", [
            ("text", "Two panels side by side: panel 1 (left) and panel 2 (right).\n"), ("image", pair),
            ("text", "\nIn ONE short sentence, state the visible difference between panel 1 and panel 2 "
                     "(shape type, size, shade/colour, number of shapes, position, lines). "
                     "Example: 'The shape in panel 2 is darker than in panel 1.'")], 60)["text"]
        d = txt.strip().split("\n")[0]
        self.contrasts[f"{a},{b}"] = d
        return d

    def contrast_images(self, a: int, b: int) -> str:
        """Round 2 (concept / arc): what separates two full candidate images."""
        o = self.f.opts
        hint = getattr(self.f, "hint", "")
        txt = self._chat("contraster", [
            ("text", "Candidate 1:"), ("image", o[a]), ("text", "\nCandidate 2:"), ("image", o[b]),
            ("text", f"\n{hint}\nIn ONE short sentence, state the most important difference between what "
                     "candidate 1 shows and what candidate 2 shows.")], 80)["text"]
        d = txt.strip().split("\n")[0]
        self.contrasts[f"r2:{a},{b}"] = d
        return d

    # -- Judge prompts -------------------------------------------------------
    def parts(self, a: int, b: int) -> list:
        f, o = self.f, self.f.opts
        if self.name == "concept":
            pre = [("text", "Here are 6 example images that all share one specific concept.\n")]
            for i, p in enumerate(f.qpaths):
                pre += [("text", f"\nExample {i+1}:"), ("image", p)]
            pre.append(("text", f"\n\n{f.hint}"))
            return pre + [("text", "\n\nTwo candidate images follow. Exactly one of them shows the same concept as the examples.\nCandidate 1:"), ("image", o[a]),
                          ("text", "\nCandidate 2:"), ("image", o[b]),
                          ("text", "\nWhich candidate shows the same concept as the 6 examples?" + ASK)]
        if self.name == "matrix":
            d = self.contrast_matrix(a, b)
            v1 = up(D.strip(self.cells[6:8] + [D._open(o[a])], self.cell))
            v2 = up(D.strip(self.cells[6:8] + [D._open(o[b])], self.cell))
            return [("text", "A 3x3 visual puzzle. Rows 1 and 2 follow the same rules from left to right.\nRow 1:"), ("image", self.r1),
                    ("text", "\nRow 2:"), ("image", self.r2),
                    ("text", "\n\nTwo versions of row 3 follow; they differ only in the last panel. Exactly one version follows the same rules as rows 1 and 2.\nVersion 1:"), ("image", v1),
                    ("text", "\nVersion 2:"), ("image", v2),
                    ("text", f"\nDifference between the two last panels (panel 1 = version 1, panel 2 = version 2): {d}\n"
                             "Look at how that attribute behaves across rows 1 and 2, then decide.\n"
                             "Which version of row 3 follows the same rules as rows 1 and 2?" + ASK)]
        if self.name == "arc":
            pre = [("text", "These input -> output grid pairs all follow one transformation rule.\n")]
            for i, (bf, af) in enumerate(f.pairs):
                pre += [("text", f"\nExample {i+1} input:"), ("image", bf), ("text", "Output:"), ("image", af)]
            return pre + [("text", "\n\nTwo candidate outputs for a NEW input (not shown) follow. Exactly one is a correct output of the rule.\nCandidate 1:"), ("image", o[a]),
                          ("text", "\nCandidate 2:"), ("image", o[b]), ("text", "\nWhich candidate is the correct output?" + ASK)]
        if self.name == "odd":
            n = len(self.imgs)
            g1 = up(D.strip([self.imgs[k] for k in range(n) if k != a]))   # the images left when a is removed
            g2 = up(D.strip([self.imgs[k] for k in range(n) if k != b]))
            return [("text", "Two groups of three images follow. In exactly one group all three images follow the same "
                             "visual rule (about shape, size, rotation/reflection, position, count, colour, contact or alignment); "
                             "the other group contains one image that breaks the rule.\nGroup 1:"), ("image", g1),
                    ("text", "\nGroup 2:"), ("image", g2),
                    ("text", "\nIn which group do all three images follow the same rule?" + ASK)]
        if self.name == "kiva":
            return [("text", "Example of a transformation: the left half shows an object BEFORE and the right half shows it AFTER.\n"),
                    ("image", f.example),
                    ("text", "\n\nTwo candidate pairs follow. In each, the left side is a new object BEFORE and the right side is a candidate AFTER. "
                             "Exactly one pair applies the same transformation as the example.\nPair 1:"), ("image", f.pairs[f.letters[a]]),
                    ("text", "\nPair 2:"), ("image", f.pairs[f.letters[b]]),
                    ("text", "\nWhich pair shows the same transformation as the example?" + ASK)]
        # generic (STARE)
        return f._question() + [("text", "\n\nTwo candidate answers follow. Exactly one of them is correct.\nCandidate 1:"), ("image", o[a]),
                                ("text", "\nCandidate 2:"), ("image", o[b]),
                                ("text", "\nWhich candidate is the correct answer to the task?" + ASK)]

    def duel(self, a: int, b: int) -> float:
        return p_first(self._chat("judge", self.parts(a, b), 1, top_logprobs=20)["logprobs"])


def tournament(duels: Duels, pool_idx: list[int], cpool, prior: dict | None = None) -> dict:
    """Round-robin, both orders. Returns per-option soft scores and the ordered ranking.
    Exact ties are broken by `prior` (the theory stage's own option scores), if given."""
    prior = prior or {}
    if len(pool_idx) == 1:
        return {"p": {}, "score": {pool_idx[0]: 0.0}, "rank": list(pool_idx), "top_margin": 1.0}
    futs = {(i, j): cpool.submit(duels.duel, i, j) for i in pool_idx for j in pool_idx if i != j}
    p = {ij: f.result() for ij, f in futs.items()}
    w = lambda i, j: (p[(i, j)] + 1 - p[(j, i)]) / 2  # noqa: E731
    score = {i: sum(w(i, j) for j in pool_idx if j != i) for i in pool_idx}
    rank = sorted(pool_idx, key=lambda i: (-round(score[i], 6), -prior.get(i, 0.0)))
    return {"p": {f"{i},{j}": v for (i, j), v in p.items()}, "score": score, "rank": rank,
            "top_margin": w(rank[0], rank[1])}


def round2(fam, duels: Duels, a: int, b: int, stage1: dict | None, cfg) -> dict:
    """The top two are unresolved: go back to the examples with a hypothesis aimed at
    what separates them. A verified theory decides only when it accepts one candidate
    and clearly rejects the other."""
    L = fam.letters
    diff = duels.contrast_images(a, b)
    old = stage1["theories"] if stage1 else []
    feedback = [fam.describe(r) for r in old if r["option_p"] is not None or not r["valid"]][-8:]
    feedback.append(f"Candidates {L[a]} and {L[b]} are still tied. They differ as follows "
                    f"(candidate 1 = {L[a]}, candidate 2 = {L[b]}): {diff}")
    seen = {r["theory"].lower() for r in old}
    new = [t for t in fam.propose(feedback, [L[a], L[b]], 2) if t.lower() not in seen]
    recs, vote = [], 0.0
    for t in new:
        checks = fam.verify(t)
        rec = {"theory": t, "checks": checks, "valid": fam.valid(checks), "support": fam.support(checks), "pair_p": None}
        if rec["valid"]:
            op = fam.predict(t)
            ps = [op[L[a]], op[L[b]]]
            rec["pair_p"] = ps
            if ps[0] >= PASS and ps[1] < cfg["elim"]:
                vote += rec["support"]
            elif ps[1] >= PASS and ps[0] < cfg["elim"]:
                vote -= rec["support"]
        recs.append(rec)
    winner = a if vote > 0 else b if vote < 0 else None
    return {"pair": [L[a], L[b]], "difference": diff, "theories": recs, "vote": vote,
            "winner": L[winner] if winner is not None else None}


def solve_v3(entry, root, client, pool, cfg) -> dict:
    name = family(entry)
    fam = FAMILIES[name](entry, root, client, pool, k=cfg["k"])
    fam.tol = cfg.get("tol", 1)
    L = fam.letters
    n = len(L)
    duels = Duels(fam, name)
    stage1 = None
    eliminated: dict[str, str] = {}
    mode = "duel_all"
    shortlist = list(range(n))

    if name in ("concept", "arc", "kiva", "generic"):
        stage1 = v1_solve(entry, root, client, pool, cfg, fam=fam)
        preds = [t for t in stage1["theories"] if t.get("option_p")]
        if name in ("concept", "arc"):
            mode = "eliminate_then_duel"
            keep = []
            for i, l in enumerate(L):
                bad = [t for t in preds if t["option_p"][l] < cfg["elim"]]
                if bad:
                    eliminated[l] = bad[0]["theory"]
                else:
                    keep.append(i)
            if keep:
                shortlist = keep
            else:           # the theories reject everything: they are wrong, ignore them
                eliminated = {}
        else:               # kiva / generic: the theory loop decides when it is confident
            P = stage1["P_loop"]
            if P and stage1["confident"]:
                mode = "theories_confident"
                shortlist = [L.index(stage1["loop_answer"])]
            elif P:
                mode = "theories_tied_then_duel"
                top = max(P.values())
                shortlist = [i for i, l in enumerate(L) if P[l] >= 0.5 * top]

    P1 = stage1["P_loop"] if stage1 and stage1["P_loop"] else {}
    t = tournament(duels, shortlist, pool, prior={i: P1.get(l, 0.0) for i, l in enumerate(L)})
    answer = L[t["rank"][0]]
    resolved = len(shortlist) == 1 or t["top_margin"] >= cfg["resolve"]
    r2 = None
    if cfg.get("round2") and not resolved and name in ("concept", "arc"):
        r2 = round2(fam, duels, t["rank"][0], t["rank"][1], stage1, cfg)
        if r2["winner"]:
            answer = r2["winner"]
    return {"family": name, "mode": mode, "answer": answer,
            "answer_before_round2": L[t["rank"][0]],
            "shortlist": [L[i] for i in shortlist], "eliminated": eliminated,
            "duel_p": {f"{L[int(k.split(',')[0])]}>{L[int(k.split(',')[1])]}": v for k, v in t["p"].items()},
            "duel_score": {L[i]: s for i, s in t["score"].items()},
            "ranking": [L[i] for i in t["rank"]], "top_margin": t["top_margin"], "resolved": resolved,
            "contrasts": dict(duels.contrasts),
            "round2": r2,
            "stage1": ({k: stage1[k] for k in ("theories", "rounds", "P_loop", "loop_answer", "confident", "stop_round")}
                       if stage1 else None),
            "calls": fam.calls}
