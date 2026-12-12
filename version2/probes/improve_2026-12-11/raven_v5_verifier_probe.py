"""Probe (development items; text only): the Verifier on MEASURED size / shade tables of the routed development puzzles.
  general   the v4r Verifier: one call per candidate value, "do all three rows follow one common rule?" (rules listed)
  arith     general plus two arithmetic Verifiers (sum, difference), each made of a Row Checker (one row, one fact per
            call) and a Verifier that reads the three verdicts; a candidate's support is the highest of the three
  specific  one independent Verifier per rule family and candidate value, each asked whether all three rows satisfy
            exactly that rule; a candidate's support is the highest support any rule family gives it
Scored by whether the best-supported candidate equals the correct option's value.
    python raven_v5_verifier_probe.py [server]"""
import json, os, sys, collections
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V); sys.path.insert(0, HERE)
from agentic.llm import Client, yes_from_logprobs
import raven_v5 as R
server = sys.argv[1] if len(sys.argv) > 1 else "v2h100"
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v5r')
R.c = c
truth = json.load(open(HERE + "/out/raven_v5_truth_dev.json"))
key = {r["id"]: r for r in map(json.loads, open(C + "/cs598_cvh/data/processed/key.jsonl"))}
SZ = {"single": [0.16, 0.235, 0.305, 0.385, 0.46], "up_down": [0.17, 0.24, 0.32, 0.40, 0.47], "left_right": [0.17, 0.24, 0.32, 0.40, 0.47], "in_center": [0.15, 0.23, 0.295, 0.36, 0.44]}
GL = [255, 192, 128, 64, 0]
FAMILIES = {
    "constant": "in every row the three values are equal",
    "progression": "in every row the values change from left to right by one fixed step (always up, or always down), with the same step in all three rows",
    "sum": "in every row the third value equals the first value plus the second value",
    "difference": "in every row the third value equals the first value minus the second value",
    "three values": "every row contains the same three different values, each exactly once, in any order",
}


def specific(col, rows, v, fam):
    t = (f"A 3x3 table. The values are {R.what(col)}.\n" + "".join(f"Row {i+1}: " + ", ".join(x if x is not None else v for x in r) + "\n" for i, r in enumerate(rows))
         + f"Check this statement against each of the three rows: {FAMILIES[fam]}.\nIs the statement true for all three rows? Answer yes or no.")
    return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


jobs = []
for pid, t in truth.items():
    lay = t["layout"]; gold = key[pid]["gold"]; P = t["panels"]
    for comp in R.COMPONENTS[lay]:
        for att in ("size", "shade"):
            if comp == "outer" and att == "shade":
                continue
            def tv(n):
                m = P.get(f"{n}/{comp}")
                if m is None: return None
                lv = [0.385, 0.46] if comp == "outer" else [0.17, 0.25, 0.31, 0.38, 0.465] if (lay == "in_center" and m["type"] == "circle") else SZ[lay]
                return str(1 + min(range(len(lv)), key=lambda i: abs(lv[i] - m["size"]))) if att == "size" else str(min(range(5), key=lambda i: abs(GL[i] - m["grey"])))
            vals = {n: tv(n) for n in R.CELLS + R.LET}
            if any(v is None for v in vals.values()):
                continue
            cand = sorted({vals[L] for L in R.LET})
            if len(cand) < 2:
                continue
            rows = [[vals[f"{r}{cc}"] if f"{r}{cc}" in R.CELLS else None for cc in (1, 2, 3)] for r in (1, 2, 3)]
            jobs.append((pid, lay, f"{comp} {att}", rows, cand, vals[gold]))


def one(j):
    pid, lay, col, rows, cand, gv = j
    g = [R.check(col, rows, v) for v in cand]
    s = {f: [specific(col, rows, v, f) for v in cand] for f in FAMILIES}
    ar = {op: [R.check_arith(col, rows, v, op) for v in cand] for op in ("sum", "difference")}
    return {"id": pid, "layout": lay, "col": col, "rows": rows, "cand": cand, "gold": gv, "general": [round(x, 3) for x in g], "specific": {f: [round(x, 3) for x in v] for f, v in s.items()},
            "arith": {op: [round(x, 3) for x in v] for op, v in ar.items()}}


with ThreadPoolExecutor(int(os.environ.get("CWORKERS", "24"))) as ex:
    res = list(ex.map(one, jobs))
json.dump(res, open(HERE + "/out/raven_v5_verifier_probe.json", "w"))
S = collections.Counter()
for r in res:
    att = r["col"].rsplit(" ", 1)[1]; n = len(r["cand"])
    best = lambda sc: r["cand"][max(range(n), key=lambda i: sc[i])]
    spec = [max(r["specific"][f][i] for f in FAMILIES) for i in range(n)]
    both = [max(spec[i], r["general"][i]) for i in range(n)]
    for k in (att, "all"):
        S[k, "n"] += 1; S[k, "general"] += best(r["general"]) == r["gold"]; S[k, "specific"] += best(spec) == r["gold"]; S[k, "max of both"] += best(both) == r["gold"]
        ar = [max(r["general"][i], r["arith"]["sum"][i], r["arith"]["difference"][i]) for i in range(n)]
        S[k, "arith"] += best(ar) == r["gold"]
for k in ("size", "shade", "all"):
    print(f"{k}: {S[k,'n']} columns | best candidate = correct value: general {100*S[k,'general']/S[k,'n']:.1f}%  specific {100*S[k,'specific']/S[k,'n']:.1f}%  max of both {100*S[k,'max of both']/S[k,'n']:.1f}%  general + row-wise sum / difference Verifiers {100*S[k,'arith']/S[k,'n']:.1f}%")
print(c.stats)
