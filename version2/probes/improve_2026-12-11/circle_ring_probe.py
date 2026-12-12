"""Probe (development items; perception only): size level of CIRCLE panels against the fixed rings, asked as
"which circle is larger, the red one or the shape?" (the erased-inside view fails on circles).
    python circle_ring_probe.py [server]
"""
import json, os, sys, math, collections
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client
server = sys.argv[1] if len(sys.argv) > 1 else "v2h100"
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='ruler_probe')
P = T + "/data/processed_cogsense/"; HERE = os.path.dirname(os.path.abspath(__file__))
truth = json.load(open(HERE + '/out/truth_cogsense_single.json'))
RINGS = [0.235, 0.285, 0.335, 0.385, 0.435]; SZ = [0.21, 0.26, 0.31, 0.36, 0.41, 0.46]; S = 3


def p_word(lp, a, b):
    x = y = 0.0
    for tok, l in lp[0]["top"]:
        w = tok.strip().lower()
        if w == a: x += math.exp(l)
        elif w == b: y += math.exp(l)
    return x / (x + y) if x + y > 1e-9 else 0.5


def ask(im, r):
    big = im.resize((im.width * S, im.height * S), Image.BICUBIC); d = ImageDraw.Draw(big)
    cx, cy, rr = big.width / 2, big.height / 2, r * big.width
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(230, 0, 0), width=4)
    o = c.chat([("text", "A panel with a round shape that has a black outline, and a thin red circle drawn on top with the same centre.\n"), ("image", big),
                ("text", "\nWhich is larger: the red circle or the shape with the black outline? Answer with one word: red or black.")],
               max_tokens=1, temperature=0.0, top_logprobs=20)
    return p_word(o["logprobs"], "black", "red")           # support that the shape reaches beyond the ring


jobs = []
for m in map(json.loads, open(P + "manifest_cogsense_fluid.jsonl")):
    if m["id"] not in truth:
        continue
    paths = {cc: P + m["cells"][cc] for cc in m["cells"]}; paths.update({o["label"]: P + o["image"] for o in m["options"]})
    jobs += [(m["id"], n, p) for n, p in paths.items() if n in truth[m["id"]] and truth[m["id"]][n]["type"] == "circle"]
def one(j):
    im = D._open(j[2]); return [round(ask(im, r), 4) for r in RINGS]
with ThreadPoolExecutor(32) as ex:
    ps = list(ex.map(one, jobs))
json.dump([{"id": j[0], "panel": j[1], "p": p} for j, p in zip(jobs, ps)], open(HERE + "/out/circle_ring.json", "w"))
S_ = collections.Counter()
for (pid, n, _), p in zip(jobs, ps):
    tl = min(range(6), key=lambda i: abs(SZ[i] - truth[pid][n]["size"]))
    for i, x in enumerate(p):
        want = tl > i; d = min(tl - i if want else i - tl + 1, 3); k = ("outside" if want else "inside", d)
        S_[k + ("n",)] += 1; S_[k + ("ok",)] += (x > 0.5) == want
    S_["n"] += 1; S_["lvl"] += sum(x > 0.5 for x in p) == tl; S_["w1"] += abs(sum(x > 0.5 for x in p) - tl) <= 1
print(len(jobs), "circle panels | level exactly right", f"{100*S_['lvl']/S_['n']:.1f}%, within one {100*S_['w1']/S_['n']:.1f}%")
print("  ", " | ".join(f"{s} by {d}: {100*S_[(s,d,'ok')]/max(1,S_[(s,d,'n')]):.0f}% ({S_[(s,d,'n')]})" for s in ("outside", "inside") for d in (1, 2, 3)))
