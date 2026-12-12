"""Probe (development items only): single-shape RAVEN route with ABSOLUTE levels read against fixed references.

Perception (every answer is the model's; code only draws the fixed references and counts the yes answers):
  type    Reader (taken from the step-3 run on the same puzzles)
  size    5 fixed rings round the panel centre (radius = 23.5, 28.5, ... 43.5 % of the panel side):
            circle (by the Reader)   "Which is larger: the red circle or the shape with the black outline?"
            other shapes             the inside of the ring is erased, in two views (white / solid red disc):
                                     "Is any part of a shape visible outside the red circle?"; yes if either view says yes
          level = 1 + number of rings the shape reaches beyond
  shade   centre patch edge to edge with each of 9 reference greys, "Which half is darker?" in both orders
          level = number of references the patch is darker than
Reasoning: unchanged (per attribute, each option value in row 3 -> independent Verifier; Selector; frozen v3 Judge for ties).
    python ruler_single.py cogsense|vcog [server]
"""
import json, os, sys, math, collections, threading
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
HERE = os.path.dirname(os.path.abspath(__file__)); OLD = V + '/probes/matrix_2026-12-11'
sys.path.insert(0, V); sys.path.insert(0, OLD)
from agentic.llm import Client, letter_dist, yes_from_logprobs
from agentic.v3 import p_first
from v4b_common import load_puzzles, CELLS
name = sys.argv[1]; server = sys.argv[2] if len(sys.argv) > 2 else "v2h100"
mk = lambda tag: Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
                        "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag=tag)
c = mk('ruler_probe'); ct = mk('v4b_step3c')
pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "32")))
# references placed midway between the benchmark's own levels (found on development items with the diagnostic measuring tool):
#   CogSense RAVEN: 6 sizes (radius 21..46 % of the side, step 5), 10 greys (step 28);  VCog RAVEN: 5 sizes (16..46 %, step 7.5), 5 greys (step 64)
REFS = {"cogsense": ([0.235, 0.285, 0.335, 0.385, 0.435], [238, 210, 182, 154, 126, 98, 70, 42, 14]),
        "vcog": ([0.198, 0.27, 0.345, 0.422], [224, 160, 96, 32]),
        "vcog_unmatched": ([0.235, 0.285, 0.335, 0.385, 0.435], [238, 210, 182, 154, 126, 98, 70, 42, 14])}
RINGS, GREYS = REFS[os.environ.get("REFS", name)]
FRAME = float(os.environ.get("FRAME", "0.03" if name == "vcog" else "0"))     # VCog cells carry the grid's border lines at their edges
ATT = ("type", "size", "shade")
RULES = ("constant in a row; goes up or down from left to right by a fixed step; the same three values in every row in some order; "
         "or the third value is the sum or the difference of the first two")
SIDES = " For shape types, 'goes up' means more sides: triangle, square, pentagon, hexagon, circle."


def prep(im, s):
    big = im.resize((im.width * s, im.height * s), Image.BICUBIC)
    if FRAME:
        d = ImageDraw.Draw(big); f = round(FRAME * big.width); W, Hh = big.size
        for box in ((0, 0, W, f), (0, Hh - f, W, Hh), (0, 0, f, Hh), (W - f, 0, W, Hh)):
            d.rectangle(box, fill=(255, 255, 255))
    return big


def erased(im, r, s, red):
    big = prep(im, s); d = ImageDraw.Draw(big); cx, cy, rr = big.width / 2, big.height / 2, r * big.width
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(230, 0, 0) if red else (255, 255, 255), outline=(230, 0, 0), width=3)
    if red:
        head = "A white panel with a solid red disc in the middle.\n"
        q = "\nIs anything else drawn on the panel outside the red disc (black or grey outlines, corners or filled areas)? Answer yes or no."
    else:
        head = "A panel in which everything inside the red circle has been erased.\n"
        q = "\nIs any part of a shape (a piece of outline or of a filled area) visible outside the red circle? Answer yes or no."
    return yes_from_logprobs(c.chat([("text", head), ("image", big), ("text", q)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def circle_q(im, r):
    big = prep(im, 3); d = ImageDraw.Draw(big); cx, cy, rr = big.width / 2, big.height / 2, r * big.width
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(230, 0, 0), width=4)
    lp = c.chat([("text", "A panel with a round shape that has a black outline, and a thin red circle drawn on top with the same centre.\n"), ("image", big),
                 ("text", "\nWhich is larger: the red circle or the shape with the black outline? Answer with one word: red or black.")],
                max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"]
    x = y = 0.0
    for tok, l in lp[0]["top"]:
        w = tok.strip().lower()
        if w == "black": x += math.exp(l)
        elif w == "red": y += math.exp(l)
    return x / (x + y) if x + y > 1e-9 else 0.5


def patch(im):
    w, h = im.size
    return im.crop((round(.42 * w), round(.42 * h), round(.58 * w), round(.58 * h))).resize((240, 240), Image.NEAREST)


def darker(a, b):
    im = Image.new("RGB", (480, 240)); im.paste(a, (0, 0)); im.paste(b, (240, 0))
    return p_first(c.chat([("text", "One image made of two halves: half 1 (left) and half 2 (right).\n"), ("image", im),
                           ("text", "\nWhich half is darker? Answer with a single digit: 1 or 2.")], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def size_level(im, typ):
    if typ == "circle":
        ps = [circle_q(im, r) for r in RINGS]
    else:
        ps = [max(erased(im, r, 5, False), erased(im, r, 3, True)) for r in RINGS]
    return 1 + sum(p > 0.5 for p in ps)


def shade_level(im):
    a = patch(im)
    def one(g):
        b = Image.new("RGB", (240, 240), (g, g, g)); return (darker(a, b) + 1 - darker(b, a)) / 2
    return sum(one(g) > 0.5 for g in GREYS)


def what(a):
    return ("the shape type" if a == "type" else f"the {a} level of the shape (a number; larger = {'larger' if a == 'size' else 'darker'})")


def predict(a, rows, cand):
    def check(v):
        t = (f"A 3x3 puzzle. The values below are {what(a)}. One rule must hold along every row, the same rule in all three rows ({RULES})."
             + (SIDES if a == "type" else "") + "\n" + "".join(f"Row {i+1}: " + ", ".join(x if x is not None else v for x in r) + "\n" for i, r in enumerate(rows))
             + "Do all three rows follow one common rule? Answer yes or no.")
        return yes_from_logprobs(ct.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
    cand = sorted(set(cand)); ps = [check(v) for v in cand]
    return cand[max(range(len(cand)), key=lambda i: ps[i])], dict(zip(cand, [round(p, 3) for p in ps]))


def select(pred, tab, letters):
    t = ("The missing panel must have: " + ", ".join(f"{a} {pred[a]}" for a in ATT) + ".\nOptions:\n"
         + "".join(f"{L}: " + ", ".join(f"{a} {tab[a][L]}" for a in ATT) + "\n" for L in letters) + "Which option matches all three? Answer with ONLY the letter.")
    o = ct.chat([("text", t)], max_tokens=2, temperature=0.0, top_logprobs=20)
    d = letter_dist(o["logprobs"], letters) or {}
    return max(d, key=d.get) if d else o["text"].strip()[:1]


ref = {}
if name == "cogsense":
    key = {r["id"]: r for r in map(json.loads, open(T + "/data/processed_cogsense/key_cogsense.jsonl"))}
    recs3 = {r["problem_id"]: r for r in map(json.loads, open(V + "/runs/full_v3/records.jsonl"))}
    ref = {i: (recs3[k["problem_id"]]["direct"]["answer"], recs3[k["problem_id"]]["v3"]["answer"], f"{V}/runs/full_v3/traces/{k['problem_id']}.json")
           for i, k in key.items() if k["problem_id"] in recs3}
else:
    for run, bench in (("vcog_ravendevA_v3", "raven_devA"), ("vcog_ravendevS_v3", "raven_devS")):
        ids = {e["problem_id"]: e["vcog_id"] for e in map(json.loads, open(f"{V}/benches/vcog/{bench}.jsonl"))}
        for r in map(json.loads, open(f"{V}/runs/{run}/records.jsonl")):
            ref[ids[r["problem_id"]]] = (r["direct"]["answer"], r["v3"]["answer"], f"{V}/runs/{run}/traces/{r['problem_id']}.json")
old = {r["id"]: r["answer"] for r in json.load(open(f"{OLD}/out/step3c_{name}_all.json"))}
types = {r["id"]: r["types"] for r in map(json.loads, open(f"{OLD}/out/step3_{name}.jsonl"))}


def duel_pick(pid, tied):
    dp = json.load(open(ref[pid][2]))["duel_p"]; sc = {o: 0.0 for o in tied}
    for i, a in enumerate(tied):
        for b in tied[i + 1:]:
            w = (dp[f"{a}>{b}"] + 1 - dp[f"{b}>{a}"]) / 2
            sc[a] += w; sc[b] += 1 - w
    return max(tied, key=lambda o: sc[o])


def solve(pz):
    pid = pz["id"]; imgs = {**pz["cells"], **pz["opts"]}; names = list(imgs); letters = sorted(pz["opts"])
    ty = types[pid]
    sz = dict(zip(names, pool.map(lambda n: size_level(imgs[n], ty[n]), names)))
    sh = dict(zip(names, pool.map(lambda n: shade_level(imgs[n]), names)))
    val = {"type": dict(ty), "size": {n: str(v) for n, v in sz.items()}, "shade": {n: str(v) for n, v in sh.items()}}
    pred, support = {}, {}
    for a in ATT:
        rows = [[val[a][f"{r}{cc}"] if f"{r}{cc}" in CELLS else None for cc in (1, 2, 3)] for r in (1, 2, 3)]
        pred[a], support[a] = predict(a, rows, [val[a][L] for L in letters])
    pick = select(pred, val, letters)
    if pick not in letters:
        pick = letters[0]
    tied = [L for L in letters if all(val[a][L] == val[a][pick] for a in ATT)]
    ans = duel_pick(pid, tied) if len(tied) > 1 and pid in ref else pick
    return {"id": pid, "gold": pz["gold"], "answer": ans, "selector": pick, "tied": tied, "pred": pred, "support": support, "table": val,
            "all_match": [L for L in letters if all(val[a][L] == pred[a] for a in ATT)]}


pzs = load_puzzles(name)
outp = f"{HERE}/out/ruler_single_{os.environ.get('REFS', name)}.jsonl"
done = {json.loads(l)["id"] for l in open(outp)} if os.path.exists(outp) else set()
todo = [p for p in pzs if p["id"] not in done]
print(len(pzs), "puzzles,", len(todo), "to run", flush=True)
fh = open(outp, "a")
with ThreadPoolExecutor(int(os.environ.get("QWORKERS", "4"))) as qp:
    for i, r in enumerate(qp.map(solve, todo), 1):
        fh.write(json.dumps(r) + "\n"); fh.flush()
        if i % 10 == 0 or i == len(todo):
            print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
fh.close()
res = [json.loads(l) for l in open(outp)]; n = len(res)
def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f, k, round(min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t), 4) if t else 1.0
ok = [r["answer"] == r["gold"] for r in res]; d = [ref[r["id"]][0] == r["gold"] for r in res]; v3 = [ref[r["id"]][1] == r["gold"] for r in res]
o = [old[r["id"]] == r["gold"] for r in res]
print(f"#### {name}: {n} single-shape puzzles, levels read against fixed references (frame {FRAME})")
print(f"  END TO END: {100*sum(ok)/n:.1f}%   v4b with pairwise levels (as frozen) {100*sum(o)/n:.1f}%   frozen v3 {100*sum(v3)/n:.1f}%   direct {100*sum(d)/n:.1f}%")
print(f"     vs pairwise levels (fixes, breaks, p): {mcn(ok, o)}   vs direct: {mcn(ok, d)}")
print(f"     Selector alone {100*sum(r['selector']==r['gold'] for r in res)/n:.1f}%; tied puzzles {sum(len(r['tied'])>1 for r in res)}; exactly one option matches {sum(len(r['all_match'])==1 for r in res)} (right {sum(r['all_match']==[r['gold']] for r in res)})")
print("     predicted value equals the gold option's table value: " + ", ".join(f"{a} {100*sum(r['pred'][a]==r['table'][a][r['gold']] for r in res)/n:.1f}%" for a in ATT))
print("     gold option's table row is unique among options: " + f"{100*sum(sum(all(r['table'][a][L]==r['table'][a][r['gold']] for a in ATT) for L in r['table']['type'] if L not in CELLS)==1 for r in res)/n:.1f}%")
