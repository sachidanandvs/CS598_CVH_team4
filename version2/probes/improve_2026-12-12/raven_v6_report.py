"""Score the frozen 2026-12-12 runs (uniform references, no references) next to v5b and the direct baselines, by route.
    python raven_v6_report.py test140|devC"""
import json, math, os, sys
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; HERE = os.path.dirname(os.path.abspath(__file__)); OLD = V + '/probes/improve_2026-12-11'
which = sys.argv[1]
v3dir = V + ('/runs/vcog_raven140_v3' if which == 'test140' else '/runs/vcog_ravendevC_v3')
ref = {r["problem_id"]: r for r in map(json.loads, open(v3dir + "/records.jsonl"))}
load = lambda f: {r["problem_id"]: r for r in map(json.loads, open(f))}
runs = {"calibrated (v5b)": load(OLD + f"/out/raven_v5b_{which}.jsonl"), "uniform": load(HERE + f"/out/uniform_{which}.jsonl"), "none (pairs)": load(HERE + f"/out/pairs_{which}.jsonl")}
team = blind = None
if which == "test140":
    team = {json.loads(l)["id"]: json.loads(l)["pred"] for l in open(C + "/cs598_cvh/runs/vcog_raven140_direct/preds_direct.jsonl")}
def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f"{f} / {k}, p = {(min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t) if t else 1.0):.2g}"
base = runs["calibrated (v5b)"]; ids = sorted(base)
for name, rs in runs.items():
    assert sorted(rs) == ids, (name, len(rs)); assert all(rs[i]["route"] == base[i]["route"] for i in ids), name
print(f"#### {which}: {len(ids)} puzzles")
for g in ("single", "up_down", "left_right", "in_center", "routed", "judge", "all"):
    sel = [i for i in ids if g == "all" or base[i]["route"] == g or (g == "routed" and base[i]["route"] != "judge")]
    n = len(sel); d = [ref[i]["direct"]["answer"] == base[i]["gold"] for i in sel]
    line = f"{g:11s} n={n:3d} direct {100*sum(d)/n:5.1f}"
    if team:
        t = [team[base[i]["vcog_id"]] == base[i]["gold"] for i in sel]; line += f" team {100*sum(t)/n:5.1f}"
    for name, rs in runs.items():
        ok = [rs[i]["answer"] == rs[i]["gold"] for i in sel]
        line += f" | {name} {100*sum(ok)/n:5.1f} (vs direct {mcn(ok, d)}" + (f"; vs team {mcn(ok, t)}" if team else "") + ")"
    print(line)
for name in ("uniform", "none (pairs)"):
    for g in ("all", "routed"):
        sel = [i for i in ids if g == "all" or base[i]["route"] != "judge"]
        a = [runs[name][i]["answer"] == base[i]["gold"] for i in sel]; b = [base[i]["answer"] == base[i]["gold"] for i in sel]
        print(f"{name} vs calibrated, {g}: {mcn(a, b)}")
a = [runs["uniform"][i]["answer"] == base[i]["gold"] for i in ids]; b = [runs["none (pairs)"][i]["answer"] == base[i]["gold"] for i in ids]
print("uniform vs none, all:", mcn(a, b))
