"""Plan v4b fix A/B: end to end with Comparer v2 (step3_perception_v2.py output) on single-shape RAVEN puzzles.
Same pipeline as step2c_end2end.py; the differences are the perception input (forced-choice supports) and the
size policy:  all      = size levels from all pairs
              sametype = size is used only when the Reader gives all 8 grid cells the same shape type; otherwise
                         size is left out and options that differ only in size go to the Judge.
    python step3_end2end.py cogsense|vcog all|sametype

(original docstring of step 2c follows)
Plan v4b, steps 2b (scoring) and 2c: end to end on single-shape RAVEN puzzles (development items only).

Pipeline per puzzle, all conclusions from the model:
  Reader + Comparer (step2b_perception.py output)  ->  code tally into size / shade levels (v4b_common.tally)
  per attribute: every distinct value found among the options is put into row 3 and an independent Verifier
                 says whether all three rows then follow one common rule (P(yes)); best-supported value wins
  Selector: picks the option matching the three predicted values
  tie-break: options whose table values equal the selected option's are separated by the frozen v3 Judge
             (its duel answers are read from the existing v3 runs on the same puzzles)

    python step2c_end2end.py cogsense|vcog [same_share]
"""
import json, os, re, sys, math, collections
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V); sys.path.insert(0, HERE); sys.path.insert(0, T + '/symbolic')
from agentic.llm import Client, letter_dist, yes_from_logprobs
from v4b_common import tally, CELLS

name = sys.argv[1]
policy = sys.argv[2] if len(sys.argv) > 2 else "all"
share = 0.5
c = Client(f"http://{open(C+'/server/endpoint_v2h100').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v4b_step3c')
pool = ThreadPoolExecutor(48)
ATT = ("type", "size", "shade")
RULES = ("constant in a row; goes up or down from left to right by a fixed step; the same three values in every row in some order; "
         "or the third value is the sum or the difference of the first two")
SIDES = " For shape types, 'goes up' means more sides: triangle, square, pentagon, hexagon, circle."


def what(a):
    return ("the shape type" if a == "type" else f"the {a} level of the shape (a number; larger = {'larger' if a == 'size' else 'darker'})")


def rows_text(rows, fill):
    return "".join(f"Row {i+1}: " + ", ".join(v if v is not None else fill for v in r) + "\n" for i, r in enumerate(rows))


def predict(a, rows, cand):
    def check(v):
        t = (f"A 3x3 puzzle. The values below are {what(a)}. One rule must hold along every row, the same rule in all three rows ({RULES})."
             + (SIDES if a == "type" else "") + "\n" + rows_text(rows, v) + "Do all three rows follow one common rule? Answer yes or no.")
        return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
    cand = sorted(set(cand))
    ps = list(pool.map(check, cand))
    return cand[max(range(len(cand)), key=lambda i: ps[i])], dict(zip(cand, [round(p, 3) for p in ps]))


def select(pred, tab, letters):
    used = [a for a in ATT if a in pred]
    t = ("The missing panel must have: " + ", ".join(f"{a} {pred[a]}" for a in used) + ".\nOptions:\n"
         + "".join(f"{L}: " + ", ".join(f"{a} {tab[a][L]}" for a in used) + "\n" for L in letters)
         + f"Which option matches {'all three' if len(used) == 3 else 'both'}? Answer with ONLY the letter.")
    o = c.chat([("text", t)], max_tokens=2, temperature=0.0, top_logprobs=20)
    d = letter_dist(o["logprobs"], letters) or {}
    return max(d, key=d.get) if d else o["text"].strip()[:1]


# ---- reference answers (direct, frozen v3) and the v3 Judge's duel answers for tie-breaks
ref = {}
if name == "cogsense":
    key = {r["id"]: r for r in map(json.loads, open(T + "/data/processed_cogsense/key_cogsense.jsonl"))}
    recs = {r["problem_id"]: r for r in map(json.loads, open(V + "/runs/full_v3/records.jsonl"))}
    for i, k in key.items():
        r = recs.get(k["problem_id"])
        if r:
            ref[i] = (r["direct"]["answer"], r["v3"]["answer"], f"{V}/runs/full_v3/traces/{k['problem_id']}.json")
else:
    for run, bench in (("vcog_ravendevA_v3", "raven_devA"), ("vcog_ravendevS_v3", "raven_devS")):
        ids = {e["problem_id"]: e["vcog_id"] for e in map(json.loads, open(f"{V}/benches/vcog/{bench}.jsonl"))}
        for r in map(json.loads, open(f"{V}/runs/{run}/records.jsonl")):
            ref[ids[r["problem_id"]]] = (r["direct"]["answer"], r["v3"]["answer"], f"{V}/runs/{run}/traces/{r['problem_id']}.json")


def duel_pick(pid, tied):
    dp = json.load(open(ref[pid][2]))["duel_p"]
    sc = {o: 0.0 for o in tied}
    for i, a in enumerate(tied):
        for b in tied[i + 1:]:
            w = (dp[f"{a}>{b}"] + 1 - dp[f"{b}>{a}"]) / 2
            sc[a] += w; sc[b] += 1 - w
    return max(tied, key=lambda o: sc[o])


def solve(rec):
    letters = sorted(n for n in rec["types"] if n not in CELLS)
    rec = dict(rec, pairs=[dict(p, **{a: ("larger" if p[a] > 0.75 else "smaller" if p[a] < 0.25 else "same") for a in ("size", "shade")}) | {"first": p["second"], "second": p["first"]}
                           for p in rec["pairs"]])     # tally() reads "second relative to first"; supports are for "first"
    lev = {"size": tally(rec, "size", share), "shade": tally(rec, "shade", share)}
    use = [a for a in ATT if not (a == "size" and policy == "sametype" and len({rec["types"][x] for x in CELLS}) > 1)]
    val = {"type": dict(rec["types"]), "size": {n: str(v) for n, v in lev["size"].items()}, "shade": {n: str(v) for n, v in lev["shade"].items()}}
    pred, support = {}, {}
    for a in use:
        rows = [[val[a][f"{r}{cc}"] if f"{r}{cc}" in CELLS else None for cc in (1, 2, 3)] for r in (1, 2, 3)]
        pred[a], support[a] = predict(a, rows, [val[a][L] for L in letters])
    pick = select(pred, val, letters)
    if pick not in letters:
        pick = letters[0]
    tied = [L for L in letters if all(val[a][L] == val[a][pick] for a in use)]
    ans = duel_pick(rec["id"], tied) if len(tied) > 1 and rec["id"] in ref else pick
    return {"id": rec["id"], "gold": rec["gold"], "answer": ans, "selector": pick, "tied": tied, "pred": pred, "support": support,
            "table": val, "used": use, "all_match": [L for L in letters if all(val[a][L] == pred[a] for a in use)]}


recs = [json.loads(l) for l in open(f"{HERE}/out/step3_{name}.jsonl")]
with ThreadPoolExecutor(8) as ex:
    res = list(ex.map(solve, recs))
json.dump(res, open(f"{HERE}/out/step3c_{name}_{policy}.json", "w"), indent=1)
n = len(res)


def pct(x, d): return f"{100*x/d:.1f}%" if d else "-"
def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f, k, round(min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t), 4) if t else 1.0


print(f"#### {name}: {n} single-shape puzzles, Comparer v2, size policy = {policy}; size used in {sum('size' in r['used'] for r in res)} puzzles")
# ---- 2b: how good is the perception table?
if name == "cogsense":
    from solver import panel_attrs
    P = T + "/data/processed_cogsense/"
    man = {json.loads(l)["id"]: json.loads(l) for l in open(P + "manifest_cogsense_fluid.jsonl")}
    TYPE = {1: "triangle", 2: "square", 3: "pentagon", 4: "hexagon", 5: "circle"}
    S = collections.Counter()
    for rec, r in zip(recs, res):
        m = man[rec["id"]]
        gt = {cc: panel_attrs(P + m["cells"][cc], "center_single") for cc in CELLS}
        gt.update({o["label"]: panel_attrs(P + o["image"], "center_single") for o in m["options"]})
        names = list(gt)
        S["panels"] += len(names); S["type ok"] += sum(rec["types"][x] == TYPE.get(gt[x]["type"]) for x in names)
        for a, k in (("size", "size"), ("shade", "color")):
            dense = {v: i + 1 for i, v in enumerate(sorted({gt[x][k] for x in names}))}
            S[a + " level ok"] += sum(int(r["table"][a][x]) == dense[gt[x][k]] for x in names)
            S[a + " table ok"] += all(int(r["table"][a][x]) == dense[gt[x][k]] for x in names)
            S[a + " n levels ok"] += len(set(r["table"][a].values())) == len(dense)
            for p in rec["pairs"]:
                d = gt[p["first"]][k] - gt[p["second"]][k]
                got = 1 if p[a] > 0.75 else -1 if p[a] < 0.25 else 0
                want = (d > 0) - (d < 0)
                S[a + " pair n"] += 1; S[a + " pair ok"] += got == want
                if d == 0: S[a + " same n"] += 1; S[a + " same ok"] += got == 0
                if abs(d) == 1: S[a + " 1step n"] += 1; S[a + " 1step ok"] += got == want
            for i, x in enumerate(names):
                for y in names[i + 1:]:
                    S[a + " order n"] += 1
                    S[a + " order ok"] += ((int(r["table"][a][x]) > int(r["table"][a][y])) - (int(r["table"][a][x]) < int(r["table"][a][y]))) == ((gt[x][k] > gt[y][k]) - (gt[x][k] < gt[y][k]))
        S["gold value right type"] += r["pred"]["type"] == r["table"]["type"][r["gold"]]
    print(f"  Reader: type right {pct(S['type ok'], S['panels'])}")
    for a in ("size", "shade"):
        print(f"  {a}: Comparer answer right {pct(S[a+' pair ok'], S[a+' pair n'])} (truly same: {pct(S[a+' same ok'], S[a+' same n'])}; one level apart: {pct(S[a+' 1step ok'], S[a+' 1step n'])})"
              f" | after tally: pair order right {pct(S[a+' order ok'], S[a+' order n'])}, panel level right {pct(S[a+' level ok'], S['panels'])}, "
              f"whole table right {pct(S[a+' table ok'], n)}, number of levels right {pct(S[a+' n levels ok'], n)}")
# ---- 2c: end to end
ok = [r["answer"] == r["gold"] for r in res]
d = [ref.get(r["id"], (None,))[0] == r["gold"] for r in res]; v3 = [ref.get(r["id"], (None, None))[1] == r["gold"] for r in res]
print(f"  END TO END: v4b {pct(sum(ok), n)}   frozen v3 {pct(sum(v3), n)}   direct {pct(sum(d), n)}")
print(f"     v4b vs v3 (fixes, breaks, p): {mcn(ok, v3)}   v4b vs direct: {mcn(ok, d)}")
print(f"     Selector alone (no tie-break) {pct(sum(r['selector']==r['gold'] for r in res), n)}; puzzles with tied options {sum(len(r['tied'])>1 for r in res)}; "
      f"gold among options matching all three predictions {pct(sum(r['gold'] in r['all_match'] for r in res), n)}; exactly one option matches {pct(sum(len(r['all_match'])==1 for r in res), n)}")
print("     predicted value equals the gold option's table value: " + ", ".join(f"{a} {pct(sum(r['pred'].get(a)==r['table'][a][r['gold']] for r in res if a in r['used']), sum(a in r['used'] for r in res))}" for a in ATT))
print("     gold option's table row is unique among options: " + pct(sum(sum(all(r['table'][a][L]==r['table'][a][r['gold']] for a in ATT) for L in r['table']['type'] if L not in CELLS)==1 for r in res), n))
