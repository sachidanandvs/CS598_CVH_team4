"""Perception probe on the 420 UNUSED VCog RAVEN items (never the 140 test items): can the model state the
direction of a one-attribute difference between two panels? Ground truth comes from the benchmark's option
descriptions (single-object panels only: "One <size> <shade> <shape> at center.").
    python comparer_probe.py [max_pairs]"""
import json, re, sys, random, collections
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; P = C + '/cs598_cvh/data/processed/'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client
from agentic.v3 import up
SIZES = ["tiny", "small", "medium", "large", "huge"]; SHADES = ["white", "light gray", "gray", "dark gray", "black"]
PAT = re.compile(r"^One (tiny|small|medium|large|huge) (white|light gray|gray|dark gray|black) (\w+) at center\.?$")
key = {r["id"]: r for r in map(json.loads, open(P + "key.jsonl"))}
pairs = []
for l in open(P + "manifest_raven_heldout.jsonl"):
    it = json.loads(l); img = {o["label"]: P + o["image"] for o in it["options"]}
    att = {}
    for o in key[it["id"]]["options"]:
        m = PAT.match(o.get("description") or "")
        if m: att[o["label"]] = (SIZES.index(m.group(1)), SHADES.index(m.group(2)), m.group(3))
    labs = sorted(att)
    for i, a in enumerate(labs):
        for b in labs[i + 1:]:
            d = [x != y for x, y in zip(att[a], att[b])]
            if sum(d) == 1:
                pairs.append((it["id"], a, b, img[a], img[b], att[a], att[b], ["size", "shade", "shape"][d.index(True)]))
random.Random(0).shuffle(pairs)
by = collections.defaultdict(list)
for p in pairs: by[p[-1]].append(p)
n = int(sys.argv[1]) if len(sys.argv) > 1 else 120
sel = [p for k in by for p in by[k][:n]]
print({k: len(v) for k, v in by.items()}, "using", len(sel), "pairs x 2 orders")
c = Client(f"http://{open(C+'/server/endpoint_v2h100').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='comparer_probe')
ASK = ("\nCompare the shape in panel 2 with the shape in panel 1. Answer with exactly three lines:\n"
       "type: same | different\nsize: larger | smaller | same\nshade: darker | lighter | same")
def one(job):
    p, flip = job
    _, a, b, ia, ib, ta, tb, what = p
    if flip: ia, ib, ta, tb = ib, ia, tb, ta
    img = up(D.strip([D._open(ia), D._open(ib)], 224))
    t = c.chat([("text", "Two panels side by side: panel 1 (left) and panel 2 (right).\n"), ("image", img), ("text", ASK)],
               max_tokens=30, temperature=0.0)["text"].lower()
    got = {k: (re.search(rf"{k}\s*:\s*(\w+)", t) or [None, "?"])[1] for k in ("type", "size", "shade")}
    gt = {"type": "same" if ta[2] == tb[2] else "different",
          "size": "larger" if tb[0] > ta[0] else "smaller" if tb[0] < ta[0] else "same",
          "shade": "darker" if tb[1] > ta[1] else "lighter" if tb[1] < ta[1] else "same"}
    step = abs(tb[0] - ta[0]) + abs(tb[1] - ta[1])
    return what, step, got, gt
S = collections.defaultdict(collections.Counter)
with ThreadPoolExecutor(24) as ex:
    for what, step, got, gt in ex.map(one, [(p, f) for p in sel for f in (0, 1)]):
        for k in ("type", "size", "shade"):
            S[(what, k)]["n"] += 1; S[(what, k)]["ok"] += got[k] == gt[k]
        S[(what, "all three")]["n"] += 1; S[(what, "all three")]["ok"] += got == gt
        if what != "shape":
            kk = (what, f"direction, {step}-step difference"); S[kk]["n"] += 1; S[kk]["ok"] += got[what] == gt[what]
for k, s in sorted(S.items()): print(f"  pairs differing in {k[0]:5s} | field {k[1]:32s} n={s['n']:4d} correct {100*s['ok']/s['n']:.1f}%")
