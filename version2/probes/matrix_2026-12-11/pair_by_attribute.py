"""Diagnostic from existing v3 traces (no model calls): how often the Judge prefers the gold option over a
distractor, split by which attribute separates the two (read from the benchmark's option descriptions)."""
import json, re, collections
C = __import__("os").environ["CS598_ROOT"]; V = C + "/version2"; T = C + "/cs598_cvh"
key = {r["id"]: r for r in map(json.loads, open(T + "/data/processed/key.jsonl"))}
SIZE = {"tiny", "small", "medium", "large", "huge"}
COL = {"white", "black", "gray", "grey", "light", "dark", "red", "blue", "green", "purple", "orange", "yellow", "pink"}
SHAPE = {"triangle", "triangles", "square", "squares", "pentagon", "pentagons", "hexagon", "hexagons", "circle", "circles",
         "star", "rectangle", "rectangles", "hollow", "notch", "notches", "lines", "rays", "octagonal", "ring"}
NUM = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "1", "2", "3", "4", "5", "6", "7", "8", "9", "objects", "object"}
def cat(a, b):
    wa, wb = (collections.Counter(re.findall(r"[a-z0-9]+", s.lower())) for s in (a, b))
    d = set((wa - wb) + (wb - wa))
    if not d: return "same description (finer difference)"
    cs = set()
    for w in d:
        cs.add("size" if w in SIZE else "colour" if w in COL else "shape" if w in SHAPE else "number" if w in NUM else "position/layout")
    return next(iter(cs)) + " only" if len(cs) == 1 else "several attributes"
def pct(x, n): return f"{100*x/n:5.1f}" if n else "    -"
for name in ("raven140", "mars480"):
    ent = {e["problem_id"]: e["vcog_id"] for e in map(json.loads, open(f"{V}/benches/vcog/{name}.jsonl"))}
    S = collections.defaultdict(collections.Counter); win = collections.Counter(); nq = 0
    blind = json.load(open(f"{V}/probes/matrix_2026-12-11/out/blind_{name}.json"))
    B = collections.defaultdict(collections.Counter)
    for l in open(f"{V}/runs/vcog_{name}_v3/records.jsonl"):
        r = json.loads(l); k = key[ent[r["problem_id"]]]; gt = r["gt"]; nq += 1
        desc = {o["label"]: o.get("description") or "" for o in k["options"]}
        dp = json.load(open(f"{V}/runs/vcog_{name}_v3/traces/{r['problem_id']}.json"))["duel_p"]
        for o in desc:
            if o == gt: continue
            c = cat(desc[gt], desc[o]); w = (dp[f"{gt}>{o}"] + 1 - dp[f"{o}>{gt}"]) / 2
            for kk in (c, "ALL"):
                S[kk]["n"] += 1; S[kk]["ok"] += w > 0.5
        for who, a in (("v3", r["v3"]["answer"]), ("direct", r["direct"]["answer"]), ("options-only", blind[k["id"]])):
            c = "correct" if a == gt else cat(desc[gt], desc.get(a, "")) if a in desc else "invalid"
            B[who][c] += 1
        ty = k.get("distractor_type")
        if ty:
            for who, a in (("v3", r["v3"]["answer"]), ("direct", r["direct"]["answer"]), ("options-only", blind[k["id"]])):
                win[(ty, who)] += a == gt
            win[(ty, "n")] += 1
    print(f"\n#### {name}: Judge prefers gold over a distractor, by what separates them")
    for c, s in sorted(S.items(), key=lambda x: -x[1]["n"]): print(f"  {c:38s} pairs {s['n']:4d}  gold wins {pct(s['ok'], s['n'])}%")
    print("  final answers by type (count):")
    cats = sorted({c for b in B.values() for c in b})
    for who, b in B.items(): print(f"    {who:13s} " + "; ".join(f"{c}: {b[c]}" for c in cats))
    for ty in sorted({t for t, _ in win}): print(f"  distractor type {ty}: n={win[(ty,'n')]} " + " ".join(f"{w} {pct(win[(ty,w)], win[(ty,'n')])}" for w in ("direct", "options-only", "v3")))
