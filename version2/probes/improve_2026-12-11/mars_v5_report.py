"""Paired comparison of a v5m run with the frozen v4m run, direct, team direct and v3 on the same items.
    python mars_v5_report.py out/mars_v5m_test.jsonl ../matrix_2026-12-11/out/mars_v4m_test_order_0.jsonl"""
import json, math, sys, collections, os
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
key = {r["id"]: r for r in map(json.loads, open(T + "/data/processed/key.jsonl"))}
new = {r["id"]: r for r in map(json.loads, open(sys.argv[1]))}; old = {r["id"]: r for r in map(json.loads, open(sys.argv[2]))}
ids = {e["problem_id"]: e["vcog_id"] for e in map(json.loads, open(V + "/benches/vcog/mars480.jsonl"))}
direct = {ids[r["problem_id"]]: r["direct"]["answer"] for r in map(json.loads, open(V + "/runs/vcog_mars480_v3/records.jsonl"))}
team = {}
for root, _, fs in os.walk(T + "/runs"):
    for f in fs:
        if f.startswith("preds_direct") and "mars" in root:
            for l in open(os.path.join(root, f)):
                r = json.loads(l); team[r.get("id")] = r.get("pred") or r.get("answer")
def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f, k, (min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t) if t else 1.0)
def lay(i):
    d = key[i]["options"][0]["description"].lower()
    return "sector" if d.startswith("split") else "sub-blocks" if d.startswith("3 times") else "free"
I = [i for i in new if i in old]
print(len(I), "items")
groups = {"all": I, "pd": [i for i in I if key[i]["distractor_type"] == "pd"], "md": [i for i in I if key[i]["distractor_type"] == "md"]}
for L in ("sector", "sub-blocks", "free"):
    groups["key layout " + L] = [i for i in I if lay(i) == L]
for a in ("sector", "other"):
    groups["routed " + a] = [i for i in I if new[i]["layout"] == a]
for g, ii in groups.items():
    if not ii: continue
    n = [new[i]["answer"] == new[i]["gold"] for i in ii]; o = [old[i]["answer"] == old[i]["gold"] for i in ii]; d = [direct[i] == new[i]["gold"] for i in ii]
    f1, k1, p1 = mcn(n, d); f2, k2, p2 = mcn(n, o)
    extra = ""
    if team and all(i in team for i in ii):
        t = [team[i] == new[i]["gold"] for i in ii]; f3, k3, p3 = mcn(n, t); extra = f" | team direct {100*sum(t)/len(ii):.1f} ({f3}/{k3}, p={p3:.2g})"
    print(f"{g:22s} n={len(ii):3d}  v5m {100*sum(n)/len(ii):.1f}  v4m {100*sum(o)/len(ii):.1f} ({f2}/{k2}, p={p2:.2g})  direct {100*sum(d)/len(ii):.1f} ({f1}/{k1}, p={p1:.2g}){extra}")
print("key layout x route:", dict(collections.Counter((lay(i), new[i]["layout"]) for i in I)))
t = [i for i in I if len(new[i]["tied"]) > 1]
print(f"tied puzzles {len(t)}: right {sum(new[i]['answer']==new[i]['gold'] for i in t)}; untied {len(I)-len(t)}: right {sum(new[i]['answer']==new[i]['gold'] for i in I if i not in t)}")
print("answer letters:", dict(collections.Counter(new[i]["answer"] for i in I)), "gold:", dict(collections.Counter(new[i]["gold"] for i in I)))
