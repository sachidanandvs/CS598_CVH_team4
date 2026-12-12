"""Probe (development items only): the single-shape RAVEN route with ABSOLUTE size / shade levels read against fixed
references (ruler_probe.py), instead of rank levels tallied from pairwise comparisons.
Reasoning half is unchanged from step3_end2end.py: per attribute, each option value is put into row 3 and an
independent Verifier says whether all three rows follow one rule; Selector; frozen v3 Judge for ties.
    python ruler_end2end.py ruler|truth
      ruler = size from out/mask_cogsense58.jsonl, shade from out/shade_cogsense58.jsonl, type from the Reader (step3_cogsense.jsonl)
      truth = measured levels (the ceiling of this reasoning half)
"""
import json, os, sys, math, collections
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
HERE = os.path.dirname(os.path.abspath(__file__)); OLD = V + '/probes/matrix_2026-12-11'
sys.path.insert(0, V)
from agentic.llm import Client, letter_dist, yes_from_logprobs
src = sys.argv[1]
c = Client(f"http://{open(C+'/server/endpoint_' + os.environ.get('SERVER', 'v2h100')).read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v4b_step3c')
pool = ThreadPoolExecutor(48)
CELLS = ["11", "12", "13", "21", "22", "23", "31", "32"]
ATT = ("type", "size", "shade")
RULES = ("constant in a row; goes up or down from left to right by a fixed step; the same three values in every row in some order; "
         "or the third value is the sum or the difference of the first two")
SIDES = " For shape types, 'goes up' means more sides: triangle, square, pentagon, hexagon, circle."
SZ = [0.21, 0.26, 0.31, 0.36, 0.41, 0.46]


def what(a):
    return ("the shape type" if a == "type" else f"the {a} level of the shape (a number; larger = {'larger' if a == 'size' else 'darker'})")


def predict(a, rows, cand):
    def check(v):
        t = (f"A 3x3 puzzle. The values below are {what(a)}. One rule must hold along every row, the same rule in all three rows ({RULES})."
             + (SIDES if a == "type" else "") + "\n" + "".join(f"Row {i+1}: " + ", ".join(x if x is not None else v for x in r) + "\n" for i, r in enumerate(rows))
             + "Do all three rows follow one common rule? Answer yes or no.")
        return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
    cand = sorted(set(cand)); ps = list(pool.map(check, cand))
    return cand[max(range(len(cand)), key=lambda i: ps[i])], dict(zip(cand, [round(p, 3) for p in ps]))


def select(pred, tab, letters):
    t = ("The missing panel must have: " + ", ".join(f"{a} {pred[a]}" for a in ATT) + ".\nOptions:\n"
         + "".join(f"{L}: " + ", ".join(f"{a} {tab[a][L]}" for a in ATT) + "\n" for L in letters) + "Which option matches all three? Answer with ONLY the letter.")
    o = c.chat([("text", t)], max_tokens=2, temperature=0.0, top_logprobs=20)
    d = letter_dist(o["logprobs"], letters) or {}
    return max(d, key=d.get) if d else o["text"].strip()[:1]


key = {r["id"]: r for r in map(json.loads, open(T + "/data/processed_cogsense/key_cogsense.jsonl"))}
recs3 = {r["problem_id"]: r for r in map(json.loads, open(V + "/runs/full_v3/records.jsonl"))}
ref = {i: (recs3[k["problem_id"]]["direct"]["answer"], recs3[k["problem_id"]]["v3"]["answer"], f"{V}/runs/full_v3/traces/{k['problem_id']}.json")
       for i, k in key.items() if k["problem_id"] in recs3}
old = {r["id"]: r["answer"] for r in json.load(open(OLD + "/out/step3c_cogsense_all.json"))}
truth = json.load(open(HERE + "/out/truth_cogsense_single.json"))
types = {r["id"]: r["types"] for r in map(json.loads, open(OLD + "/out/step3_cogsense.jsonl"))}
gold = {r["id"]: r["gold"] for r in map(json.loads, open(OLD + "/out/step3_cogsense.jsonl"))}
if src == "ruler":
    # SIZE_KEY / SHADE_FILE / SHADE_KEY: read levels written by another probe (whole_grid_probe.py); defaults as before
    size = {r["id"]: {n: sum(p > 0.5 for p in ps) + 1 for n, ps in r[os.environ.get("SIZE_KEY", "p")].items()} for r in map(json.loads, open(HERE + "/out/" + os.environ.get("SIZE_FILE", "mask_cogsense58.jsonl")))}
    shade = {r["id"]: {n: sum(p > 0.5 for p in ps) for n, ps in r[os.environ.get("SHADE_KEY", "p")].items()} for r in map(json.loads, open(HERE + "/out/" + os.environ.get("SHADE_FILE", "shade_cogsense58.jsonl")))}
else:
    size = {i: {n: min(range(6), key=lambda k: abs(SZ[k] - t["size"])) + 1 for n, t in tr.items()} for i, tr in truth.items()}
    shade = {i: {n: t["color"] for n, t in tr.items()} for i, tr in truth.items()}
    types = {i: {n: t["type"] for n, t in tr.items()} for i, tr in truth.items()}


def duel_pick(pid, tied):
    dp = json.load(open(ref[pid][2]))["duel_p"]; sc = {o: 0.0 for o in tied}
    for i, a in enumerate(tied):
        for b in tied[i + 1:]:
            w = (dp[f"{a}>{b}"] + 1 - dp[f"{b}>{a}"]) / 2
            sc[a] += w; sc[b] += 1 - w
    return max(tied, key=lambda o: sc[o])


def solve(pid):
    letters = sorted(n for n in types[pid] if n not in CELLS)
    val = {"type": dict(types[pid]), "size": {n: str(v) for n, v in size[pid].items()}, "shade": {n: str(v) for n, v in shade[pid].items()}}
    pred, support = {}, {}
    for a in ATT:
        rows = [[val[a][f"{r}{cc}"] if f"{r}{cc}" in CELLS else None for cc in (1, 2, 3)] for r in (1, 2, 3)]
        pred[a], support[a] = predict(a, rows, [val[a][L] for L in letters])
    pick = select(pred, val, letters)
    if pick not in letters:
        pick = letters[0]
    tied = [L for L in letters if all(val[a][L] == val[a][pick] for a in ATT)]
    ans = duel_pick(pid, tied) if len(tied) > 1 and pid in ref else pick
    return {"id": pid, "gold": gold[pid], "answer": ans, "selector": pick, "tied": tied, "pred": pred, "support": support, "table": val,
            "all_match": [L for L in letters if all(val[a][L] == pred[a] for a in ATT)]}


ids = [i for i in size if i in shade]
with ThreadPoolExecutor(8) as ex:
    res = list(ex.map(solve, ids))
json.dump(res, open(f"{HERE}/out/ruler_end2end_{src}{os.environ.get('TAG', '')}.json", "w"), indent=1)
n = len(res)
def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f, k, round(min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t), 4) if t else 1.0
ok = [r["answer"] == r["gold"] for r in res]; d = [ref[r["id"]][0] == r["gold"] for r in res]; v3 = [ref[r["id"]][1] == r["gold"] for r in res]
o = [old[r["id"]] == r["gold"] for r in res]
S = collections.Counter()
for r in res:
    tr = truth[r["id"]]
    for nm in tr:
        S["panels"] += 1
        S["size"] += int(r["table"]["size"][nm]) == min(range(6), key=lambda k: abs(SZ[k] - tr[nm]["size"])) + 1
        S["shade"] += int(r["table"]["shade"][nm]) == tr[nm]["color"]; S["type"] += r["table"]["type"][nm] == tr[nm]["type"]
    S["size tab"] += all(int(r["table"]["size"][nm]) == min(range(6), key=lambda k: abs(SZ[k] - tr[nm]["size"])) + 1 for nm in tr)
    S["shade tab"] += all(int(r["table"]["shade"][nm]) == tr[nm]["color"] for nm in tr)
print(f"#### {n} CogSense single-shape puzzles, levels from: {src}")
print(f"  panel value right: type {100*S['type']/S['panels']:.1f}%  size {100*S['size']/S['panels']:.1f}%  shade {100*S['shade']/S['panels']:.1f}% | whole table right: size {100*S['size tab']/n:.1f}%  shade {100*S['shade tab']/n:.1f}%")
print(f"  END TO END: {100*sum(ok)/n:.1f}%   v4b with pairwise levels (as frozen) {100*sum(o)/n:.1f}%   frozen v3 {100*sum(v3)/n:.1f}%   direct {100*sum(d)/n:.1f}%")
print(f"     vs pairwise levels (fixes, breaks, p): {mcn(ok, o)}   vs direct: {mcn(ok, d)}")
print(f"     Selector alone {100*sum(r['selector']==r['gold'] for r in res)/n:.1f}%; tied puzzles {sum(len(r['tied'])>1 for r in res)}; exactly one option matches {sum(len(r['all_match'])==1 for r in res)} (right {sum(r['all_match']==[r['gold']] for r in res)})")
print("     predicted value equals the gold option's table value: " + ", ".join(f"{a} {100*sum(r['pred'][a]==r['table'][a][r['gold']] for r in res)/n:.1f}%" for a in ATT))
