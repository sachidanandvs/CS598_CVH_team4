"""Development helper: the v4r Describer line for every panel of a bench file (same prompt as raven_v4_frozen, so cached where already run).
    python raven_v5_describe_dump.py <bench.jsonl> <out.json> [server]"""
import json, os, re, sys
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client
from agentic.v3 import up
bench, outp = sys.argv[1], sys.argv[2]; server = sys.argv[3] if len(sys.argv) > 3 else "v2h100"
bench = bench if os.path.isabs(bench) else os.path.join(V, bench); root = os.path.dirname(bench)
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v4r')
pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "32")))
CELLS = ["11", "12", "13", "21", "22", "23", "31", "32"]


def describe(img):
    q = ("\nList every shape in this panel, one after another, in exactly this form:\n<position>: <shape type>; <position>: <shape type>\n"
         "- position: where the shape sits in the panel, one of: top-left, top, top-right, left, center, right, bottom-left, bottom, bottom-right. "
         "If one shape is inside another, call them outer and inner.\n"
         "- shape type: triangle, square, pentagon, hexagon or circle\nAnswer with the one line only.")
    out = c.chat([("text", "One panel of a visual puzzle.\n"), ("image", up(img)), ("text", q)], max_tokens=90, temperature=0.0)["text"]
    return out.strip().split("\n")[0].lower()


res = {}
for e in map(json.loads, open(bench)):
    cells = D.grid_cells(os.path.join(root, e["path"][0])); letters = list("ABCDEFGH")[:len(e["options"])]
    imgs = dict(zip(CELLS, cells[:8])); imgs.update({L: D._open(os.path.join(root, o)) for L, o in zip(letters, e["options"])})
    res[e["vcog_id"]] = dict(zip(imgs, pool.map(lambda n: describe(imgs[n]), list(imgs))))
json.dump(res, open(outp, "w"), indent=0)
print(len(res), c.stats)
