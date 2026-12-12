"""Feasibility: measured attributes + code rule search on CogSense RAVEN items.

usage: python symbolic/run_feasibility.py ROOT [--split pilot|heldout|all] [--show ID]
Writes nothing; prints per-item results and a summary.
"""
from __future__ import annotations

import argparse, collections, json, random, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from solver import solve  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("root", type=Path)
ap.add_argument("--split", default="pilot")
ap.add_argument("--show")
ap.add_argument("--quiet", action="store_true")
a = ap.parse_args()

C = a.root / "data/processed_cogsense"
key = {json.loads(l)["id"]: json.loads(l) for l in open(C / "key_cogsense.jsonl")}
man = {json.loads(l)["id"]: json.loads(l) for l in open(C / "manifest_cogsense_fluid.jsonl")}
pilot = set(json.load(open(C / "pilot30_ids.json")))
direct = {}
pf = a.root / "runs/cogsense_fluid_t1536/preds_direct.jsonl"
if pf.exists():
    direct = {json.loads(l)["id"]: json.loads(l)["pred"] for l in open(pf)}

ids = [i for i in man if key[i]["source"].startswith("raven")]
if a.split == "pilot":
    ids = [i for i in ids if i in pilot]
elif a.split == "heldout":
    ids = [i for i in ids if i not in pilot]
if a.show:
    ids = [a.show]

stats = collections.defaultdict(collections.Counter)
rng = random.Random(0)
for i in sorted(ids, key=lambda i: key[i]["source"]):
    m, k = man[i], key[i]
    layout = k["source"].replace("raven_", "")
    cells = {c: C / p for c, p in m["cells"].items()}
    opts = {o["label"]: C / o["image"] for o in m["options"]}
    r = solve(cells, opts, layout)
    gold = k["gold"]
    best = r["best"]
    pick = best[0] if len(best) == 1 else (direct.get(i) if direct.get(i) in best else rng.choice(best))
    for s in (k["source"], "ALL"):
        st = stats[s]
        st["n"] += 1
        st["unique"] += len(best) == 1
        st["unique_correct"] += best == [gold]
        st["gold_in_best"] += gold in best
        st["best_size"] += len(best)
        st["pick_correct"] += pick == gold
        st["direct_correct"] += direct.get(i) == gold
    if not a.quiet:
        print(f"{i} {layout:15s} gold {gold} best {''.join(best):8s} scores {r['scores']} "
              f"constrained {r['n_constrained']}  rules " +
              "; ".join(f"{at}:{','.join(n for n, _ in v)}" for at, v in r["rules"].items() if v))
    if a.show:
        for c, v in r["panels"].items():
            print("  cell", c, v)
        for c, v in r["options"].items():
            print("  opt ", c, v)
        for at, v in r["rules"].items():
            print("  rule", at, v)

print(f"\n{'source':24s} {'n':>4s} {'unique':>7s} {'uniq✓':>6s} {'gold∈best':>9s} {'|best|':>6s} {'acc':>6s} {'direct':>6s}")
for s, st in sorted(stats.items()):
    n = st["n"]
    print(f"{s:24s} {n:4d} {st['unique']:7d} {st['unique_correct']:6d} {100*st['gold_in_best']/n:8.1f}% "
          f"{st['best_size']/n:6.2f} {100*st['pick_correct']/n:5.1f}% {100*st['direct_correct']/n:5.1f}%")
print("acc = unique best, else direct's answer if it is among the tied best, else a seeded random tied option")
