"""Plan v4b, step 2b: the perception half on single-shape RAVEN puzzles (development items only).

For each puzzle (8 grid cells + 8 options = 16 panels):
  Reader    one call per panel: the shape's type (triangle / square / pentagon / hexagon / circle)
  Comparer  one call per pair of panels (120 pairs): type same|different, size larger|smaller|same,
            shade darker|lighter|same  (the three-line prompt of comparer_probe.py)
The Comparer's raw answers are saved; the code tally into levels is in v4b_common.tally().

    python step2b_perception.py cogsense|vcog out/step2b_<name>.jsonl [server]
      cogsense = the 58 CogSense RAVEN center_single puzzles (measured ground truth exists for all panels)
      vcog     = the 75 single-shape puzzles among the VCog RAVEN development items (devA + devS)
"""
import json, os, re, sys, threading
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'
sys.path.insert(0, V); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agentic import data as D
from agentic.llm import Client
from agentic.v3 import up
from v4b_common import load_puzzles, CELLS

name, outp = sys.argv[1], sys.argv[2]
server = sys.argv[3] if len(sys.argv) > 3 else "v2h100"
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v4b_step2b')
pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "48")))
ASK = ("\nCompare the shape in panel 2 with the shape in panel 1. Answer with exactly three lines:\n"
       "type: same | different\nsize: larger | smaller | same\nshade: darker | lighter | same")
TYPES = ("triangle", "square", "pentagon", "hexagon", "circle")


def read_type(img):
    t = c.chat([("text", "This panel shows one shape.\n"), ("image", up(img)),
                ("text", "\nWhat is the shape? Answer with one word: triangle, square, pentagon, hexagon or circle.")],
               max_tokens=4, temperature=0.0)["text"].lower()
    return next((w for w in TYPES if w in t), "unclear")


def compare(a, b):
    """How the shape in panel b differs from the shape in panel a."""
    img = up(D.strip([a, b], 224))
    t = c.chat([("text", "Two panels side by side: panel 1 (left) and panel 2 (right).\n"), ("image", img), ("text", ASK)],
               max_tokens=30, temperature=0.0)["text"].lower()
    return {k: (re.search(rf"{k}\s*:\s*(\w+)", t) or [None, "unclear"])[1] for k in ("type", "size", "shade")}


def solve(pz):
    names = CELLS + list(pz["opts"])
    imgs = {**pz["cells"], **pz["opts"]}
    types = dict(zip(names, pool.map(lambda n: read_type(imgs[n]), names)))
    pairs = []
    for i, a in enumerate(names):
        for j in range(i + 1, len(names)):
            b = names[j]
            pairs.append((a, b) if (i + j) % 2 == 0 else (b, a))      # alternate which panel is shown first
    ans = list(pool.map(lambda ab: compare(imgs[ab[0]], imgs[ab[1]]), pairs))
    return {"id": pz["id"], "gold": pz["gold"], "types": types,
            "pairs": [{"first": a, "second": b, **r} for (a, b), r in zip(pairs, ans)]}


pzs = load_puzzles(name)
done = {json.loads(l)["id"] for l in open(outp)} if os.path.exists(outp) else set()
todo = [p for p in pzs if p["id"] not in done]
print(len(pzs), "puzzles,", len(todo), "to run", flush=True)
lock = threading.Lock(); fh = open(outp, "a")
with ThreadPoolExecutor(int(os.environ.get("QWORKERS", "6"))) as qp:
    for i, r in enumerate(qp.map(solve, todo), 1):
        with lock:
            fh.write(json.dumps(r) + "\n"); fh.flush()
        if i % 10 == 0 or i == len(todo):
            print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
print("done", flush=True)
