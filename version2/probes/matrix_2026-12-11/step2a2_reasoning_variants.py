"""Plan v4b, step 2a (second pass): two more per-attribute reasoning designs on the measured text tables.
  R4  the Predictor first writes one short line per row saying how the values relate, then the missing value
  R5  candidate check: every distinct value found among the options is put into row 3 and an independent
      Verifier says whether all three rows then follow one common rule (P(yes)); the best-supported value wins
Same 58 puzzles, table forms and Selector as step2a_reasoning.py (R2 = its baseline).
    python step2a2_reasoning_variants.py
"""
import json, re, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.argv = [sys.argv[0]]
import importlib.util
C = Path(__import__("os").environ["CS598_ROOT"]); V = C / 'version2'; T = C / 'cs598_cvh'
sys.path.insert(0, str(V)); sys.path.insert(0, str(T / 'symbolic'))
from agentic.llm import Client, letter_dist, yes_from_logprobs
from solver import panel_attrs
P = T / "data/processed_cogsense"
key = {r["id"]: r for r in map(json.loads, open(P / "key_cogsense.jsonl"))}
man = [json.loads(l) for l in open(P / "manifest_cogsense_fluid.jsonl")]
TYPE = {1: "triangle", 2: "square", 3: "pentagon", 4: "hexagon", 5: "circle"}
c = Client(f"http://{open(C/'server/endpoint_v2h100').read().strip()}/v1", open(C / 'server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", str(V / 'cache'), tag='v4b_step2a2')
pool = ThreadPoolExecutor(48)
ATT = [("type", "type"), ("size", "size"), ("shade", "color")]
RULES = ("constant in a row; goes up or down from left to right by a fixed step; the same three values in every row in some order; "
         "or the third value is the sum or the difference of the first two")
SIDES = " For shape types, 'goes up' means more sides: triangle, square, pentagon, hexagon, circle."


def tables(cells, opts, form):
    out = {}
    for name, k in ATT:
        allv = [cells[f"{r}{cc}"][k] for r in (1, 2, 3) for cc in (1, 2, 3) if f"{r}{cc}" in cells] + [o[k] for o in opts.values()]
        if k == "type":
            f = lambda v: TYPE.get(v, str(v))
        elif form == "ranks":
            order = {v: i + 1 for i, v in enumerate(sorted(set(allv)))}
            f = lambda v, order=order: str(order[v])
        else:
            f = str
        out[name] = {"rows": [[f(cells[f"{r}{cc}"][k]) if f"{r}{cc}" in cells else None for cc in (1, 2, 3)] for r in (1, 2, 3)],
                     "opts": {L: f(o[k]) for L, o in opts.items()}}
    return out


def rows_text(rows, fill=None):
    return "".join(f"Row {i+1}: " + ", ".join(v if v is not None else (fill or "?") for v in r) + "\n" for i, r in enumerate(rows))


def what(name):
    return ("the shape type" if name == "type" else f"the {name} level of the shape (a number; larger = {'larger' if name == 'size' else 'darker'})")


def r4(name, rows):
    t = (f"In a 3x3 puzzle, {what(name)} follows one rule along every row, the same rule in all three rows ({RULES})."
         + (SIDES if name == "type" else "") + "\n" + rows_text(rows)
         + "Answer with exactly three short lines:\nrow 1: <how its three values relate>\nrow 2: <how its three values relate>\nmissing value: <the value of ? in row 3>")
    out = c.chat([("text", t)], max_tokens=90, temperature=0.0)["text"]
    m = re.search(r"missing value\s*:\s*\**\s*([\w-]+)", out.lower())
    return m.group(1) if m else out.strip().split()[-1].strip(".").lower()


def r5(name, rows, cand):
    def check(v):
        t = (f"A 3x3 puzzle. The values below are {what(name)}. One rule must hold along every row, the same rule in all three rows ({RULES})."
             + (SIDES if name == "type" else "") + "\n" + rows_text(rows, fill=v)
             + "Do all three rows follow one common rule? Answer yes or no.")
        return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
    cand = sorted(set(cand))
    ps = list(pool.map(check, cand))
    return cand[max(range(len(cand)), key=lambda i: ps[i])].lower()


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
    items.append((m["id"], k["gold"], {cc: panel_attrs(P / p, "center_single") for cc, p in m["cells"].items()},
                  {o["label"]: panel_attrs(P / o["image"], "center_single") for o in m["options"]}))


def solve(it):
    pid, gold, cells, opts = it
    out = {"id": pid, "gold": gold}
    for form in ("levels", "ranks"):
        tab = tables(cells, opts, form)
        for design in ("R4", "R5"):
            pred = {n: (r4(n, tab[n]["rows"]) if design == "R4" else r5(n, tab[n]["rows"], tab[n]["opts"].values())) for n, _ in ATT}
            out[f"{form}/{design}"] = {"answer": select(pred, tab), "pred": pred,
                                       "ok": {n: pred[n] == tab[n]["opts"][gold].lower() for n, _ in ATT}}
    return out


with ThreadPoolExecutor(8) as ex:
    res = list(ex.map(solve, items))
json.dump(res, open(HERE / "out/step2a2_reasoning_variants.json", "w"), indent=1)
n = len(res)
for form in ("levels", "ranks"):
    for design in ("R4", "R5"):
        k = f"{form}/{design}"
        per = {a: sum(r[k]["ok"][a] for r in res) for a, _ in ATT}
        print(f"  {form:6s} {design}: answer right {100*sum(r[k]['answer']==r['gold'] for r in res)/n:.1f}%   missing value right: "
              + ", ".join(f"{a} {100*v/n:.1f}%" for a, v in per.items()) + f"; all three {100*sum(all(r[k]['ok'].values()) for r in res)/n:.1f}%")
