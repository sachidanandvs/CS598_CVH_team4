"""Search RAVEN's rule grammar on measured panels, predict the missing panel, match options.

Rule grammar (row-wise, as in the RAVEN generator), per attribute:
    constant, progression (+-1, +-2), arithmetic (c = a + b + k, c = a - b - k), distribute-three.
Attributes: number, position (grid layouts), type, size, color.
A rule is kept only if it holds exactly on rows 1 and 2 (checked in code).
Each option scores one point per constrained attribute whose value is among the predictions.
"""
from __future__ import annotations

from perceive import shapes

# size level calibration per layout: (radius at level 0, step), from unlabeled size histograms
SIZE_CAL = {"center_single": (0.207, 0.051), "distribute_four": (0.111, 0.025),
            "distribute_nine": (0.0725, 0.0174)}
GRID_K = {"center_single": 1, "distribute_four": 2, "distribute_nine": 3}
ATTRS = ["number", "position", "type", "size", "color"]


def panel_attrs(path, layout: str) -> dict:
    k = GRID_K[layout]
    S = shapes(path, grid_k=k)
    r0, step = SIZE_CAL[layout]

    def uni(vals):
        vals = sorted(vals)
        if not vals:
            return None
        return vals[0] if len(set(vals)) == 1 else tuple(vals)   # tuple = non-uniform panel

    slots = frozenset(min(int(s["cy"] * k), k - 1) * k + min(int(s["cx"] * k), k - 1) for s in S)
    return {
        "number": len(S),
        "position": slots,
        "type": uni([s["type"] for s in S]),
        "size": uni([max(0, round((s["size"] - r0) / step)) for s in S]),
        "color": uni([s["color"] for s in S]),
        "_shapes": S,
    }


# ---------------------------------------------------------------- rules on one attribute
def _is_int(*xs):
    return all(isinstance(x, int) for x in xs)


def _shift(pos: frozenset, k: int, n: int) -> frozenset:
    return frozenset((p + k) % n for p in pos)


def candidate_rules(attr: str, layout: str):
    """Yield (name, f) where f(a, b) -> predicted c, or None if the rule cannot apply."""
    yield "constant", lambda a, b: a if a == b else None
    if attr == "position":
        n = GRID_K[layout] ** 2
        for k in (1, -1, 2, -2):
            yield f"shift{k:+d}", (lambda k: lambda a, b: _shift(b, k, n) if _shift(a, k, n) == b else None)(k)
        yield "union", lambda a, b: a | b
        yield "difference", lambda a, b: a - b
        return
    for d in (1, -1, 2, -2):
        yield f"progression{d:+d}", (lambda d: lambda a, b: b + d if _is_int(a, b) and b - a == d else None)(d)
    if attr in ("number", "size", "color"):
        for k in (-1, 0, 1):
            yield f"add{k:+d}", (lambda k: lambda a, b: a + b + k if _is_int(a, b) else None)(k)
            yield f"sub{k:+d}", (lambda k: lambda a, b: a - b - k if _is_int(a, b) else None)(k)


def fit_attribute(attr: str, rows: list[list], layout: str) -> list[tuple[str, object]]:
    """rows: [[a,b,c], [a,b,c], [a,b]]. Returns [(rule name, predicted value)] for rules that hold."""
    out = []
    r1, r2, r3 = rows
    if any(v is None for row in rows for v in row):
        return out
    for name, f in candidate_rules(attr, layout):
        try:
            if f(r1[0], r1[1]) == r1[2] and f(r2[0], r2[1]) == r2[2]:
                p = f(r3[0], r3[1])
                if p is not None and p != frozenset() and not (isinstance(p, int) and p < 0):
                    out.append((name, p))
        except TypeError:
            pass
    # distribute-three: rows 1 and 2 are different orderings of the same three distinct values
    try:
        s1, s2 = list(r1), list(r2)
        if len(set(map(repr, s1))) == 3 and sorted(map(repr, s1)) == sorted(map(repr, s2)) and s1 != s2:
            left = [v for v in s1 if v != r3[0] and v != r3[1]]
            if len(left) == 1 and r3[0] in s1 and r3[1] in s1 and r3[0] != r3[1]:
                out.append(("distribute3", left[0]))
    except TypeError:
        pass
    return out


def solve(cell_paths: dict, option_paths: dict, layout: str) -> dict:
    """cell_paths: {'11': path, ...}; option_paths: {'A': path, ...}. Measured attributes."""
    P = {k: panel_attrs(p, layout) for k, p in cell_paths.items()}
    O = {lab: panel_attrs(p, layout) for lab, p in option_paths.items()}
    return solve_attrs(P, O, layout)


def attrs_from_shapes(shape_list: list[dict], layout: str) -> dict:
    """Panel attributes from already-discretised shapes: dicts with slot, type, size, color."""
    def uni(vals):
        vals = sorted(vals)
        if not vals:
            return None
        return vals[0] if len(set(vals)) == 1 else tuple(vals)
    return {"number": len(shape_list),
            "position": frozenset(s["slot"] for s in shape_list),
            "type": uni([s["type"] for s in shape_list]),
            "size": uni([s["size"] for s in shape_list]),
            "color": uni([s["color"] for s in shape_list])}


def solve_attrs(P: dict, O: dict, layout: str) -> dict:
    attrs = ATTRS if GRID_K[layout] > 1 else ["type", "size", "color"]
    rules, scores = {}, {lab: 0 for lab in O}
    for attr in attrs:
        rows = [[P[f"{r}{c}"][attr] for c in (1, 2, 3) if f"{r}{c}" in P] for r in (1, 2, 3)]
        fits = fit_attribute(attr, rows, layout)
        rules[attr] = fits
        preds = [p for _, p in fits]
        if not preds:
            continue
        for lab, o in O.items():
            if o[attr] in preds:
                scores[lab] += 1
    top = max(scores.values())
    best = [lab for lab, s in scores.items() if s == top]
    return {"scores": scores, "best": best, "rules": rules,
            "n_constrained": sum(1 for a in attrs if rules[a]),
            "panels": {k: {a: v[a] for a in ATTRS} for k, v in P.items()},
            "options": {k: {a: v[a] for a in ATTRS} for k, v in O.items()}}
