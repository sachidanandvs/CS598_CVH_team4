"""Answer-set shortcut test: pick the option most similar to the other options (no grid)."""
import json, sys, collections
from pathlib import Path
import numpy as np
from PIL import Image

root = Path(sys.argv[1])                    # cs598_cvh dir
proc = root / "data/processed_cogsense"
run = root / "runs/cogsense_fluid_t1536"
key = {json.loads(l)["id"]: json.loads(l) for l in open(proc / "key_cogsense.jsonl")}
preds = {}
for m in ["direct", "full_no_history", "full", "control"]:
    preds[m] = {json.loads(l)["id"]: json.loads(l)["pred"] for l in open(run / f"preds_{m}.jsonl")}

def load(p):
    im = Image.open(proc / p).convert("L").resize((64, 64), Image.BILINEAR)
    return np.asarray(im, dtype=np.float32) / 255.0

stats = collections.defaultdict(lambda: collections.Counter())
for line in open(proc / "manifest_cogsense_fluid.jsonl"):
    it = json.loads(line)
    k = key[it["id"]]
    labs = [o["label"] for o in it["options"]]
    X = np.stack([load(o["image"]).ravel() for o in it["options"]])
    D = np.sqrt(((X[:, None, :] - X[None, :, :]) ** 2).sum(-1))
    typ = labs[int(np.argmin(D.sum(1)))]
    src = k["source"]
    for s in (src, "ALL"):
        c = stats[s]
        c["n"] += 1
        c["shortcut"] += typ == k["gold"]
        for m in preds:
            c[m] += preds[m][it["id"]] == k["gold"]
            c[m + "_agree_shortcut"] += preds[m][it["id"]] == typ
        if preds["direct"][it["id"]] == typ:
            c["direct_correct_when_agree"] += typ == k["gold"]

cols = ["shortcut", "direct", "full_no_history", "full", "control"]
print(f"{'source':24s} {'n':>4s} " + " ".join(f"{c:>15s}" for c in cols) + "   direct==shortcut  (of which correct)")
for s, c in sorted(stats.items()):
    n = c["n"]
    print(f"{s:24s} {n:4d} " + " ".join(f"{100*c[x]/n:15.1f}" for x in cols)
          + f"   {100*c['direct_agree_shortcut']/n:6.1f}%  ({c['direct_correct_when_agree']}/{c['direct_agree_shortcut']})")
