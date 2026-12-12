"""No-model answer-set shortcut on VCog MaRs-480 / RAVEN-140 (pick the option whose pixels are
closest to the other options), and how often direct / v3 agree with it. Diagnostic only."""
import json, collections
import numpy as np
from PIL import Image
C = __import__("os").environ["CS598_ROOT"]; T = C + "/cs598_cvh"; V = C + "/version2"; P = T + "/data/processed/"
key = {r["id"]: r for r in map(json.loads, open(P + "key.jsonl"))}
def load(p): return (np.asarray(Image.open(P + p).convert("L").resize((64, 64), Image.BILINEAR), dtype=np.float32) / 255).ravel()
for man, bench, run, trun in (("manifest_mars.jsonl", "mars480", "vcog_mars480_v3", "vcog_mars480_direct"),
                              ("manifest_raven140.jsonl", "raven140", "vcog_raven140_v3", "vcog_raven140_direct")):
    ent = {e["vcog_id"]: e["problem_id"] for e in map(json.loads, open(f"{V}/benches/vcog/{bench}.jsonl"))}
    rec = {r["problem_id"]: r for r in map(json.loads, open(f"{V}/runs/{run}/records.jsonl"))}
    td = {r["id"]: r["pred"] for r in map(json.loads, open(f"{T}/runs/{trun}/preds_direct.jsonl"))}
    c = collections.Counter()
    for l in open(P + man):
        it = json.loads(l); g = key[it["id"]]["gold"]; labs = [o["label"] for o in it["options"]]
        X = np.stack([load(o["image"]) for o in it["options"]]); D = np.sqrt(((X[:, None] - X[None]) ** 2).sum(-1))
        s = labs[int(np.argmin(D.sum(1)))]; r = rec[ent[it["id"]]]
        c["n"] += 1; c["sc_ok"] += s == g
        c["direct=sc"] += r["direct"]["answer"] == s; c["team=sc"] += td[it["id"]] == s; c["v3=sc"] += r["v3"]["answer"] == s
        for name, a in (("direct", r["direct"]["answer"]), ("v3", r["v3"]["answer"])):
            c[f"{name}_ok_sc_ok"] += a == g and s == g; c[f"{name}_ok_sc_bad"] += a == g and s != g
    n = c["n"]; nb = n - c["sc_ok"]
    print(bench, f"n={n} shortcut acc {100*c['sc_ok']/n:.1f}; equal to shortcut pick: direct {100*c['direct=sc']/n:.1f}%, team direct {100*c['team=sc']/n:.1f}%, v3 {100*c['v3=sc']/n:.1f}%")
    print(f"   shortcut pick is gold (n={c['sc_ok']}): direct {100*c['direct_ok_sc_ok']/c['sc_ok']:.1f}, v3 {100*c['v3_ok_sc_ok']/c['sc_ok']:.1f} | is not (n={nb}): direct {100*c['direct_ok_sc_bad']/nb:.1f}, v3 {100*c['v3_ok_sc_bad']/nb:.1f}")
