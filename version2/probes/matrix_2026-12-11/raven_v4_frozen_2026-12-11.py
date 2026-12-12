"""Plan v4 for RAVEN, all layouts ("v4r"): one system, two perception routes chosen from the Describer's own output.

  Describer   one call per panel (8 cells + 8 options): every shape as "<position>: <shape type>".
  If every panel holds exactly one shape (single-shape route, plan v4b):
      Comparer v2 on all pairs of the 16 panels, forced choice in both display orders
          size   "In which panel is the shape larger?"        shade  centre patches edge to edge, "Which half is darker?"
      code tally of those answers into size and shade levels; attributes = type, size, shade
  Otherwise (multi-shape route), chosen by env MULTI:
      describe  attributes read from the descriptions = number of shapes, their positions, their types
                (no better than the Judge on the development items: 28.7 vs 29.7, so not used in the frozen run)
      judge     no attribute table; every option goes to the Judge (frozen v3 duels). Used in the frozen run.
  Then, for both routes:
  Verifier    for every attribute in which the options differ: each option value is put into row 3 and the
              Verifier says whether all three rows follow one rule (P(yes)); the best-supported value wins
  Selector    picks the option that matches the predicted values
  Judge       the frozen v3 duel answers (read from the v3 run on the same items) separate options whose
              attribute values are identical

    python raven_v4.py <bench.jsonl> <v3 run dir> <out.jsonl> [server]
    env ONLY=multi|single restricts to one route (development); LIMIT=n
"""
import json, os, re, sys, threading, collections, math
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client, letter_dist, yes_from_logprobs
from agentic.v3 import up, p_first
bench, v3dir, outp = sys.argv[1], sys.argv[2], sys.argv[3]
server = sys.argv[4] if len(sys.argv) > 4 else "v2h100"
bench = bench if os.path.isabs(bench) else os.path.join(V, bench)
v3dir = v3dir if os.path.isabs(v3dir) else os.path.join(V, v3dir)
root = os.path.dirname(bench)
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v4r')
pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "48")))
CELLS = ["11", "12", "13", "21", "22", "23", "31", "32"]
LET = list("ABCDEFGH")
POS = ["top-left", "top", "top-right", "left", "center", "right", "bottom-left", "bottom", "bottom-right", "outer", "inner"]
TYPES = ("triangle", "square", "pentagon", "hexagon", "circle")
RULES = ("constant in a row; goes up or down from left to right by a fixed step; the same three values in every row in some order; "
         "or the third value is the sum or the difference of the first two")


# ------------------------------------------------------------------ perception
def describe(img):
    q = ("\nList every shape in this panel, one after another, in exactly this form:\n<position>: <shape type>; <position>: <shape type>\n"
         "- position: where the shape sits in the panel, one of: top-left, top, top-right, left, center, right, bottom-left, bottom, bottom-right. "
         "If one shape is inside another, call them outer and inner.\n"
         "- shape type: triangle, square, pentagon, hexagon or circle\nAnswer with the one line only.")
    out = c.chat([("text", "One panel of a visual puzzle.\n"), ("image", up(img)), ("text", q)], max_tokens=90, temperature=0.0)["text"]
    line = out.strip().split("\n")[0].lower()
    objs = []
    for part in line.split(";"):
        m = re.match(r"\s*([a-z-]+)\s*:\s*(.+)", part.strip())
        if not m:
            continue
        pos = {"top-center": "top", "bottom-center": "bottom", "center-left": "left", "center-right": "right", "left-top": "top-left", "right-top": "top-right",
               "left-bottom": "bottom-left", "right-bottom": "bottom-right", "middle": "center", "centre": "center", "outside": "outer", "inside": "inner"}.get(m.group(1), m.group(1))
        typ = next((w for w in TYPES if w in m.group(2)), None)
        if pos in POS and typ:
            objs.append((pos, typ))
    return line, objs


def patch(im):
    w, h = im.size
    return im.crop((round(.42 * w), round(.42 * h), round(.58 * w), round(.58 * h))).resize((240, 240), Image.NEAREST)


def size_p(a, b):
    return p_first(c.chat([("text", "Two panels side by side: panel 1 (left) and panel 2 (right). Each shows one shape.\n"), ("image", up(D.strip([a, b], 224))),
                           ("text", "\nIn which panel is the shape larger? Answer with a single digit: 1 or 2.")], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def shade_p(a, b):
    im = Image.new("RGB", (480, 240)); im.paste(patch(a), (0, 0)); im.paste(patch(b), (240, 0))
    return p_first(c.chat([("text", "One image made of two halves: half 1 (left) and half 2 (right).\n"), ("image", im),
                           ("text", "\nWhich half is darker? Answer with a single digit: 1 or 2.")], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def tally(names, sup):
    """Bookkeeping only: sup[(a, b)] = the Comparer's support that a is larger/darker than b (both orders averaged).
    > 0.75 counts as 'a above b', < 0.25 as 'b above a', else 'same'. score = above-count minus below-count; sort;
    a panel joins the current level if it was 'same' as at least half of that level's members."""
    rel = {}
    for (a, b), s in sup.items():
        v = 1 if s > 0.75 else -1 if s < 0.25 else 0
        rel[(a, b)] = v; rel[(b, a)] = -v
    score = {n: sum(rel.get((n, m), 0) for m in names if m != n) for n in names}
    levels, group, lvl = {}, [], 0
    for n in sorted(names, key=lambda n: (score[n], n)):
        if group and sum(rel.get((n, m)) == 0 for m in group) / len(group) >= 0.5:
            group.append(n); levels[n] = lvl
            continue
        lvl += 1; group = [n]; levels[n] = lvl
    return levels


# ------------------------------------------------------------------ reasoning
def what(k):
    if k == "size":
        return "the size level of the shape (a number; larger = larger)"
    if k == "shade":
        return "the shade level of the shape (a number; larger = darker)"
    if k == "count":
        return "the number of shapes in each panel"
    if k == "positions":
        return "the places where shapes sit in each panel"
    if k == "types":
        return "the shape types present in each panel"
    return "the " + k


def check(k, rows, v):
    t = (f"A 3x3 puzzle. The values below are {what(k)}. One rule must hold along every row, the same rule in all three rows ({RULES})."
         + (" For shape types, 'goes up' means more sides: triangle, square, pentagon, hexagon, circle." if "type" in k else "") + "\n"
         + "".join(f"Row {i+1}: " + " | ".join(x if x is not None else v for x in r) + "\n" for i, r in enumerate(rows))
         + "Do all three rows follow one common rule? Answer yes or no.")
    return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def select(pred, val, letters):
    cols = list(pred)
    t = ("The missing panel must have:\n" + "".join(f"- {k}: {pred[k]}\n" for k in cols) + "Options:\n"
         + "".join(f"{L}: " + "; ".join(f"{k}: {val[k][L]}" for k in cols) + "\n" for L in letters)
         + "Which option matches best? Answer with ONLY the letter.")
    o = c.chat([("text", t)], max_tokens=2, temperature=0.0, top_logprobs=20)
    d = letter_dist(o["logprobs"], letters) or {}
    return max(d, key=d.get) if d else o["text"].strip()[:1]


def duel_pick(pid, tied):
    dp = json.load(open(f"{v3dir}/traces/{pid}.json"))["duel_p"]
    sc = {o: 0.0 for o in tied}
    for i, a in enumerate(tied):
        for b in tied[i + 1:]:
            w = (dp[f"{a}>{b}"] + 1 - dp[f"{b}>{a}"]) / 2
            sc[a] += w; sc[b] += 1 - w
    return max(tied, key=lambda o: sc[o])


def solve(e):
    letters = LET[:len(e["options"])]
    cells = D.grid_cells(os.path.join(root, e["path"][0]))
    imgs = dict(zip(CELLS, cells[:8])); imgs.update({L: D._open(os.path.join(root, o)) for L, o in zip(letters, e["options"])})
    names = CELLS + letters
    desc = dict(zip(names, pool.map(lambda n: describe(imgs[n]), names)))
    single = all(len(desc[n][1]) == 1 for n in names)
    route = "single" if single else "multi"
    if os.environ.get("ONLY") and os.environ["ONLY"] != route:
        return None
    val = {}
    if single:
        val["type"] = {n: desc[n][1][0][1] for n in names}
        pairs = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]]
        sz = dict(zip(pairs, pool.map(lambda ab: (size_p(imgs[ab[0]], imgs[ab[1]]) + 1 - size_p(imgs[ab[1]], imgs[ab[0]])) / 2, pairs)))
        sh = dict(zip(pairs, pool.map(lambda ab: (shade_p(imgs[ab[0]], imgs[ab[1]]) + 1 - shade_p(imgs[ab[1]], imgs[ab[0]])) / 2, pairs)))
        val["size"] = {n: str(v) for n, v in tally(names, sz).items()}
        val["shade"] = {n: str(v) for n, v in tally(names, sh).items()}
    elif os.environ.get("MULTI", "describe") == "judge":
        pass          # multi-shape puzzles: no attribute table; every option goes to the Judge (the frozen v3 duels)
    else:
        val["count"] = {n: str(len(desc[n][1])) for n in names}
        val["positions"] = {n: ", ".join(sorted(p for p, _ in desc[n][1])) or "none" for n in names}
        val["types"] = {n: ", ".join(sorted(t for _, t in desc[n][1])) or "none" for n in names}
        if len({len(desc[n][1]) for n in names}) == 1 and len(desc[names[0]][1]) == 2:     # two shapes everywhere: also one column per shape
            def rank(o):
                p = o[0]
                return (0 if p in ("outer",) or p.startswith("top") else 1, 0 if "left" in p else 2 if "right" in p else 1, p)
            for i in (0, 1):
                val[f"type of shape {i+1} (shapes ordered top or outer first, then left to right)"] = {n: sorted(desc[n][1], key=rank)[i][1] for n in names}
    diff = [k for k in val if len({val[k][L] for L in letters}) > 1]
    pred, support = {}, {}
    for k in diff:
        rows = [[val[k][f"{r}{cc}"] if f"{r}{cc}" in CELLS else None for cc in (1, 2, 3)] for r in (1, 2, 3)]
        cand = sorted({val[k][L] for L in letters})
        ps = list(pool.map(lambda v: check(k, rows, v), cand))
        pred[k] = cand[max(range(len(cand)), key=lambda i: ps[i])]; support[k] = dict(zip(cand, [round(p, 3) for p in ps]))
    if diff:
        pick = select(pred, val, letters)
        if pick not in letters:
            pick = letters[0]
        tied = [L for L in letters if all(val[k][L] == val[k][pick] for k in diff)]
    else:
        pick, tied = None, list(letters)
    ans = duel_pick(e["problem_id"], tied) if len(tied) > 1 else pick
    return {"problem_id": e["problem_id"], "vcog_id": e.get("vcog_id"), "gold": re.search(r"<answer>(\w)", e["solution"]).group(1), "route": route,
            "answer": ans, "selector": pick, "tied": tied, "pred": pred, "support": support,
            "desc": {n: desc[n][0] for n in names}, "options": {k: {L: val[k][L] for L in letters} for k in val},
            "all_match": [L for L in letters if diff and all(val[k][L] == pred[k] for k in diff)]}


es = [json.loads(l) for l in open(bench)]
if os.environ.get("LIMIT"):
    es = es[:int(os.environ["LIMIT"])]
done = {json.loads(l)["problem_id"] for l in open(outp)} if os.path.exists(outp) else set()
todo = [e for e in es if e["problem_id"] not in done]
print(len(es), "items,", len(todo), "to run", flush=True)
lock = threading.Lock(); fh = open(outp, "a")
with ThreadPoolExecutor(int(os.environ.get("QWORKERS", "6"))) as qp:
    for i, r in enumerate(qp.map(solve, todo), 1):
        if r is not None:
            with lock:
                fh.write(json.dumps(r) + "\n"); fh.flush()
        if i % 20 == 0 or i == len(todo):
            print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
# ------------------------------------------------------------------ report
ref = {r["problem_id"]: r for r in map(json.loads, open(f"{v3dir}/records.jsonl"))}
res = [json.loads(l) for l in open(outp)]


def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f, k, round(min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t), 4) if t else 1.0


for g in ("all", "single", "multi"):
    rs = [r for r in res if g == "all" or r["route"] == g]
    if not rs:
        continue
    n = len(rs); ok = [r["answer"] == r["gold"] for r in rs]
    v3 = [ref[r["problem_id"]]["v3"]["answer"] == r["gold"] for r in rs]; d = [ref[r["problem_id"]]["direct"]["answer"] == r["gold"] for r in rs]
    print(f"{g}: n={n}  v4 {100*sum(ok)/n:.1f}  frozen v3 {100*sum(v3)/n:.1f}  direct {100*sum(d)/n:.1f} | v4 vs v3 {mcn(ok, v3)}  v4 vs direct {mcn(ok, d)} | "
          f"Selector alone {100*sum(r['selector']==r['gold'] for r in rs)/n:.1f}; tied puzzles {sum(len(r['tied'])>1 for r in rs)} (all options tied {sum(len(r['tied'])>=4 and not r['pred'] for r in rs)}); "
          f"exactly one option matches {sum(len(r['all_match'])==1 for r in rs)} (right {sum(r['all_match']==[r['gold']] for r in rs)})")
