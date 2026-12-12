"""Score plan v4 step 1 on the RAVEN development items.
Conditions: a = frozen v3 duel (from runs/vcog_ravendev*_v3 traces), b = Judge with images + Comparer
lines, c = Judge with Comparer lines only. Reports how often gold beats a distractor (both orders
averaged), split by what separates them, and round-robin top-1, for single-shape and multi-shape items.
    python step1_score.py
"""
import json, math, os, re, collections
C = __import__("os").environ["CS598_ROOT"]; V = C + "/version2"; H = V + "/probes/matrix_2026-12-11"
key = {r["id"]: r for r in map(json.loads, open(C + "/cs598_cvh/data/processed/key.jsonl"))}
SIZE = {"tiny", "small", "medium", "large", "huge"}
COL = {"white", "black", "gray", "grey", "light", "dark"}
SHAPE = {"triangle", "triangles", "square", "squares", "pentagon", "pentagons", "hexagon", "hexagons", "circle", "circles"}
NUM = {"one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "1", "2", "3", "4", "5", "6", "7", "8", "9", "objects", "object"}


def cat(a, b):
    wa, wb = (collections.Counter(re.findall(r"[a-z0-9]+", s.lower())) for s in (a, b))
    d = set((wa - wb) + (wb - wa))
    if not d:
        return "same description (finer)"
    cs = {"size" if w in SIZE else "shade" if w in COL else "shape" if w in SHAPE else "number" if w in NUM else "position/layout" for w in d}
    return next(iter(cs)) + " only" if len(cs) == 1 else "several attributes"


def single(k):
    return all(re.match(r"^(One|A|An)\b", o["description"]) and not re.search(r"\b(two|three|four|five|six|seven|eight|nine|\d) ", o["description"].lower())
               for o in k["options"])


def top1(dp, letters, gt):
    sc = {o: 0.0 for o in letters}
    for i, a in enumerate(letters):
        for b in letters[i + 1:]:
            w = (dp[f"{a}>{b}"] + 1 - dp[f"{b}>{a}"]) / 2
            sc[a] += w; sc[b] += 1 - w
    rk = sorted(letters, key=lambda o: -sc[o])
    return rk[0] == gt, gt in rk[:2]


def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b))
    n = f + k; m = min(f, k)
    return f, k, round(min(1.0, 2 * sum(math.comb(n, i) for i in range(m + 1)) / 2 ** n), 4) if n else 1.0


rows = []
for dev in ("devA", "devS"):
    pf = f"{H}/out/step1_{dev}.jsonl"; rd = f"{V}/runs/vcog_raven{dev}_v3"
    if not os.path.exists(pf):
        continue
    rec = {r["problem_id"]: r for r in map(json.loads, open(f"{rd}/records.jsonl"))}
    for l in open(pf):
        p = json.loads(l)
        if p["problem_id"] not in rec:
            continue
        tr = json.load(open(f"{rd}/traces/{p['problem_id']}.json"))
        rows.append({"dev": dev, "k": key[p["vcog_id"]], "gt": p["gt"], "a": tr["duel_p"], "b": p["duel_b"], "c": p["duel_c"],
                     "direct": rec[p["problem_id"]]["direct"]["answer"], "facts": p["facts"]})
print(f"{len(rows)} development items")
NAMES = {"a": "v3 Judge (frozen)", "b": "Judge + Comparer lines + images", "c": "Judge, Comparer lines only"}
for grp, sel in (("ALL", lambda r: True), ("random 120 (devA)", lambda r: r["dev"] == "devA"),
                 ("single-shape panels", lambda r: single(r["k"])), ("multi-shape panels", lambda r: not single(r["k"]))):
    rs = [r for r in rows if sel(r)]
    if not rs:
        continue
    print(f"\n#### {grp}: n={len(rs)}   direct {100*sum(r['direct']==r['gt'] for r in rs)/len(rs):.1f}")
    S = {c: collections.defaultdict(collections.Counter) for c in "abc"}; T = {c: [] for c in "abc"}; T2 = collections.Counter()
    for r in rs:
        desc = {o["label"]: o["description"] for o in r["k"]["options"]}; letters = sorted(desc); gt = r["gt"]
        for c in "abc":
            ok, in2 = top1(r[c], letters, gt); T[c].append(ok); T2[c] += in2
            for o in letters:
                if o == gt:
                    continue
                w = (r[c][f"{gt}>{o}"] + 1 - r[c][f"{o}>{gt}"]) / 2
                for kk in (cat(desc[gt], desc[o]), "ALL pairs"):
                    S[c][kk]["n"] += 1; S[c][kk]["ok"] += w > 0.5
    print(f"  {'gold beats distractor, by difference':36s} {'pairs':>5s} " + " ".join(f"{NAMES[c][:28]:>28s}" for c in "abc"))
    for kk in sorted(S["a"], key=lambda x: -S["a"][x]["n"]):
        print(f"  {kk:36s} {S['a'][kk]['n']:5d} " + " ".join(f"{100*S[c][kk]['ok']/S[c][kk]['n']:27.1f}%" for c in "abc"))
    print(f"  {'round-robin top-1':36s} {len(rs):5d} " + " ".join(f"{100*sum(T[c])/len(rs):27.1f}%" for c in "abc"))
    print(f"  {'gold in top 2':36s} {len(rs):5d} " + " ".join(f"{100*T2[c]/len(rs):27.1f}%" for c in "abc"))
    print(f"  top-1 b vs a (fixes, breaks, p): {mcn(T['b'], T['a'])}   c vs a: {mcn(T['c'], T['a'])}")
# How informative are the Comparer lines? Distribution of the values it gives.
for grp, sel in (("single-shape", lambda r: single(r["k"])), ("multi-shape", lambda r: not single(r["k"]))):
    c = collections.defaultdict(collections.Counter)
    for r in rows:
        if sel(r):
            for line in r["facts"].values():
                for f in line.split("; "):
                    k, v = f.split(" ", 1); c[k][v] += 1
    print(f"\nComparer answers, {grp}: " + "; ".join(
        f"{k}: " + ", ".join(f"{v} {100*n/sum(c[k].values()):.0f}%" for v, n in c[k].most_common()) for k in ("count", "type", "size", "shade", "position") if c[k]))
