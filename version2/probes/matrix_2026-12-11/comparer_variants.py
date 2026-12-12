"""Perception diagnostic after step 2b: the three-line Comparer calls one-level differences 'same'.
Does a sharper question see them? Panel pairs from the 58 CogSense single-shape puzzles, with measured
ground truth, sampled by true level difference (0, 1, 2, 3+).

  V0  three-line Comparer of step 2b (read from out/step2b_cogsense.jsonl; one order)
  V1  forced choice, one attribute per call, both display orders:
        "In which panel is the shape larger? 1 or 2"   /   "... darker? 1 or 2"
      s = mean over the two orders of P(the first-listed panel wins); 'same' when |s - 0.5| < 0.25
  V2  shade only: the central patch of each panel, enlarged and placed edge to edge, forced choice
        "Which half is darker: 1 (left) or 2 (right)?"   same rule for 'same'
    python comparer_variants.py
"""
import json, os, random, sys, collections
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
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
pairs = {"size": collections.defaultdict(list), "shade": collections.defaultdict(list)}
for pid, p in pz.items():
    m = man[pid]
    gt = {cc: panel_attrs(P + m["cells"][cc], "center_single") for cc in CELLS}
    gt.update({o["label"]: panel_attrs(P + o["image"], "center_single") for o in m["options"]})
    for (i, a, b) in [k for k in v0 if k[0] == pid]:
        for att, k in (("size", "size"), ("shade", "color")):
            d = gt[b][k] - gt[a][k]
            pairs[att][min(abs(d), 3)].append((pid, a, b, d))
N = int(sys.argv[1]) if len(sys.argv) > 1 else 150
sel = {att: {d: rng.sample(v, min(N, len(v))) for d, v in sorted(by.items())} for att, by in pairs.items()}
img = lambda pid, n: (pz[pid]["cells"].get(n) or pz[pid]["opts"][n])


def patch(im):
    w, h = im.size
    return im.crop((round(.42 * w), round(.42 * h), round(.58 * w), round(.58 * h))).resize((240, 240), Image.NEAREST)


def v1(att, pid, first, second):
    word = "larger" if att == "size" else "darker"
    strip = up(D.strip([img(pid, first), img(pid, second)], 224))
    return p_first(c.chat([("text", "Two panels side by side: panel 1 (left) and panel 2 (right). Each shows one shape.\n"), ("image", strip),
                           ("text", f"\nIn which panel is the shape {word}? Answer with a single digit: 1 or 2.")],
                          max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def v2(pid, first, second):
    a, b = patch(img(pid, first)), patch(img(pid, second))
    im = Image.new("RGB", (480, 240)); im.paste(a, (0, 0)); im.paste(b, (240, 0))
    return p_first(c.chat([("text", "One image made of two halves: half 1 (left) and half 2 (right).\n"), ("image", im),
                           ("text", "\nWhich half is darker? Answer with a single digit: 1 or 2.")],
                          max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def run(job):
    att, var, (pid, a, b, d) = job
    f = (lambda x, y: v1(att, pid, x, y)) if var == "V1" else (lambda x, y: v2(pid, x, y))
    s = (f(a, b) + 1 - f(b, a)) / 2          # support for "a is larger/darker than b"
    got = 0 if abs(s - 0.5) < 0.25 else (-1 if s > 0.5 else 1)     # sign of (b - a)
    return att, var, d, got, abs(s - 0.5)


jobs = [(att, var, p) for att in sel for d in sel[att] for p in sel[att][d] for var in (("V1", "V2") if att == "shade" else ("V1",))]
S = collections.defaultdict(collections.Counter)
with ThreadPoolExecutor(32) as ex:
    for att, var, d, got, conf in ex.map(run, jobs):
        k = (att, var, min(abs(d), 3)); S[k]["n"] += 1
        S[k]["ok"] += got == (d > 0) - (d < 0)
        S[k]["dir"] += (got != 0 and got == (d > 0) - (d < 0)); S[k]["called same"] += got == 0
for att in sel:
    for d in sel[att]:
        k = (att, "V0", d)
        for (pid, a, b, dd) in sel[att][d]:
            ans = v0[(pid, a, b)][att]
            got = {"larger": 1, "darker": 1, "smaller": -1, "lighter": -1, "same": 0}.get(ans, 9)
            S[k]["n"] += 1; S[k]["ok"] += got == (dd > 0) - (dd < 0); S[k]["called same"] += got == 0
print(f"{'attribute':6s} {'variant':7s} {'true difference':16s}    n   right   called 'same'")
for k, s in sorted(S.items()):
    print(f"{k[0]:6s} {k[1]:7s} {('3+ levels' if k[2] == 3 else str(k[2]) + ' level' + ('s' if k[2] != 1 else '')):16s} {s['n']:4d}  {100*s['ok']/s['n']:5.1f}%   {100*s['called same']/s['n']:5.1f}%")
