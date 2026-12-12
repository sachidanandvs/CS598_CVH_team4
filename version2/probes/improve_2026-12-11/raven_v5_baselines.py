"""RAVEN-140: a v5 run against team-prompt direct and options-only direct on the same items (exact McNemar), by route.
    python raven_v5_baselines.py out/raven_v5b_test140.jsonl"""
import json, math, sys, os
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; HERE = os.path.dirname(os.path.abspath(__file__))
res = [json.loads(l) for l in open(os.path.join(HERE, sys.argv[1]))]
team = {json.loads(l)["id"]: json.loads(l)["pred"] for l in open(C + "/cs598_cvh/runs/vcog_raven140_direct/preds_direct.jsonl")}
blind = json.load(open(V + "/probes/matrix_2026-12-11/out/blind_raven140.json"))
bl = lambda i: blind[i] if isinstance(blind[i], str) else (blind[i].get("answer") or blind[i].get("pred") or blind[i].get("blind"))
def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f"{f} / {k}, p = {(min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t) if t else 1.0):.2g}"
print("sample options-only record:", blind[res[0]["vcog_id"]])
for g in ("all", "routed", "judge", "single", "up_down", "left_right", "in_center"):
    rs = [r for r in res if g == "all" or r["route"] == g or (g == "routed" and r["route"] != "judge")]
    n = len(rs); ok = [r["answer"] == r["gold"] for r in rs]; t = [team[r["vcog_id"]] == r["gold"] for r in rs]; b = [bl(r["vcog_id"]) == r["gold"] for r in rs]
    print(f"{g:11s} n={n:3d}  v5 {100*sum(ok)/n:.1f} | team direct {100*sum(t)/n:.1f} ({mcn(ok, t)}) | options-only direct {100*sum(b)/n:.1f} ({mcn(ok, b)})")
