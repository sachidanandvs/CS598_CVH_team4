"""Reasoning-ceiling diagnostic (NOT a method): the 58 CogSense RAVEN center_single puzzles, with the panels
replaced by code-MEASURED attribute values written as text (no images). Asks whether Qwen3-VL-8B can do the
rule reasoning once perception is perfect.
  R1  whole table in one call, answer with the option letter (first-token letter probabilities)
  R2  one attribute at a time: "row 1: a, b, c; row 2: ...; row 3: x, y, ?" -> the model writes the missing value;
      then a Selector call picks the option matching the three predicted values.
    python reasoning_ceiling.py
"""
import json, re, sys, collections
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
C = Path(__import__("os").environ["CS598_ROOT"]); V = C / 'version2'; T = C / 'cs598_cvh'
sys.path.insert(0, str(V)); sys.path.insert(0, str(T / 'symbolic'))
from agentic.llm import Client, letter_dist
from solver import panel_attrs
P = T / "data/processed_cogsense"
key = {r["id"]: r for r in map(json.loads, open(P / "key_cogsense.jsonl"))}
man = [json.loads(l) for l in open(P / "manifest_cogsense_fluid.jsonl")]
TYPE = {1: "triangle", 2: "square", 3: "pentagon", 4: "hexagon", 5: "circle"}   # perceive.py codes types 1..5
c = Client(f"http://{open(C/'server/endpoint_v2h100').read().strip()}/v1", open(C / 'server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", str(V / 'cache'), tag='reasoning_ceiling')
def val(a, k): return TYPE.get(a["type"], str(a["type"])) if k == "type" else str(a[k])
def show(a): return f"type {val(a,'type')}, size {val(a,'size')}, shade {val(a,'color')}"
items = []
for m in man:
    k = key[m["id"]]
    if k["source"] != "raven_center_single": continue
    cells = {cc: panel_attrs(P / p, "center_single") for cc, p in m["cells"].items()}
    opts = {o["label"]: panel_attrs(P / o["image"], "center_single") for o in m["options"]}
    items.append((m["id"], k["gold"], cells, opts))
print(len(items), "items; type names seen:", collections.Counter(val(a, "type") for _, _, cs, _ in items for a in cs.values()))
INTRO = ("A 3x3 puzzle. Each panel holds one shape described by type, size (a level, larger number = larger) and "
         "shade (a level, larger number = darker). Each attribute follows its own rule along every row, the same rule in all three rows "
         "(for example: constant in a row; goes up or down by a fixed step; the same three values in every row in some order; "
         "the third value is the sum or difference of the first two).\n")
def r1(it):
    _, gold, cells, opts = it
    t = INTRO
    for r in (1, 2, 3):
        t += f"Row {r}: " + " | ".join(show(cells[f"{r}{cc}"]) if f"{r}{cc}" in cells else "?" for cc in (1, 2, 3)) + "\n"
    t += "\nOptions for the missing panel:\n" + "".join(f"{L}: {show(a)}\n" for L, a in opts.items())
    t += "\nWhich option is the missing panel? Answer with ONLY the letter."
    o = c.chat([("text", t)], max_tokens=2, temperature=0.0, top_logprobs=20)
    d = letter_dist(o["logprobs"], list(opts)) or {}
    return max(d, key=d.get) if d else (o["text"].strip()[:1])
def r2(it):
    _, gold, cells, opts = it
    pred = {}
    for name, k in (("type", "type"), ("size", "size"), ("shade", "color")):
        t = (f"In a 3x3 puzzle, the {name} of the shape follows one rule along every row, the same rule in all three rows "
             "(constant in a row; goes up or down by a fixed step; the same three values in every row in some order; "
             "or the third value is the sum or difference of the first two).\n")
        for r in (1, 2, 3):
            t += f"Row {r}: " + ", ".join(val(cells[f"{r}{cc}"], k) if f"{r}{cc}" in cells else "?" for cc in (1, 2, 3)) + "\n"
        t += "What is the missing value (?). Answer with ONLY the value."
        pred[k] = c.chat([("text", t)], max_tokens=6, temperature=0.0)["text"].strip().strip(".").lower()
    t = (f"The missing panel must have: type {pred['type']}, size {pred['size']}, shade {pred['color']}.\nOptions:\n"
         + "".join(f"{L}: {show(a)}\n" for L, a in opts.items()) + "Which option matches all three? Answer with ONLY the letter.")
    o = c.chat([("text", t)], max_tokens=2, temperature=0.0, top_logprobs=20)
    d = letter_dist(o["logprobs"], list(opts)) or {}
    return (max(d, key=d.get) if d else o["text"].strip()[:1]), pred
S = collections.Counter()
with ThreadPoolExecutor(16) as ex:
    A1 = list(ex.map(r1, items)); A2 = list(ex.map(r2, items))
for it, a1, (a2, pred) in zip(items, A1, A2):
    _, gold, cells, opts = it; g = opts[gold]
    S["n"] += 1; S["R1"] += a1 == gold; S["R2"] += a2 == gold
    okall = True
    for k in ("type", "size", "color"):
        ok = pred[k] == val(g, k).lower(); S["pred " + k] += ok; okall &= ok
    S["all three values right"] += okall
    S["gold unique by table"] += sum(show(a) == show(g) for a in opts.values()) == 1
n = S["n"]
print(f"n={n}  R1 whole table {100*S['R1']/n:.1f}%   R2 per attribute + selector {100*S['R2']/n:.1f}%")
print("   R2 missing value right: " + ", ".join(f"{k} {100*S['pred '+k]/n:.1f}%" for k in ("type", "size", "color")) + f"; all three {100*S['all three values right']/n:.1f}%")
print(f"   (gold is the only option with its measured values in {100*S['gold unique by table']/n:.1f}% of items)")
