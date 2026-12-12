"""Plan v4b, step 2a: the reasoning half on text tables (no images, no perception).

Tables come from code-MEASURED attributes of the 58 CogSense RAVEN center_single puzzles, so this isolates
reasoning. Two table forms:
  levels  the measured level numbers (size 0-5, shade 0-9)
  ranks   dense ranks among the 16 panels of the puzzle (what a tally of pairwise comparisons can produce)
Two reasoning designs, both one attribute at a time and both ending in the same Selector call:
  R2  the model writes the missing value directly (the earlier baseline)
  R3  hypothesise -> verify -> predict: every rule of a fixed list is checked by an independent Verifier call
      on rows 1 and 2 (P(yes)); the Predictor applies the best-supported rule to row 3.
    python step2a_reasoning.py
"""
import json, sys, collections
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
C = Path(__import__("os").environ["CS598_ROOT"]); V = C / 'version2'; T = C / 'cs598_cvh'
sys.path.insert(0, str(V)); sys.path.insert(0, str(T / 'symbolic'))
from agentic.llm import Client, letter_dist, yes_from_logprobs
from solver import panel_attrs
P = T / "data/processed_cogsense"
key = {r["id"]: r for r in map(json.loads, open(P / "key_cogsense.jsonl"))}
man = [json.loads(l) for l in open(P / "manifest_cogsense_fluid.jsonl")]
TYPE = {1: "triangle", 2: "square", 3: "pentagon", 4: "hexagon", 5: "circle"}
c = Client(f"http://{open(C/'server/endpoint_v2h100').read().strip()}/v1", open(C / 'server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", str(V / 'cache'), tag='v4b_step2a')
pool = ThreadPoolExecutor(48)
ATT = [("type", "type"), ("size", "size"), ("shade", "color")]

# rules offered to the Verifier, per kind of attribute
NUM_RULES = [
    ("constant", "In each row, all three values are equal."),
    ("up", "In each row, the values go up from left to right by the same step."),
    ("down", "In each row, the values go down from left to right by the same step."),
    ("same three", "Each row contains the same three different values, in some order."),
    ("sum", "In each row, the third value equals the first value plus the second value."),
    ("difference", "In each row, the third value equals the first value minus the second value."),
]
TYPE_RULES = [
    ("constant", "In each row, all three shapes are the same type."),
    ("same three", "Each row contains the same three different shape types, in some order."),
    ("more sides", "In each row, the number of sides goes up from left to right by the same step (triangle 3, square 4, pentagon 5, hexagon 6, circle counts as 7)."),
    ("fewer sides", "In each row, the number of sides goes down from left to right by the same step (triangle 3, square 4, pentagon 5, hexagon 6, circle counts as 7)."),
]


def tables(cells, opts, form):
    """-> {attr: {'rows': [[v,v,v],[v,v,v],[v,v,None]], 'opts': {L: v}}} as strings."""
    out = {}
    for name, k in ATT:
        allv = [cells[f"{r}{cc}"][k] for r in (1, 2, 3) for cc in (1, 2, 3) if f"{r}{cc}" in cells] + [o[k] for o in opts.values()]
        if k == "type":
            f = lambda v: TYPE.get(v, str(v))
        elif form == "ranks":
            order = {v: i + 1 for i, v in enumerate(sorted(set(allv)))}
            f = lambda v: str(order[v])
        else:
            f = str
        out[name] = {"rows": [[f(cells[f"{r}{cc}"][k]) if f"{r}{cc}" in cells else None for cc in (1, 2, 3)] for r in (1, 2, 3)],
                     "opts": {L: f(o[k]) for L, o in opts.items()}}
    return out


def rows_text(rows):
    return "".join(f"Row {i+1}: " + ", ".join(v if v is not None else "?" for v in r) + "\n" for i, r in enumerate(rows))


def what(name):
    return ("the shape type" if name == "type" else f"the {name} level of the shape (a number; larger = {'larger' if name == 'size' else 'darker'})")


def predict_direct(name, rows):
    t = (f"In a 3x3 puzzle, {what(name)} follows one rule along every row, the same rule in all three rows "
         "(constant in a row; goes up or down by a fixed step; the same three values in every row in some order; "
         "or the third value is the sum or difference of the first two).\n" + rows_text(rows)
         + "What is the missing value (?). Answer with ONLY the value.")
    return c.chat([("text", t)], max_tokens=6, temperature=0.0)["text"].strip().strip(".").lower()


def verify(name, rows, rule):
    t = (f"A 3x3 puzzle. The values below are {what(name)} in rows 1 and 2.\n" + rows_text(rows[:2])
         + f"Proposed rule: {rule}\nCheck the rule on row 1 and on row 2. Do BOTH rows follow it exactly? Answer yes or no.")
    return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def apply_rule(name, rows, rule):
    t = (f"A 3x3 puzzle. The values below are {what(name)}.\n" + rows_text(rows)
         + f"Rule that holds in every row: {rule}\nWhat is the missing value (?) in row 3. Answer with ONLY the value.")
    return c.chat([("text", t)], max_tokens=6, temperature=0.0)["text"].strip().strip(".").lower()


def hyp_verify_predict(name, rows):
    rules = TYPE_RULES if name == "type" else NUM_RULES
    ps = list(pool.map(lambda r: verify(name, rows, r[1]), rules))
    best = max(range(len(rules)), key=lambda i: ps[i])
    trace = {rules[i][0]: round(ps[i], 3) for i in range(len(rules))}
    if ps[best] < 0.5:                       # no rule verified: fall back to the Predictor without a rule
        return predict_direct(name, rows), "none", trace
    return apply_rule(name, rows, rules[best][1]), rules[best][0], trace


def select(pred, tab):
    letters = list(tab["type"]["opts"])
    t = (f"The missing panel must have: type {pred['type']}, size {pred['size']}, shade {pred['shade']}.\nOptions:\n"
         + "".join(f"{L}: type {tab['type']['opts'][L]}, size {tab['size']['opts'][L]}, shade {tab['shade']['opts'][L]}\n" for L in letters)
         + "Which option matches all three? Answer with ONLY the letter.")
    o = c.chat([("text", t)], max_tokens=2, temperature=0.0, top_logprobs=20)
    d = letter_dist(o["logprobs"], letters) or {}
    return max(d, key=d.get) if d else o["text"].strip()[:1]


items = []
for m in man:
    k = key[m["id"]]
    if k["source"] != "raven_center_single":
        continue
    cells = {cc: panel_attrs(P / p, "center_single") for cc, p in m["cells"].items()}
    opts = {o["label"]: panel_attrs(P / o["image"], "center_single") for o in m["options"]}
    items.append((m["id"], k["gold"], cells, opts))


def solve(it):
    pid, gold, cells, opts = it
    out = {"id": pid, "gold": gold}
    for form in ("levels", "ranks"):
        tab = tables(cells, opts, form)
        for design in ("R2", "R3"):
            pred, rule = {}, {}
            for name, _ in ATT:
                if design == "R2":
                    pred[name] = predict_direct(name, tab[name]["rows"])
                else:
                    pred[name], rule[name], _ = hyp_verify_predict(name, tab[name]["rows"])
            out[f"{form}/{design}"] = {"answer": select(pred, tab), "pred": pred, "rule": rule,
                                       "ok": {n: pred[n] == tab[n]["opts"][gold].lower() for n, _ in ATT}}
        out[f"{form}/unique"] = sum(all(tab[n]["opts"][L] == tab[n]["opts"][gold] for n, _ in ATT) for L in opts) == 1
    return out


with ThreadPoolExecutor(8) as ex:
    res = list(ex.map(solve, items))
json.dump(res, open(Path(__file__).parent / "out/step2a_reasoning.json", "w"), indent=1)
n = len(res)
print(f"{n} single-shape puzzles, perception replaced by measured values (text only)")
for form in ("levels", "ranks"):
    for design in ("R2", "R3"):
        k = f"{form}/{design}"
        acc = sum(r[k]["answer"] == r["gold"] for r in res)
        per = {a: sum(r[k]["ok"][a] for r in res) for a, _ in ATT}
        allok = sum(all(r[k]["ok"].values()) for r in res)
        print(f"  {form:6s} {design}: answer right {100*acc/n:.1f}%   missing value right: " + ", ".join(f"{a} {100*v/n:.1f}%" for a, v in per.items())
              + f"; all three {100*allok/n:.1f}%")
    print(f"  {form:6s} gold is the only option with its table values: {100*sum(r[form+'/unique'] for r in res)/n:.1f}%")
rc = collections.Counter((a, r["ranks/R3"]["rule"][a], r["ranks/R3"]["ok"][a]) for r in res for a, _ in ATT)
print("  R3 on ranks, rule chosen by the Verifier (attribute, rule, missing value right?): count")
for kk, v in sorted(rc.items()):
    print("     ", kk, v)
