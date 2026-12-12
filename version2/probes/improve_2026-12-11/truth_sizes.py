"""Diagnostic: measured type / size / shade of every panel of the 58 CogSense single-shape RAVEN puzzles (development)."""
import sys, json, collections, numpy as np
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
sys.path.insert(0, T + '/symbolic')
import perceive
P = T + "/data/processed_cogsense/"
key = {r["id"]: r for r in map(json.loads, open(P + "key_cogsense.jsonl"))}
CELLS = ["11", "12", "13", "21", "22", "23", "31", "32"]
out = {}; sz = []; cen = []; col = []
for l in open(P + "manifest_cogsense_fluid.jsonl"):
    m = json.loads(l)
    if key[m["id"]]["source"] != "raven_center_single":
        continue
    paths = {cc: P + m["cells"][cc] for cc in CELLS}; paths.update({o["label"]: P + o["image"] for o in m["options"]})
    rec = {}
    for n, p in paths.items():
        s = perceive.shapes(p)[0]
        rec[n] = {"type": perceive.TYPE_NAMES[s["type"]], "size": round(float(s["size"]), 4), "color": int(s["color"]), "cx": round(float(s["cx"]), 3), "cy": round(float(s["cy"]), 3)}
        sz.append(s["size"]); cen.append((s["cx"], s["cy"])); col.append(int(s["color"]))
    out[m["id"]] = rec
json.dump(out, open(V + '/probes/improve_2026-12-11/out/truth_cogsense_single.json', 'w'))
sz = np.array(sz); print(len(out), 'puzzles', len(sz), 'panels')
print(sorted(collections.Counter(np.round(sz, 2)).items()))
cen = np.array(cen); print('centre mean', cen.mean(0), 'std', cen.std(0), 'min', cen.min(0), 'max', cen.max(0))
print('colours', sorted(collections.Counter(col).items()))
