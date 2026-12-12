"""DEVELOPMENT VARIANTS of the frozen v4m (probe, 2026-12-11): env DROP_GREY=1 leaves grey lines (the panel dividers the
Describer sometimes lists as objects) out of the table. Everything else is the frozen pipeline.

Plan v4 for MaRs-VQA (first version, "v4m"): describe -> table -> check candidates -> select.

MaRs panels hold a few coloured objects at fixed places; colours, shapes and sizes are coarse categories, so
the panels are read by a Describer instead of compared pairwise.
  Describer   one call per panel (8 cells + 4 options) at 3x: "<position>: <colour> <size> <shape>; ..." with a
              fixed vocabulary for positions, colours, sizes and a suggested list of shape names.
  bookkeeping code parses the lines into a table: one column per (position, colour | shape | size).
  Verifier    for every column in which the options differ: each option value is put into row 3 and the
              Verifier says whether all three rows follow one rule (P(yes)); the best-supported value wins.
  Selector    picks the option that matches the predicted values.
  Judge       the frozen v3 duel answers (read from runs/vcog_mars480_v3) separate options whose described
              values are identical.

    python mars_v4m.py dev|test|all out/mars_v4m_<subset>.jsonl [server]
      dev  = 16 of the 80 source puzzles (96 items, seed 0); test = the other 384; all = 480
"""
import json, os, random, re, sys, threading, collections
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client, letter_dist, yes_from_logprobs
from agentic.v3 import up
subset, outp = sys.argv[1], sys.argv[2]
server = sys.argv[3] if len(sys.argv) > 3 else "v2h100"
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v4m')
pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "48")))
B = V + "/benches/vcog/"
key = {r["id"]: r for r in map(json.loads, open(T + "/data/processed/key.jsonl"))}
POS = ["top-left", "top", "top-right", "left", "center", "right", "bottom-left", "bottom", "bottom-right"]
COL = ["red", "orange", "yellow", "green", "blue", "purple", "pink", "black", "gray", "white", "brown"]
SIZ = ["small", "medium", "large"]
LETTERS = "ABCD"
SLOTS = os.environ.get("SLOTS", "pos")            # pos | order
ATTS = ("colour", "shape", "size") if os.environ.get("USE_SIZE", "1") == "1" else ("colour", "shape")


def dev_clusters():
    cl = sorted({key[json.loads(l)["vcog_id"]]["cluster"] for l in open(B + "mars480.jsonl")})
    return set(random.Random(0).sample(cl, 16))


def describe(img):
    """One panel per call (a strip of several panels made the model copy lines instead of looking)."""
    q = ("\nList every object in this panel, one after another, in exactly this form:\n"
         "<position>: <colour> <size> <shape>; <position>: <colour> <size> <shape>\n"
         f"- position: where the object sits in the panel, one of: {', '.join(POS)}\n- colour: one of: {', '.join(COL[:9])}\n- size: small, medium or large\n"
         "- shape: a short name with its distinguishing detail, chosen from or modelled on: circle, hollow circle, circle with one notch, circle with two notches, "
         "circle with three notches, circle with many notches, ring of small circles, star, sun with rays, square, hollow square, rectangle, triangle, cross, "
         "vertical line, horizontal line\n"
         "Ignore thin gray divider lines. Answer with the one line only.")
    out = c.chat([("text", "One panel of a visual puzzle.\n"), ("image", img), ("text", q)], max_tokens=90, temperature=0.0)["text"]
    return out.strip().split("\n")[0].lower()


def parse(line):
    """'top: purple medium star; bottom-left: blue medium hollow circle' -> {pos: {colour, size, shape}}"""
    objs = {}
    for part in re.split(r";", line):
        m = re.match(r"\s*([a-z-]+)\s*:\s*(.+)", part.strip())
        if not m:
            continue
        pos = m.group(1).replace("centre", "center").replace("middle", "center")
        pos = {"top-center": "top", "bottom-center": "bottom", "center-left": "left", "center-right": "right", "left-top": "top-left",
               "right-top": "top-right", "left-bottom": "bottom-left", "right-bottom": "bottom-right"}.get(pos, pos)
        if pos not in POS:
            continue
        words = re.findall(r"[a-z-]+", m.group(2))
        col = next((w for w in words if w in COL), "none"); siz = next((w for w in words if w in SIZ), "none")
        if os.environ.get("DROP_GREY") == "1" and col == "gray" and re.search(r"line|\by\b|y-shape|cross", m.group(2)):
            continue                     # a panel divider, not an object
        shape = " ".join(w for w in words if w not in COL and w not in SIZ and w not in ("a", "an", "the")) or "none"
        k = pos
        while k in objs:                 # two objects reported at one position: keep both
            k += "+"
        objs[k] = {"colour": col, "size": siz, "shape": shape}
    if SLOTS == "order":                 # name slots by reading order instead of by the reported position word:
        def rank(k):                     # the top row first, then left to right (position words vary between panels)
            q = k.rstrip("+")
            return (0 if q.startswith("top") else 1, 0 if "left" in q else 2 if "right" in q else 1, 1 if q.startswith("bottom") else 0, k)
        objs = {f"object {i+1}": objs[k] for i, k in enumerate(sorted(objs, key=rank))}
    return objs


def check(col_name, rows, v):
    pos, att = col_name.rsplit(" ", 1)
    t = (f"A 3x3 puzzle. The values below are the {att} of {'the object at the ' + pos + ' position' if SLOTS == 'pos' else pos + ' (objects counted from the top, then left to right)'} of each panel ('none' = no such object). "
         "One rule must hold along every row, the same rule in all three rows (for example: the same value across the row; "
         "the same three values in every row, in the same or a different order; a steady change from left to right).\n"
         + "".join(f"Row {i+1}: " + " | ".join(x if x is not None else v for x in r) + "\n" for i, r in enumerate(rows))
         + "Do all three rows follow one common rule? Answer yes or no.")
    return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def select(pred, opt_vals):
    cols = list(pred)
    t = ("The missing panel must have:\n" + "".join(f"- {k}: {pred[k]}\n" for k in cols) + "Options:\n"
         + "".join(f"{L}: " + "; ".join(f"{k}: {opt_vals[L][k]}" for k in cols) + "\n" for L in LETTERS)
         + "Which option matches best? Answer with ONLY the letter.")
    o = c.chat([("text", t)], max_tokens=2, temperature=0.0, top_logprobs=20)
    d = letter_dist(o["logprobs"], list(LETTERS)) or {}
    return max(d, key=d.get) if d else o["text"].strip()[:1]


v3rec = {}
ids = {e["problem_id"]: e["vcog_id"] for e in map(json.loads, open(B + "mars480.jsonl"))}
for r in map(json.loads, open(V + "/runs/vcog_mars480_v3/records.jsonl")):
    v3rec[ids[r["problem_id"]]] = (r["direct"]["answer"], r["v3"]["answer"], f"{V}/runs/vcog_mars480_v3/traces/{r['problem_id']}.json")


def duel_pick(pid, tied):
    dp = json.load(open(v3rec[pid][2]))["duel_p"]
    sc = {o: 0.0 for o in tied}
    for i, a in enumerate(tied):
        for b in tied[i + 1:]:
            w = (dp[f"{a}>{b}"] + 1 - dp[f"{b}>{a}"]) / 2
            sc[a] += w; sc[b] += 1 - w
    return max(tied, key=lambda o: sc[o])


def solve(e):
    pid = e["vcog_id"]; gold = key[pid]["gold"]
    cells = D.grid_cells(B + e["path"][0]); cell = max(cells[0].size)
    opts = [D._open(B + o) for o in e["options"]]
    big = lambda im: im.resize((im.width * 3, im.height * 3))
    lines = list(pool.map(lambda im: describe(big(im)), cells[:8]))
    olines = list(pool.map(lambda im: describe(big(im)), opts))
    P = [parse(x) for x in lines]; O = dict(zip(LETTERS, [parse(x) for x in olines]))
    slots = sorted({k for p in P + list(O.values()) for k in p})
    def val(p, k):
        pos, att = k.rsplit(" ", 1)
        return p.get(pos, {}).get(att, "none")
    cols = [f"{s} {a}" for s in slots for a in ATTS]
    opt_vals = {L: {k: val(O[L], k) for k in cols} for L in LETTERS}
    diff = [k for k in cols if len({opt_vals[L][k] for L in LETTERS}) > 1]
    pred, support = {}, {}
    for k in diff:
        rows = [[val(P[3 * r + cc], k) if 3 * r + cc < 8 else None for cc in range(3)] for r in range(3)]
        cand = sorted({opt_vals[L][k] for L in LETTERS})
        ps = list(pool.map(lambda v: check(k, rows, v), cand))
        pred[k] = cand[max(range(len(cand)), key=lambda i: ps[i])]; support[k] = dict(zip(cand, [round(p, 3) for p in ps]))
    if diff:
        pick = select(pred, opt_vals)
        if pick not in LETTERS:
            pick = "A"
        tied = [L for L in LETTERS if all(opt_vals[L][k] == opt_vals[pick][k] for k in diff)]
    else:
        pick, tied = None, list(LETTERS)
    ans = duel_pick(pid, tied) if len(tied) > 1 else pick
    return {"id": pid, "gold": gold, "answer": ans, "selector": pick, "tied": tied, "pred": pred, "support": support,
            "cells": lines, "options": dict(zip(LETTERS, olines)), "n_diff": len(diff),
            "all_match": [L for L in LETTERS if diff and all(opt_vals[L][k] == pred[k] for k in diff)]}


dev = dev_clusters()
es = [json.loads(l) for l in open(B + "mars480.jsonl")]
es = [e for e in es if subset == "all" or (key[e["vcog_id"]]["cluster"] in dev) == (subset == "dev")]
if os.environ.get("LIMIT"):
    es = es[:int(os.environ["LIMIT"])]
done = {json.loads(l)["id"] for l in open(outp)} if os.path.exists(outp) else set()
todo = [e for e in es if e["vcog_id"] not in done]
print(len(es), "items,", len(todo), "to run", flush=True)
lock = threading.Lock(); fh = open(outp, "a")
with ThreadPoolExecutor(int(os.environ.get("QWORKERS", "8"))) as qp:
    for i, r in enumerate(qp.map(solve, todo), 1):
        with lock:
            fh.write(json.dumps(r) + "\n"); fh.flush()
        if i % 20 == 0 or i == len(todo):
            print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
res = [json.loads(l) for l in open(outp)]
n = len(res); S = collections.Counter()
for r in res:
    d, v3, _ = v3rec[r["id"]]; ty = key[r["id"]]["distractor_type"]
    for g in ("all", ty):
        S[(g, "n")] += 1; S[(g, "v4m")] += r["answer"] == r["gold"]; S[(g, "v3")] += v3 == r["gold"]; S[(g, "direct")] += d == r["gold"]
        S[(g, "selector")] += r["selector"] == r["gold"]; S[(g, "tied")] += len(r["tied"]) > 1; S[(g, "alltied")] += len(r["tied"]) == 4
        S[(g, "goldmatch")] += r["gold"] in r["all_match"]; S[(g, "unique")] += len(r["all_match"]) == 1; S[(g, "uniqueok")] += r["all_match"] == [r["gold"]]
for g in ("all", "md", "pd"):
    m = S[(g, "n")]
    if m:
        print(f"{subset} {g}: n={m}  v4m {100*S[(g,'v4m')]/m:.1f}  frozen v3 {100*S[(g,'v3')]/m:.1f}  direct {100*S[(g,'direct')]/m:.1f} | Selector alone {100*S[(g,'selector')]/m:.1f}; "
              f"puzzles with tied options {S[(g,'tied')]} (all four tied {S[(g,'alltied')]}); gold matches every predicted value {100*S[(g,'goldmatch')]/m:.1f}%; "
              f"exactly one option matches {S[(g,'unique')]} (right {S[(g,'uniqueok')]})")
