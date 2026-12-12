"""Size-perception diagnostic (follow-up to comparer_variants.py), same sampled pairs, split by whether the
two shapes have the same type.
  V0  three-line Comparer (step 2b)      V1  forced choice on side-by-side panels, both orders
  V3  the two centred shapes drawn on top of each other, one red and one blue, forced choice, both colourings
    python comparer_size_variants.py"""
import json, os, random, sys, collections
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageChops
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V); sys.path.insert(0, HERE); sys.path.insert(0, T + '/symbolic')
from agentic import data as D
from agentic.llm import Client
from agentic.v3 import up, p_first
from v4b_common import load_puzzles, CELLS
from solver import panel_attrs
c = Client(f"http://{open(C+'/server/endpoint_v2h100').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='comparer_variants')
P = T + "/data/processed_cogsense/"
man = {json.loads(l)["id"]: json.loads(l) for l in open(P + "manifest_cogsense_fluid.jsonl")}
pz = {p["id"]: p for p in load_puzzles("cogsense")}
v0 = {}
for l in open(HERE + "/out/step2b_cogsense.jsonl"):
    r = json.loads(l)
    for p in r["pairs"]:
        v0[(r["id"], p["first"], p["second"])] = p
rng = random.Random(0)
by = collections.defaultdict(list)
for pid, p in pz.items():
    m = man[pid]
    gt = {cc: panel_attrs(P + m["cells"][cc], "center_single") for cc in CELLS}
    gt.update({o["label"]: panel_attrs(P + o["image"], "center_single") for o in m["options"]})
    for (i, a, b) in [k for k in v0 if k[0] == pid]:
        d = gt[b]["size"] - gt[a]["size"]
        by[(gt[a]["type"] == gt[b]["type"], min(abs(d), 3))].append((pid, a, b, d))
sel = {k: rng.sample(v, min(120, len(v))) for k, v in sorted(by.items())}
img = lambda pid, n: (pz[pid]["cells"].get(n) or pz[pid]["opts"][n])

def v1(pid, x, y):
    strip = up(D.strip([img(pid, x), img(pid, y)], 224))
    return p_first(c.chat([("text", "Two panels side by side: panel 1 (left) and panel 2 (right). Each shows one shape.\n"), ("image", strip),
                           ("text", "\nIn which panel is the shape larger? Answer with a single digit: 1 or 2.")], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
def v3(pid, x, y):
    a, b = img(pid, x).convert("L"), img(pid, y).convert("L")
    im = up(Image.merge("RGB", (b, ImageChops.darker(a, b), a)))      # x is drawn in red, y in blue
    return p_first(c.chat([("text", "Two shapes are drawn on top of each other around the same centre: shape 1 in red and shape 2 in blue (where they overlap it looks dark).\n"),
                           ("image", im), ("text", "\nWhich shape is larger? Answer with a single digit: 1 or 2.")], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
def v4(pid, x, y):
    strip = up(D.strip([img(pid, x), img(pid, y)], 224))
    return p_first(c.chat([("text", "Two panels side by side: panel 1 (left) and panel 2 (right). Each shows one shape.\n"), ("image", strip),
                           ("text", "\nImagine the smallest circle that can be drawn around each shape, touching its outermost corners. "
                                    "In which panel is that circle larger? Answer with a single digit: 1 or 2.")], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
def v5(pid, x, y):
    strip = up(D.strip([img(pid, x), img(pid, y)], 224))
    return p_first(c.chat([("text", "Two panels side by side: panel 1 (left) and panel 2 (right). Each shows one shape.\n"), ("image", strip),
                           ("text", "\nWhich shape takes up more of its panel from edge to edge (the shapes may be of different kinds; judge how far each reaches, not its area)? "
                                    "Answer with a single digit: 1 or 2.")], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
def run(job):
    k, var, (pid, a, b, d) = job
    f = {"V1": v1, "V3": v3, "V4": v4, "V5": v5}[var]
    s = (f(pid, a, b) + 1 - f(pid, b, a)) / 2
    got = 0 if abs(s - 0.5) < 0.25 else (-1 if s > 0.5 else 1)
    return k, var, d, got
S = collections.defaultdict(collections.Counter)
jobs = [(k, var, p) for k in sel for p in sel[k] for var in ("V1", "V4", "V5")]
with ThreadPoolExecutor(32) as ex:
    for k, var, d, got in ex.map(run, jobs):
        s = S[(k, var)]; s["n"] += 1; s["ok"] += got == (d > 0) - (d < 0); s["same"] += got == 0
for k in sel:
    for (pid, a, b, d) in sel[k]:
        got = {"larger": 1, "smaller": -1, "same": 0}.get(v0[(pid, a, b)]["size"], 9)
        s = S[(k, "V0")]; s["n"] += 1; s["ok"] += got == (d > 0) - (d < 0); s["same"] += got == 0
print(f"{'shape types':10s} {'true size difference':20s} variant    n   right  called 'same'")
for (k, var), s in sorted(S.items()):
    print(f"{'same' if k[0] else 'different':10s} {('3+ levels' if k[1]==3 else str(k[1])+' level(s)'):20s} {var:7s} {s['n']:4d}  {100*s['ok']/s['n']:5.1f}%   {100*s['same']/s['n']:5.1f}%")
