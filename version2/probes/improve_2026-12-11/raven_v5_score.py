"""Score raven_v5 outputs by route against direct, frozen v3 and v4r on the same items (exact McNemar).
    python raven_v5_score.py <label> <v5 out.jsonl>:<v3 run dir>[:<v4r out.jsonl>] [...]      (several sets are pooled)"""
import json, os, sys, math, collections
V = __import__("os").environ["CS598_ROOT"] + '/version2'; HERE = os.path.dirname(os.path.abspath(__file__))


def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    p = min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t) if t else 1.0
    return f"{f} / {k}, p = {p:.2g}"


rows = []
for spec in sys.argv[2:]:
    parts = spec.split(":"); out = os.path.join(HERE, parts[0]); v3 = os.path.join(V, parts[1])
    ref = {r["problem_id"]: r for r in map(json.loads, open(v3 + "/records.jsonl"))}
    v4 = {r["problem_id"]: r for r in map(json.loads, open(os.path.join(HERE, parts[2])))} if len(parts) > 2 else {}
    for r in map(json.loads, open(out)):
        q = ref[r["problem_id"]]
        rows.append((r["route"], r["answer"] == r["gold"], q["direct"]["answer"] == r["gold"], q["v3"]["answer"] == r["gold"],
                     (v4[r["problem_id"]]["answer"] == r["gold"]) if r["problem_id"] in v4 else None, len(r["tied"]) > 1, r["all_match"] == [r["gold"]], len(r["all_match"]) == 1))
print(f"#### {sys.argv[1]}: {len(rows)} puzzles")
print("| route | n | direct | frozen v3 | v4r | **v5** | v5 vs direct (fixes / breaks) | v5 vs v3 | v5 vs v4r |")
print("|---|---|---|---|---|---|---|---|---|")
for g in ("single", "up_down", "left_right", "in_center", "routed (the four above)", "judge", "all"):
    rs = [r for r in rows if g == "all" or r[0] == g or (g.startswith("routed") and r[0] != "judge")]
    if not rs:
        continue
    n = len(rs); pc = lambda i: f"{100*sum(bool(r[i]) for r in rs)/n:.1f}"
    has4 = all(r[4] is not None for r in rs)
    print(f"| {g} | {n} | {pc(2)} | {pc(3)} | {pc(4) if has4 else '-'} | **{pc(1)}** | {mcn([r[1] for r in rs], [r[2] for r in rs])} | {mcn([r[1] for r in rs], [r[3] for r in rs])} | "
          f"{mcn([r[1] for r in rs], [r[4] for r in rs]) if has4 else '-'} |")
rt = [r for r in rows if r[0] != "judge"]
if rt:
    print(f"routed puzzles: exactly one option matches every predicted value in {sum(r[7] for r in rt)} of {len(rt)} (it is the correct one in {sum(r[6] for r in rt)}); tied and sent to the Judge {sum(r[5] for r in rt)}")
