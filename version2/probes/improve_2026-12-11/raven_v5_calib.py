"""DIAGNOSTIC ONLY (development items): measure the shapes in the plan-v5 sub-panels with the classical measuring tool
(cs598_cvh/symbolic/perceive.py) to see which size and grey levels each layout uses, so that the fixed reference rings
and greys can be placed between them. Also writes out/raven_v5_truth_dev.json (per panel and component: type, size, grey)
for checking the perception agents. Nothing here is used at run time.
    python raven_v5_calib.py"""
import json, os, re, sys, collections
import numpy as np
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V); sys.path.insert(0, HERE); sys.path.insert(0, C + '/cs598_cvh/symbolic')
from agentic import data as D
import perceive
from raven_v5_views import sub_panel, COMPONENTS
TYPES = ("triangle", "square", "pentagon", "hexagon", "circle"); CELLS = ["11", "12", "13", "21", "22", "23", "31", "32"]
TMP = os.environ.get("TMPDIR", "/tmp") + f"/raven_v5_calib_{os.getpid()}.png"


def positions(line):
    o = []
    for part in line.split(";"):
        m = re.match(r"\s*([a-z-]+)\s*:\s*(.+)", part.strip())
        if m and any(w in m.group(2) for w in TYPES):
            o.append(m.group(1))
    return tuple(sorted(o))


PAT = {("center",): "single", ("bottom", "top"): "up_down", ("left", "right"): "left_right", ("center", "center"): "in_center", ("inner", "outer"): "in_center"}


def route(desc):
    n = collections.Counter(PAT.get(positions(l)) for l in desc.values())
    lay, k = n.most_common(1)[0]
    return lay if lay and k >= 15 else None


truth = {}; hist = collections.defaultdict(collections.Counter); grey = collections.defaultdict(collections.Counter); nshape = collections.Counter(); routes = collections.Counter()
for b in ("devA", "devS"):
    desc = json.load(open(f"{HERE}/out/raven_v5_desc_{b}.json")); root = V + "/benches/vcog/"
    for e in map(json.loads, open(root + f"raven_{b}.jsonl")):
        lay = route(desc[e["vcog_id"]]); routes[lay] += 1
        if not lay:
            continue
        cells = D.grid_cells(root + e["path"][0]); imgs = dict(zip(CELLS, cells[:8])); imgs.update({L: D._open(root + o) for L, o in zip("ABCDEFGH", e["options"])})
        rec = {}
        for n, im in imgs.items():
            for comp in COMPONENTS[lay]:
                sub_panel(im, lay, comp).save(TMP)
                sh = perceive.shapes(TMP); nshape[(lay, len(sh))] += 1
                if not sh:
                    continue
                s = max(sh, key=lambda x: x["area"])
                rec[f"{n}/{comp}"] = {"type": perceive.TYPE_NAMES[s["type"]], "size": round(s["size"], 4), "grey": round(s["gray"]), "cx": round(s["cx"], 3), "cy": round(s["cy"], 3)}
                hist[(lay, comp)][round(s["size"], 2)] += 1; grey[(lay, comp)][int(round(s["gray"] / 8) * 8)] += 1
        truth[e["vcog_id"]] = {"layout": lay, "panels": rec}
json.dump(truth, open(f"{HERE}/out/raven_v5_truth_dev.json", "w"))
print("routes", dict(routes)); print("shapes found per sub-panel", dict(nshape))
for k in sorted(hist):
    print(k, "size (radius / sub-panel side):", sorted(hist[k].items()))
    print("      grey:", sorted(grey[k].items()))
    c = np.array([[v["cx"], v["cy"]] for t in truth.values() if t["layout"] == k[0] for kk, v in t["panels"].items() if kk.endswith("/" + k[1])])
    print("      centre mean", c.mean(0).round(3), "std", c.std(0).round(3))
os.remove(TMP)
