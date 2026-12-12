"""Plan v4b fix A: Comparer v2 on single-shape RAVEN puzzles (development items).
  Reader    shape type per panel (as step 2b)
  Comparer  per pair of the 16 panels, forced choice in BOTH display orders:
              size   panels side by side at 2x: "In which panel is the shape larger? 1 or 2"
              shade  the two centre patches placed edge to edge: "Which half is darker? 1 or 2"
            saved value = support that the first-listed panel is larger / darker (mean over the two orders)
    python step3_perception_v2.py cogsense|vcog out/step3_<name>.jsonl [server]
"""
import json, os, sys, threading
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'
sys.path.insert(0, V); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agentic import data as D
from agentic.llm import Client
from agentic.v3 import up, p_first
from v4b_common import load_puzzles, CELLS
name, outp = sys.argv[1], sys.argv[2]
server = sys.argv[3] if len(sys.argv) > 3 else "v2h100"
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v4b_step3')
pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "48")))
TYPES = ("triangle", "square", "pentagon", "hexagon", "circle")

def read_type(img):
    t = c.chat([("text", "This panel shows one shape.\n"), ("image", up(img)),
                ("text", "\nWhat is the shape? Answer with one word: triangle, square, pentagon, hexagon or circle.")],
               max_tokens=4, temperature=0.0)["text"].lower()
    return next((w for w in TYPES if w in t), "unclear")

def patch(im):
    w, h = im.size
    return im.crop((round(.42 * w), round(.42 * h), round(.58 * w), round(.58 * h))).resize((240, 240), Image.NEAREST)

def size_p(a, b):
    return p_first(c.chat([("text", "Two panels side by side: panel 1 (left) and panel 2 (right). Each shows one shape.\n"),
                           ("image", up(D.strip([a, b], 224))),
                           ("text", "\nIn which panel is the shape larger? Answer with a single digit: 1 or 2.")],
                          max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])

def shade_p(a, b):
    im = Image.new("RGB", (480, 240)); im.paste(patch(a), (0, 0)); im.paste(patch(b), (240, 0))
    return p_first(c.chat([("text", "One image made of two halves: half 1 (left) and half 2 (right).\n"), ("image", im),
                           ("text", "\nWhich half is darker? Answer with a single digit: 1 or 2.")],
                          max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])

def solve(pz):
    names = CELLS + list(pz["opts"]); imgs = {**pz["cells"], **pz["opts"]}
    types = dict(zip(names, pool.map(lambda n: read_type(imgs[n]), names)))
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]]
    def one(ab):
        a, b = imgs[ab[0]], imgs[ab[1]]
        return {"first": ab[0], "second": ab[1], "size": round((size_p(a, b) + 1 - size_p(b, a)) / 2, 4),
                "shade": round((shade_p(a, b) + 1 - shade_p(b, a)) / 2, 4)}
    return {"id": pz["id"], "gold": pz["gold"], "types": types, "pairs": list(pool.map(one, pairs))}

pzs = load_puzzles(name)
done = {json.loads(l)["id"] for l in open(outp)} if os.path.exists(outp) else set()
todo = [p for p in pzs if p["id"] not in done]
print(len(pzs), "puzzles,", len(todo), "to run", flush=True)
lock = threading.Lock(); fh = open(outp, "a")
with ThreadPoolExecutor(int(os.environ.get("QWORKERS", "4"))) as qp:
    for i, r in enumerate(qp.map(solve, todo), 1):
        with lock:
            fh.write(json.dumps(r) + "\n"); fh.flush()
        if i % 10 == 0 or i == len(todo): print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
print("done", flush=True)
