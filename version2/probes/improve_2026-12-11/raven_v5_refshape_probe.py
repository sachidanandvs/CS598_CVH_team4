"""Probe (development items; perception only): size level from a red reference outline of the SAME shape type drawn on
the sub-panel ("which is larger: the red <type> or the <type> with the black outline?"), for every routed panel of an
earlier raven_v5 run (types = that run's Reader answers). Compared with the measured sizes and with that run's own levels.
    python raven_v5_refshape_probe.py out/<raven_v5 run>.jsonl <bench.jsonl> out/<probe>.json [server]"""
import json, os, sys, math, collections
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V); sys.path.insert(0, HERE)
from agentic import data as D
from agentic.llm import Client
from raven_v5_views import sub_panel, ref_shape
import raven_v5 as R
run, bench, outp = [a if os.path.isabs(a) else os.path.join(HERE if a.startswith("out/") else V, a) for a in sys.argv[1:4]]
server = sys.argv[4] if len(sys.argv) > 4 else "v2h100"
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v5r')
truth = json.load(open(HERE + "/out/raven_v5_truth_dev.json")); root = os.path.dirname(bench)
es = {json.loads(l)["vcog_id"]: json.loads(l) for l in open(bench)}
SZ = {"single": [0.16, 0.235, 0.305, 0.385, 0.46], "up_down": [0.17, 0.24, 0.32, 0.40, 0.47], "left_right": [0.17, 0.24, 0.32, 0.40, 0.47], "in_center": [0.152, 0.222, 0.292, 0.361, 0.4375]}


def larger(sub, r, typ):
    nm = typ if typ in R.TYPES else "shape"; red = "circle" if typ not in ("triangle", "square", "pentagon", "hexagon") else typ
    lp = c.chat([("text", f"A panel with a {nm} that has a black outline, and a thin red {red} drawn on top with the same centre.\n"), ("image", ref_shape(sub, r, typ)),
                 ("text", f"\nWhich is larger: the red {red} or the {nm} with the black outline? Answer with one word: red or black.")],
                max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"]
    x = y = 0.0
    for tok, l in (lp[0]["top"] if lp else []):
        w = tok.strip().lower()
        if w == "black": x += math.exp(l)
        elif w == "red": y += math.exp(l)
    return x / (x + y) if x + y > 1e-9 else 0.5


jobs = []
for r in map(json.loads, open(run)):
    if r["route"] == "judge":
        continue
    e = es[r["vcog_id"]]; cells = D.grid_cells(os.path.join(root, e["path"][0]))
    imgs = dict(zip(R.CELLS, cells[:8])); imgs.update({L: D._open(os.path.join(root, o)) for L, o in zip(R.LET, e["options"])})
    for col, vals in r["table"].items():
        comp, att = col.rsplit(" ", 1)
        if att != "type" or comp == "outer":
            continue
        for n, typ in vals.items():
            jobs.append((r["vcog_id"], r["route"], n, comp, typ, sub_panel(imgs[n], r["route"], comp), int(r["table"][f"{comp} size"][n])))
with ThreadPoolExecutor(int(os.environ.get("CWORKERS", "32"))) as ex:
    ps = list(ex.map(lambda j: [round(larger(j[5], rr, j[4]), 4) for rr in R.RINGS[(j[1], j[3])]], jobs))
json.dump([{"id": j[0], "route": j[1], "panel": j[2], "comp": j[3], "type": j[4], "p": p} for j, p in zip(jobs, ps)], open(outp, "w"))
S = collections.Counter()
for j, p in zip(jobs, ps):
    m = truth.get(j[0], {}).get("panels", {}).get(f"{j[2]}/{j[3]}")
    if not m or truth[j[0]]["layout"] != j[1]:
        continue
    want = 1 + min(range(5), key=lambda i: abs(SZ[j[1]][i] - m["size"])); got = 1 + sum(x > 0.5 for x in p)
    for k in ((j[1], "all"), (j[1], m["type"])):
        S[k + ("n",)] += 1; S[k + ("new",)] += got == want; S[k + ("old",)] += j[6] == want
for lay in SZ:
    if S[(lay, "all", "n")]:
        print(f"{lay}: size level right, same-type reference vs the run's rings: " + " | ".join(
            f"{t} {100*S[(lay,t,'new')]/S[(lay,t,'n')]:.1f}% vs {100*S[(lay,t,'old')]/S[(lay,t,'n')]:.1f}% ({S[(lay,t,'n')]})" for t in ("all", "triangle", "square", "pentagon", "hexagon", "circle") if S[(lay, t, "n")]))
print(c.stats)
