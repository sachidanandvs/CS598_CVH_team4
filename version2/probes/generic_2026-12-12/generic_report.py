"""Score a run of the generic system (generic_v7) against the direct baselines and the tuned systems on the same items
(accuracy, exact McNemar fixes / breaks).
    python generic_report.py mars_test|raven140|devC <generic out.jsonl>"""
import json, math, os, sys
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; P = V + '/probes'
which, outp = sys.argv[1], sys.argv[2]
outp = outp if os.path.isabs(outp) else os.path.join(os.path.dirname(os.path.abspath(__file__)), outp)


def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f"{f} / {k}, p = {(min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t) if t else 1.0):.2g}"


res = {r["vcog_id"]: r for r in map(json.loads, open(outp))}
gold = {i: r["gold"] for i, r in res.items()}
v3dir = V + {"mars_test": "/runs/vcog_mars480_v3", "raven140": "/runs/vcog_raven140_v3", "devC": "/runs/vcog_ravendevC_v3"}[which]
pid = {r["problem_id"]: i for i, r in res.items()}
others, groups = {}, {"all": list(res)}
rec = [r for r in map(json.loads, open(v3dir + "/records.jsonl")) if r["problem_id"] in pid]
others["direct (benchmark prompt)"] = {pid[r["problem_id"]]: r["direct"]["answer"] for r in rec}
others["Judge alone (v3)"] = {pid[r["problem_id"]]: r["v3"]["answer"] for r in rec}
if which == "mars_test":
    key = {r["id"]: r for r in map(json.loads, open(C + "/cs598_cvh/data/processed/key.jsonl"))}
    others["direct (team prompt)"] = {json.loads(l)["id"]: json.loads(l)["pred"] for l in open(C + "/cs598_cvh/runs/vcog_mars480_direct/preds_direct.jsonl")}
    others["tuned (v5m)"] = {r["id"]: r["answer"] for r in map(json.loads, open(P + "/improve_2026-12-11/out/mars_v5m_test.jsonl"))}
    others["earlier pipeline (v4m)"] = {r["id"]: r["answer"] for r in map(json.loads, open(P + "/matrix_2026-12-11/out/mars_v4m_test_order_0.jsonl"))}
    for ty in ("pd", "md"):
        groups[ty] = [i for i in res if key[i]["distractor_type"] == ty]
else:
    tag = "test140" if which == "raven140" else "devC"
    if which == "raven140":
        others["direct (team prompt)"] = {json.loads(l)["id"]: json.loads(l)["pred"] for l in open(C + "/cs598_cvh/runs/vcog_raven140_direct/preds_direct.jsonl")}
    v5b = {r["vcog_id"]: r for r in map(json.loads, open(P + f"/improve_2026-12-11/out/raven_v5b_{tag}.jsonl"))}
    others["tuned marks (v5b)"] = {i: r["answer"] for i, r in v5b.items()}
    others["untuned marks"] = {r["vcog_id"]: r["answer"] for r in map(json.loads, open(P + f"/improve_2026-12-12/out/uniform_{tag}.jsonl"))}
    others["no marks"] = {r["vcog_id"]: r["answer"] for r in map(json.loads, open(P + f"/improve_2026-12-12/out/pairs_{tag}.jsonl"))}
    for g in ("single", "up_down", "left_right", "in_center"):
        groups[g] = [i for i in res if v5b[i]["route"] == g]
    groups["covered layouts (v5b route)"] = [i for i in res if v5b[i]["route"] != "judge"]
    groups["grid layouts (v5b Judge route)"] = [i for i in res if v5b[i]["route"] == "judge"]
print(f"#### generic system on {which}: {len(res)} puzzles ({os.path.basename(outp)})")
for g, ids in groups.items():
    n = len(ids); ok = [res[i]["answer"] == gold[i] for i in ids]
    line = f"{g:32s} n={n:3d}  generic {100*sum(ok)/n:5.1f}"
    for name, a in others.items():
        if not all(i in a for i in ids):
            continue
        o = [a[i] == gold[i] for i in ids]
        line += f" | {name} {100*sum(o)/n:.1f} (generic vs it: {mcn(ok, o)})"
    print(line)
rs = list(res.values()); n = len(rs)
t = [r for r in rs if len(r["tied"]) > 1]; u = [r for r in rs if len(r["tied"]) == 1]
print(f"tied puzzles {len(t)} (right {sum(r['answer']==r['gold'] for r in t)}); of those with no differing column {sum(r['n_diff']==0 for r in rs)}; "
      f"untied {len(u)} (right {sum(r['answer']==r['gold'] for r in u)}); exactly one option matches every best value {sum(len(r['all_match'])==1 for r in rs)} "
      f"(right {sum(r['all_match']==[r['gold']] for r in rs)}); columns checked per puzzle {sum(r['n_diff'] for r in rs)/n:.1f}; "
      f"objects listed per panel {sum(int(v) for r in rs for v in r['table']['count'].values())/sum(len(r['table']['count']) for r in rs):.2f}")
