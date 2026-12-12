"""Family-specific Proposer / Verifier / Predictor.

Every family exposes the same interface to the controller:

    propose(feedback, tie_options, round) -> list[str]             (one generative call)
    verify(theory) -> dict(checks=[(name, p_yes)], valid, support)  (yes/no calls, fresh context each)
    predict(theory) -> dict[letter, p_yes]                          (one yes/no call per option)
    option_dist(theory_record) -> dict[letter, prob]                (how a theory votes)
    describe(theory_record) -> str                                  (feedback line for the next round)
    combine = "mixture" | "conjunction"

Verifier and Predictor calls each see ONLY the theory and the image(s) being
checked: never the Proposer's reasoning, other theories, or the answer.
"""
from __future__ import annotations

import json
import math
import re

from . import data as D
from .protocol import answer_letters

PASS = 0.5      # P(yes) above which a check counts as passing
REJECT = 0.3    # a theory with any example check below this is rejected


def odds_norm(p: dict[str, float], invert: bool = False) -> dict[str, float]:
    w = {}
    for k, v in p.items():
        v = min(max(v, 1e-4), 1 - 1e-4)
        if invert:
            v = 1 - v
        w[k] = v / (1 - v)
    z = sum(w.values())
    return {k: x / z for k, x in w.items()}


def parse_theories(text: str, k: int) -> list[str]:
    text = text.strip()
    m = re.search(r"\[.*\]", text, re.S)
    out = []
    if m:
        try:
            arr = json.loads(m.group(0))
            for a in arr:
                if isinstance(a, str):
                    out.append(a)
                elif isinstance(a, dict):
                    v = a.get("theory") or a.get("concept") or a.get("rule") or a.get("transformation") \
                        or a.get("claim") or next((x for x in a.values() if isinstance(x, str)), None)
                    if v:
                        out.append(v)
        except Exception:
            out = []
    if not out:  # numbered / bulleted lines, or a truncated JSON list
        for line in text.splitlines():
            line = line.strip().strip(",").strip()
            line = re.sub(r'^(\d+[.)]|[-*•])\s*', "", line).strip().strip('"').strip()
            line = re.sub(r'^\{?"?(theory|concept|rule|transformation|claim)"?\s*:\s*"?', "", line).rstrip('"}').strip()
            if len(line) > 8 and not line.startswith(("[", "]", "```")):
                out.append(line)
    seen, res = set(), []
    for t in out:
        t = " ".join(t.split())[:300]
        if t.lower() not in seen:
            seen.add(t.lower())
            res.append(t)
    return res[:k]


def _yn(text: str) -> tuple:
    return ("text", text + "\nAnswer with a single word: Yes or No.")


class Family:
    combine = "mixture"
    invert = False

    def __init__(self, entry: dict, root: str, client, pool, k: int = 4) -> None:
        self.e, self.root, self.c, self.pool, self.k = entry, root, client, pool, k
        self.letters = answer_letters(entry)
        self.opts = [D.abspath(root, o) for o in entry["options"]]
        self.qpaths = [D.abspath(root, p) for p in D.path_list(entry)]
        self.calls: list[dict] = []

    # helpers ------------------------------------------------------------
    def _gen(self, parts, max_tokens=600, temperature=0.0, seed=None) -> str:
        out = self.c.chat(parts, max_tokens=max_tokens, temperature=temperature, seed=seed)
        self.calls.append({"role": "proposer", "pt": out["pt"], "ct": out["ct"], "cached": out["cached"]})
        return out["text"]

    def _yes_many(self, role: str, part_lists: list[list]) -> list[float]:
        futs = [self.pool.submit(self.c.yes_prob, p) for p in part_lists]
        res = []
        for f in futs:
            p, out = f.result()
            self.calls.append({"role": role, "pt": out["pt"], "ct": out["ct"], "cached": out["cached"]})
            res.append(p)
        return res

    def _feedback_block(self, feedback: list[str]) -> str:
        if not feedback:
            return ""
        return ("\n\nResults of checking earlier theories (an independent checker tested each one; "
                "do NOT repeat rejected or ambiguous theories):\n" + "\n".join(f"- {f}" for f in feedback))

    def _ask_json(self, k: int, noun: str) -> str:
        return (f"\n\nOutput ONLY a JSON list of {k} strings, each one {noun}, most likely first. "
                f"No explanation outside the JSON.")

    def _tie_parts(self, ties: list[str]) -> list:
        parts = []
        if ties:
            parts.append(("text", "\n\nThe current theories cannot tell these candidate answers apart:"))
            for L in ties:
                parts += [("text", f"\nCandidate {L}:"), ("image", self.opts[self.letters.index(L)])]
            parts.append(("text", "\nYour new theories should be specific enough that only ONE of these candidates fits."))
        return parts

    # interface defaults --------------------------------------------------
    def option_dist(self, rec) -> dict[str, float]:
        return odds_norm(rec["option_p"], invert=self.invert)

    def describe(self, rec) -> str:
        t = f"\"{rec['theory']}\""
        if not rec["valid"]:
            bad = [n for n, p in rec["checks"] if p < PASS]
            return f"{t}: REJECTED, it does not hold for {', '.join(bad) or 'some examples'}."
        passing = [L for L, p in rec["option_p"].items() if p >= PASS]
        if len(passing) == 1:
            return f"{t}: holds for all examples and fits exactly one candidate ({passing[0]}). Good."
        if not passing:
            return f"{t}: holds for the examples but fits NONE of the candidates clearly (too narrow or wrong)."
        return f"{t}: holds for the examples but fits {len(passing)} candidates ({', '.join(passing)}): too broad."

    # v3 Verifier tolerance: with `tol` > 0 and at least 5 example checks, the `tol` lowest
    # checks are ignored (one hard or mislabelled example no longer kills a theory).
    # tol = 0 (default) is exactly the v1 behaviour.
    tol = 0

    def _kept(self, checks) -> list[float]:
        ps = sorted((p for _, p in checks), reverse=True)
        if self.tol and len(ps) >= 5:
            ps = ps[:len(ps) - self.tol]
        return ps

    def support(self, checks) -> float:
        ps = self._kept(checks)
        return sum(ps) / max(1, len(ps))

    def valid(self, checks) -> bool:
        return all(p >= REJECT for p in self._kept(checks)) and self.support(checks) >= PASS


# ======================================================================
class Concept(Family):
    """Bongard-HOI / RWR+ / LOGO: 6 positive examples, 8 candidates, exactly one positive."""

    HINT = {
        "Bongard-HOI": "The shared concept is a human-object interaction: a specific action a person performs with a specific object (e.g. 'a person riding a bicycle'). The wrong candidates usually show the same object with a DIFFERENT action, so the action matters.",
        "Bongard-LOGO": "The images are black line drawings. The shared concept is about the geometry of the strokes or shapes (e.g. 'contains a closed convex shape', 'made of zigzag strokes', 'has exactly three straight segments'). The wrong candidates are very similar drawings that break the concept in a subtle way.",
        "Bongard-RWR+": "The shared concept is an abstract visual property (shape, arrangement, symmetry, count, curvature, texture, orientation...), rendered as real-world scenes. The wrong candidates look similar but break the concept.",
    }

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.hint = self.HINT.get(D.source_group(self.e["data_source"]), "")

    def propose(self, feedback, ties, round_):
        parts = [("text", "Here are 6 example images that all share one specific concept.\n")]
        for i, p in enumerate(self.qpaths):
            parts += [("text", f"\nExample {i+1}:"), ("image", p)]
        parts.append(("text", f"\n\n{self.hint}\nPropose {self.k} different candidate concepts that ALL 6 examples satisfy. "
                              "Each concept must be specific enough that similar-looking images could fail it. "
                              "Write each as a short noun phrase describing what the image shows."
                              + self._feedback_block(feedback)))
        parts += self._tie_parts(ties)
        parts.append(("text", self._ask_json(self.k, "a candidate concept")))
        return parse_theories(self._gen(parts, temperature=0.0 if round_ == 1 else 0.7, seed=round_), self.k)

    def _q(self, theory, img):
        return [("image", img), _yn(f"\nConcept: {theory}\nDoes this image show this concept?")]

    def verify(self, theory):
        ps = self._yes_many("verifier", [self._q(theory, p) for p in self.qpaths])
        return [(f"example {i+1}", p) for i, p in enumerate(ps)]

    def predict(self, theory):
        ps = self._yes_many("predictor", [self._q(theory, p) for p in self.opts])
        return dict(zip(self.letters, ps))


# ======================================================================
class OddOneOut(Family):
    """CVR: 4 images, one breaks a rule the other three share. Theories are checked on
    the candidates themselves, so verification and prediction are the same calls."""
    invert = True

    def propose(self, feedback, ties, round_):
        parts = [("text", "Here are 4 images. Three of them follow the same visual rule and one is the odd one out.\n")]
        for L, p in zip(self.letters, self.opts):
            parts += [("text", f"\nImage {L}:"), ("image", p)]
        parts.append(("text", f"\n\nPropose {self.k} different candidate rules that exactly THREE of the four images follow. "
                              "Think about shape, size, rotation/reflection, position, count, colour, contact or alignment of the objects. "
                              "Write each rule as a statement that can be checked on a single image."
                              + self._feedback_block(feedback)))
        parts.append(("text", self._ask_json(self.k, "a candidate rule")))
        return parse_theories(self._gen(parts, temperature=0.0 if round_ == 1 else 0.7, seed=round_), self.k)

    def _q(self, theory, img):
        return [("image", img), _yn(f"\nRule: {theory}\nDoes this image follow the rule?")]

    def verify(self, theory):
        ps = self._yes_many("verifier", [self._q(theory, p) for p in self.opts])
        self._cache_p = dict(zip(self.letters, ps))
        return [(f"image {L}", p) for L, p in zip(self.letters, ps)]

    def predict(self, theory):
        ps = self._yes_many("predictor", [self._q(theory, p) for p in self.opts])  # cache hits
        return dict(zip(self.letters, ps))

    def support(self, checks):
        ps = sorted((p for _, p in checks), reverse=True)
        return (sum(ps[:-1]) / (len(ps) - 1)) * (1 - ps[-1])

    def valid(self, checks):
        ps = sorted((p for _, p in checks), reverse=True)
        return ps[-2] >= PASS and ps[-1] < PASS  # exactly one image fails

    def describe(self, rec):
        t = f"\"{rec['theory']}\""
        fails = [n for n, p in rec["checks"] if p < PASS]
        if len(fails) == 1:
            return f"{t}: exactly one image breaks it ({fails[0]}). Good."
        if not fails:
            return f"{t}: all four images follow it, so it does not find the odd one out."
        return f"{t}: {len(fails)} images break it ({', '.join(fails)}), so it is not shared by three."


# ======================================================================
class Matrix(Family):
    """RAVEN / PGM / MaRs: 3x3 grid, last cell missing. A theory is one row rule; all
    accepted rules must hold at once (conjunction). Tool: the grid is cropped into
    rows so each check sees one row of three panels."""
    combine = "conjunction"

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.cells = D.grid_cells(self.qpaths[0])
        cell = max(self.cells[0].size)
        self.rows = [D.strip(self.cells[0:3], cell), D.strip(self.cells[3:6], cell)]
        self.row3 = {L: D.strip(self.cells[6:8] + [D._open(o)], cell) for L, o in zip(self.letters, self.opts)}

    def propose(self, feedback, ties, round_):
        parts = [("text", "This is a 3x3 visual puzzle; the bottom-right panel is missing.\n"),
                 ("image", self.qpaths[0]),
                 ("text", "\nRow 1 (left to right):"), ("image", self.rows[0]),
                 ("text", "\nRow 2 (left to right):"), ("image", self.rows[1])]
        parts.append(("text", f"\n\nPropose {self.k} rules that describe how the panels change from left to right in EVERY row. "
                              "Give one rule per attribute (number of objects, position, shape type, size, colour/shading, line pattern...). "
                              "Each rule must be checkable on a single row of three panels, e.g. "
                              "'the number of shapes increases by one from left to right' or "
                              "'each row contains a circle, a pentagon and a triangle, one in each panel'."
                              + self._feedback_block(feedback)))
        parts += self._tie_parts(ties)
        parts.append(("text", self._ask_json(self.k, "a row rule")))
        return parse_theories(self._gen(parts, temperature=0.0 if round_ == 1 else 0.7, seed=round_), self.k)

    def _q(self, theory, row_img):
        return [("text", "Three panels of a visual puzzle row, left to right:\n"), ("image", row_img),
                _yn(f"\nRule: {theory}\nDo these three panels follow this rule?")]

    def verify(self, theory):
        ps = self._yes_many("verifier", [self._q(theory, r) for r in self.rows])
        return [("row 1", ps[0]), ("row 2", ps[1])]

    def predict(self, theory):
        ps = self._yes_many("predictor", [self._q(theory, self.row3[L]) for L in self.letters])
        return dict(zip(self.letters, ps))

    def describe(self, rec):
        t = f"\"{rec['theory']}\""
        if not rec["valid"]:
            bad = [n for n, p in rec["checks"] if p < PASS]
            return f"{t}: REJECTED, it does not hold for {', '.join(bad) or 'rows 1-2'}."
        passing = [L for L, p in rec["option_p"].items() if p >= PASS]
        if len(passing) == 1:
            return f"{t}: holds for rows 1-2; only candidate {passing[0]} completes row 3 under it."
        if not passing:
            return f"{t}: holds for rows 1-2 but no candidate completes row 3 under it (check the rule)."
        return f"{t}: holds for rows 1-2; candidates {', '.join(passing)} all satisfy it (need another rule to separate them)."


# ======================================================================
class KiVA(Family):
    """One before|after example, a test object, 3 candidate results. Tool: each candidate is
    laid out next to the test object in the same before|after format as the example."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.example, self.test = self.qpaths[0], self.qpaths[1]
        self.pairs = {L: D.strip([D._open(self.test), D._open(o)], gap=8) for L, o in zip(self.letters, self.opts)}

    def propose(self, feedback, ties, round_):
        parts = [("text", "Example of a transformation: the left half shows an object BEFORE and the right half shows it AFTER.\n"),
                 ("image", self.example),
                 ("text", f"\n\nPropose {self.k} different precise descriptions of the transformation, e.g. "
                          "'rotated 90 degrees clockwise', 'flipped left-right', 'scaled to twice the width', "
                          "'colour changed from green to blue', 'number of objects increased by 2'. "
                          "Mention the exact direction / amount."
                          + self._feedback_block(feedback))]
        parts += self._tie_parts(ties)
        parts.append(("text", self._ask_json(self.k, "a transformation")))
        return parse_theories(self._gen(parts, temperature=0.0 if round_ == 1 else 0.7, seed=round_), self.k)

    def _q(self, theory, img):
        return [("text", "Left: an object BEFORE. Right: the object AFTER.\n"), ("image", img),
                _yn(f"\nTransformation: {theory}\nIs the right side exactly the left side after this transformation?")]

    def verify(self, theory):
        return [("the example", self._yes_many("verifier", [self._q(theory, self.example)])[0])]

    def predict(self, theory):
        ps = self._yes_many("predictor", [self._q(theory, self.pairs[L]) for L in self.letters])
        return dict(zip(self.letters, ps))


# ======================================================================
class ARC(Family):
    """ARC-AGI(-2): before/after example pairs; under the paper protocol the test input
    is NOT shown, so the Predictor judges which candidate is a valid output of the rule."""

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.pairs = [(D.abspath(self.root, p["before_image_path"]), D.abspath(self.root, p["after_image_path"]))
                      for p in self.e["pattern"]]

    def _examples(self):
        parts = []
        for i, (b, a) in enumerate(self.pairs):
            parts += [("text", f"\nExample {i+1} input:"), ("image", b), ("text", "Output:"), ("image", a)]
        return parts

    def propose(self, feedback, ties, round_):
        parts = [("text", "These input -> output grid pairs all follow one transformation rule.\n")] + self._examples()
        parts.append(("text", f"\n\nPropose {self.k} different precise rules that turn EVERY input into its output "
                              "(e.g. 'mirror the grid left-right', 'fill every enclosed region with yellow', "
                              "'recolour the largest object red', 'draw a line from each blue cell to the border')."
                              + self._feedback_block(feedback)))
        parts += self._tie_parts(ties)
        parts.append(("text", self._ask_json(self.k, "a rule")))
        return parse_theories(self._gen(parts, temperature=0.0 if round_ == 1 else 0.7, seed=round_), self.k)

    def verify(self, theory):
        qs = [[("text", "Input grid:"), ("image", b), ("text", "\nOutput grid:"), ("image", a),
               _yn(f"\nRule: {theory}\nIs the output exactly what this rule produces from the input?")]
              for b, a in self.pairs]
        return [(f"example {i+1}", p) for i, p in enumerate(self._yes_many("verifier", qs))]

    def predict(self, theory):
        ex = [("text", "Examples of a grid transformation:")] + self._examples()
        qs = [ex + [("text", "\n\nCandidate output for a NEW input:"), ("image", o),
                    _yn(f"\nRule: {theory}\nIs this candidate a correct, complete output of this rule "
                        "(consistent in colours, shapes and structure with the example outputs)?")]
              for o in self.opts]
        return dict(zip(self.letters, self._yes_many("predictor", qs)))


# ======================================================================
class Generic(Family):
    """STARE and anything else: the Proposer states claims the correct answer must satisfy;
    the Verifier checks each claim against the question images; the Predictor checks each
    candidate against the claim."""

    def _question(self):
        parts = [("text", f"Task: {self.e['problem']}\n")]
        for i, p in enumerate(self.qpaths):
            parts += [("text", f"\nQuestion image {i+1}:"), ("image", p)]
        return parts

    def propose(self, feedback, ties, round_):
        parts = self._question()
        parts.append(("text", "\n\nCandidate answers:"))
        for L, o in zip(self.letters, self.opts):
            parts += [("text", f"\n{L}:"), ("image", o)]
        parts.append(("text", f"\n\nPropose {self.k} different hypotheses about what the CORRECT answer must look like, "
                              "each stated as a concrete visual property that can be checked on a single candidate image "
                              "(e.g. 'the red face is on top', 'the shape is rotated 90 degrees from the original'). "
                              "Do not mention candidate letters."
                              + self._feedback_block(feedback)))
        parts.append(("text", self._ask_json(self.k, "a hypothesis")))
        return parse_theories(self._gen(parts, temperature=0.0 if round_ == 1 else 0.7, seed=round_), self.k)

    def verify(self, theory):
        q = self._question() + [_yn(f"\n\nHypothesis about the correct answer: {theory}\n"
                                    "Is this hypothesis consistent with the task and the question images?")]
        return [("the question", self._yes_many("verifier", [q])[0])]

    def predict(self, theory):
        qs = [self._question() + [("text", "\n\nCandidate answer:"), ("image", o),
                                  _yn(f"\nRequired property: {theory}\nDoes this candidate have this property?")]
              for o in self.opts]
        return dict(zip(self.letters, self._yes_many("predictor", qs)))


FAMILIES = {"concept": Concept, "odd": OddOneOut, "matrix": Matrix, "kiva": KiVA, "arc": ARC, "generic": Generic}
