"""DIAGNOSTIC (development items): the two erased-ring views one by one against the measured sizes, by shape type and by
how far the shape is from the ring. Repeats calls of an earlier raven_v5 run (cached).
    python raven_v5_size_diag.py out/<raven_v5 run>.jsonl <bench.jsonl> [server]"""
import json, os, sys, collections
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V); sys.path.insert(0, HERE)
from agentic import data as D
from agentic.llm import Client
from raven_v5_views import sub_panel, ring_erased
import raven_v5 as R
run, bench = [a if os.path.isabs(a) else os.path.join(HERE if a.startswith("out/") else V, a) for a in sys.argv[1:3]]
server = sys.argv[3] if len(sys.argv) > 3 else "v2h100"
R.c = c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
                 "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v5r')
truth = json.load(open(HERE + "/out/raven_v5_truth_dev.json")); root = os.path.dirname(bench)
es = {json.loads(l)["vcog_id"]: json.loads(l) for l in open(bench)}
SZ = {"single": [0.16, 0.235, 0.305, 0.385, 0.46], "up_down": [0.17, 0.24, 0.32, 0.40, 0.47], "left_right": [0.17, 0.24, 0.32, 0.40, 0.47], "in_center": [0.152, 0.222, 0.292, 0.361, 0.4375]}


def views(sub, r):
    a = R._yes([("text", "A panel in which everything inside the red circle has been erased.\n"), ("image", ring_erased(sub, r, 5, False)),
                ("text", "\nIs any part of a shape (a piece of outline or of a filled area) visible outside the red circle? Answer yes or no.")])
    b = R._yes([("text", "A white panel with a solid red disc in the middle.\n"), ("image", ring_erased(sub, r, 3, True)),
                ("text", "\nIs anything else drawn on the panel outside the red disc (black or grey outlines, corners or filled areas)? Answer yes or no.")])
    return a, b


jobs = []
for r in map(json.loads, open(run)):
    if r["route"] == "judge" or truth.get(r["vcog_id"], {}).get("layout") != r["route"]:
        continue
    e = es[r["vcog_id"]]; cells = D.grid_cells(os.path.join(root, e["path"][0]))
    imgs = dict(zip(R.CELLS, cells[:8])); imgs.update({L: D._open(os.path.join(root, o)) for L, o in zip(R.LET, e["options"])})
    for comp in R.COMPONENTS[r["route"]]:
        for n, typ in r["table"][f"{comp} type"].items():
            m = truth[r["vcog_id"]]["panels"].get(f"{n}/{comp}")
            if typ == "circle" or not m:
                continue
            lvl = min(range(5), key=lambda i: abs(SZ[r["route"]][i] - m["size"]))
            for i, rr in enumerate(R.RINGS[(r["route"], comp)]):
                jobs.append((r["route"], m["type"], lvl > i, min(lvl - i if lvl > i else i - lvl + 1, 3), sub_panel(imgs[n], r["route"], comp), rr))
with ThreadPoolExecutor(int(os.environ.get("CWORKERS", "32"))) as ex:
    ps = list(ex.map(lambda j: views(j[4], j[5]), jobs))
S = collections.Counter()
for (lay, typ, want, d, _, _), (a, b) in zip(jobs, ps):
    for g in (lay, "ALL"):
        k = (g, typ, "outside" if want else "inside", d)
        S[k + ("n",)] += 1; S[k + ("white",)] += (a > 0.5) == want; S[k + ("red",)] += (b > 0.5) == want; S[k + ("either",)] += (max(a, b) > 0.5) == want
for g in ("single", "up_down", "left_right", "in_center", "ALL"):
    print("==", g, "(right %: white view / red view / either; n)")
    for typ in ("triangle", "square", "pentagon", "hexagon"):
        print("  ", typ.ljust(9), " | ".join(f"{side} by {d}: " + "/".join(f"{100*S[(g,typ,side,d,v)]/max(1,S[(g,typ,side,d,'n')]):.0f}" for v in ("white", "red", "either")) + f" ({S[(g,typ,side,d,'n')]})"
                                               for side in ("outside", "inside") for d in (1, 2, 3)))
print(c.stats)
