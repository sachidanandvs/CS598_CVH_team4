"""FROZEN 2026-12-12 13:48, before any test item (MaRs-VQA test 384, raven140, raven_devC) was run. Reported configuration = the
defaults: LEVELS=words, RULE=basic, CALC=0. Chosen on the pooled development items (MaRs-VQA dev 96 + raven_devA 120 + raven_devS 53):
A words/basic/no Calculator 39.4 (56.2 / 30.8 / 28.3); B words/combine 37.2 (51.0 / 29.2 / 30.2); C numbers/combine 32.0 (47.9 / 25.0 / 18.9);
D numbers4/combine/Calculator 32.0 (50.0 / 25.0 / 15.1).

Generic system ("v7", 2026-12-12): ONE pipeline, ONE set of prompts, for any 3x3 matrix benchmark file.
Nothing in this file depends on which benchmark it runs on: no drawn marks, no layout routes, no crop boxes per layout,
no fixed places, no benchmark vocabulary, no benchmark rule list, one selection rule. The only thing read from an item
is its grid image, its option images and how many options it has.

  Describer   one call per panel (8 grid cells + every option), the panel enlarged 3x: every object as
              "<position>: <shape>, <colour>, <size>".
  Table       (code, bookkeeping) objects in reading order (top row first, left to right); one column per object and
              attribute (shape, colour, size) plus one column with the number of objects listed.
  Verifier    for every column in which the options differ: each option value is put into row 3 and an independent call
              says whether all three rows follow one rule (P(yes)). One rule sentence for every benchmark.
  Selection   (code, bookkeeping fixed in advance) per option, the sum over the checked columns of log P(yes) of the
              option's own value (floor 0.001); the best total is the answer.
  Judge       the frozen v3 Judge (duel answers of the v3 run on the same items) separates options with equal totals,
              and answers puzzles in which no column separates the options.

Development switches (the same for every benchmark; the frozen copy fixes them):
  LEVELS=words|numbers|numbers4   size and grey shade asked as words (small/medium/large; white ... black), as numbers 1-5
                         inside the three-field form (the model often drops a field), or as numbers in a four-field form
                         "<position>: <shape>, <colour>, <darkness>, <size>" with its own darkness column
  RULE=basic|combine     the Verifier's rule sentence without / with "the third value is the sum or the difference of
                         the first two"
  CALC=0|1               numeric columns (every value a whole number) also get two arithmetic Verifiers (sum, difference)
                         in which a Calculator call works out first +/- second of each row; no mark is written by code

    python generic_v7.py <bench.jsonl> <v3 run dir> <out.jsonl> [server]
    env SUBSET=dev|test (evaluation harness only: for a MaRs-VQA file, the 16 development source puzzles / the rest), LIMIT, QWORKERS, CWORKERS
"""
import json, math, os, random, re, sys, collections
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client, yes_from_logprobs

LEVELS = os.environ.get("LEVELS", "words")
RULE = os.environ.get("RULE", "basic")
CALC = os.environ.get("CALC", "0") == "1"
CELLS = ["11", "12", "13", "21", "22", "23", "31", "32"]
LET = list("ABCDEFGH")
POS = ["top-left", "top", "top-right", "left", "center", "right", "bottom-left", "bottom", "bottom-right"]
POS_ALIAS = {"centre": "center", "middle": "center", "top-center": "top", "top-centre": "top", "bottom-center": "bottom", "bottom-centre": "bottom",
             "center-left": "left", "centre-left": "left", "center-right": "right", "centre-right": "right", "middle-left": "left", "middle-right": "right",
             "left-top": "top-left", "right-top": "top-right", "left-bottom": "bottom-left", "right-bottom": "bottom-right",
             "upper-left": "top-left", "upper-right": "top-right", "lower-left": "bottom-left", "lower-right": "bottom-right"}
ATTS = ("shape", "colour", "darkness", "size") if LEVELS == "numbers4" else ("shape", "colour", "size")


def big(im, s=3):
    return im.resize((im.width * s, im.height * s))


# ------------------------------------------------------------------ perception: one Describer for every panel
def describe(img):
    form = "<position>: <shape>, <colour>, <size>"
    if LEVELS == "numbers4":
        form = "<position>: <shape>, <colour>, <darkness>, <size>"
        col = ("- colour: the colour of its fill, one of: red, orange, yellow, green, blue, purple, pink, brown; write 'none' if the fill is white, grey or black\n"
               "- darkness: how dark its fill is, a number from 1 (white) to 5 (black)\n"
               "- size: a number from 1 (very small) to 5 (fills most of the panel)\n")
    elif LEVELS == "numbers":
        col = ("- colour: the colour of its fill, one of: red, orange, yellow, green, blue, purple, pink, brown; if the fill has no colour "
               "(white, grey or black), give its darkness as a number from 1 (white) to 5 (black)\n"
               "- size: a number from 1 (very small) to 5 (fills most of the panel)\n")
    else:
        col = ("- colour: the colour of its fill, one of: red, orange, yellow, green, blue, purple, pink, brown, white, light grey, grey, dark grey, black\n"
               "- size: small, medium or large\n")
    q = ("\nList every object in this panel, one after another, in exactly this form:\n"
         f"{form}; {form}\n"
         f"- position: where the object sits in the panel, one of: {', '.join(POS)}. If one object is inside another, list the outer one first.\n"
         "- shape: a short name with its distinguishing detail if it has one (for example: triangle, hollow circle, star with five points)\n"
         + col +
         "Thin lines that only frame or divide the panel are not objects. If the panel is empty, answer 'empty'. Answer with the one line only.")
    out = c.chat([("text", "One panel of a visual puzzle.\n"), ("image", big(img)), ("text", q)], max_tokens=220, temperature=0.0)["text"]
    return out.strip().split("\n")[0].lower()


def norm(s):
    s = re.sub(r"[^a-z0-9 -]", " ", s.lower().replace("gray", "grey"))
    s = " ".join(w for w in s.split() if w not in ("a", "an", "the"))
    return s or "none"


def parse(line):
    """'<position>: <shape>, <colour>, <size>; ...' -> {'object 1': {shape, colour, size}, ...} in reading order."""
    objs = []
    for n, part in enumerate(line.split(";")):
        m = re.match(r"\s*([a-z-]+)\s*:\s*(.+)", part.strip())
        if not m:
            continue
        pos = POS_ALIAS.get(m.group(1), m.group(1))
        f = [norm(x) for x in m.group(2).split(",")] + ["none"] * 4
        row, colm = (0 if pos.startswith("top") else 2 if pos.startswith("bottom") else 1), (0 if "left" in pos else 2 if "right" in pos else 1)
        objs.append(((row, colm, n), dict(zip(ATTS, f))))
    objs.sort(key=lambda o: o[0])
    return {f"object {i+1}": o for i, (_, o) in enumerate(objs)}


# ------------------------------------------------------------------ reasoning: one Verifier for every column
def what(k):
    if k == "count":
        return "the number of objects in each panel"
    slot, att = k.rsplit(" | ", 1)
    return f"the {att} of {slot} (objects counted from the top-left, row by row) of each panel ('none' = no such object)"


def check(k, rows, v):
    t = (f"A 3x3 puzzle. The values below are {what(k)}. "
         "One rule must hold along every row, the same rule in all three rows (for example: the same value across the row; "
         "the same three values in every row, in the same or a different order; a steady change from left to right"
         + ("; the third value is the sum or the difference of the first two" if RULE == "combine" else "") + ").\n"
         + "".join(f"Row {i+1}: " + " | ".join(x if x is not None else v for x in r) + "\n" for i, r in enumerate(rows))
         + "Do all three rows follow one common rule? Answer yes or no.")
    return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


ARITH = {"sum": ("plus", "the first value plus the second value"), "difference": ("minus", "the first value minus the second value")}


def calculate(a, b, op):
    t = c.chat([("text", f"What is {a} {ARITH[op][0]} {b}? Answer with the number only.")], max_tokens=4, temperature=0.0)["text"]
    m = re.search(r"-?\d+", t.replace("−", "-"))
    return m.group(0) if m else "?"


def check_arith(rows, v, op):
    full = [[x if x is not None else v for x in r] for r in rows]
    calc = [calculate(r[0], r[1], op) for r in full]
    t = (f"A rule is being checked on each row of a 3x3 table of numbers.\nRule: the third value of a row equals {ARITH[op][1]}.\n"
         + "".join(f"Row {i+1}: {', '.join(r)} | first {ARITH[op][0]} second = {calc[i]} | third value = {r[2]}\n" for i, r in enumerate(full))
         + "The rule holds in a row when the calculated number is the same as the third value. Does the rule hold in all three rows? Answer yes or no.")
    return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def support_of(k, rows, v, numeric):
    if CALC and numeric:
        return max(check(k, rows, v), check_arith(rows, v, "sum"), check_arith(rows, v, "difference"))
    return check(k, rows, v)


def duel_pick(pid, tied):
    dp = json.load(open(f"{v3dir}/traces/{pid}.json"))["duel_p"]
    sc = {o: 0.0 for o in tied}
    for i, a in enumerate(tied):
        for b in tied[i + 1:]:
            w = (dp[f"{a}>{b}"] + 1 - dp[f"{b}>{a}"]) / 2
            sc[a] += w; sc[b] += 1 - w
    return max(tied, key=lambda o: sc[o])


# ------------------------------------------------------------------ one puzzle
def solve(e):
    letters = LET[:len(e["options"])]
    cells = D.grid_cells(os.path.join(root, e["path"][0]))[:8]
    imgs = dict(zip(CELLS, cells)); imgs.update({L: D._open(os.path.join(root, o)) for L, o in zip(letters, e["options"])})
    names = CELLS + letters
    lines = dict(zip(names, pool.map(lambda n: describe(imgs[n]), names)))
    objs = {n: parse(lines[n]) for n in names}
    slots = sorted({k for n in names for k in objs[n]}, key=lambda s: int(s.split()[1]))
    cols = ["count"] + [f"{s} | {a}" for s in slots for a in ATTS]
    def val(n, k):
        if k == "count":
            return str(len(objs[n]))
        s, a = k.rsplit(" | ", 1)
        return objs[n].get(s, {}).get(a, "none")
    table = {k: {n: val(n, k) for n in names} for k in cols}
    diff = [k for k in cols if len({table[k][L] for L in letters}) > 1]
    pred, support = {}, {}
    for k in diff:
        rows = [[table[k][f"{r}{cc}"] if f"{r}{cc}" in CELLS else None for cc in (1, 2, 3)] for r in (1, 2, 3)]
        cand = sorted({table[k][L] for L in letters})
        numeric = all(re.fullmatch(r"\d+", x) for x in table[k].values())
        ps = list(pool.map(lambda v: support_of(k, rows, v, numeric), cand))
        pred[k] = cand[max(range(len(cand)), key=lambda i: ps[i])]; support[k] = dict(zip(cand, [round(p, 3) for p in ps]))
    score = {}
    if diff:
        score = {L: round(sum(math.log(max(support[k][table[k][L]], 1e-3)) for k in diff), 4) for L in letters}
        pick = max(letters, key=lambda L: score[L])
        tied = [L for L in letters if abs(score[L] - score[pick]) < 1e-9]
    else:
        pick, tied = None, list(letters)
    ans = duel_pick(e["problem_id"], tied) if len(tied) > 1 else pick
    return {"problem_id": e["problem_id"], "vcog_id": e.get("vcog_id"), "gold": re.search(r"<answer>(\w)", e["solution"]).group(1),
            "answer": ans, "selector": pick, "tied": tied, "pred": pred, "support": support, "score": score, "n_diff": len(diff),
            "desc": lines, "table": table,
            "all_match": [L for L in letters if diff and all(table[k][L] == pred[k] for k in diff)]}


def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f, k, round(min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t), 4) if t else 1.0


def report(outp, ids):
    ref = {r["problem_id"]: r for r in map(json.loads, open(f"{v3dir}/records.jsonl"))}
    res = [r for r in map(json.loads, open(outp)) if r["problem_id"] in ids]
    n = len(res); ok = [r["answer"] == r["gold"] for r in res]
    d = [ref[r["problem_id"]]["direct"]["answer"] == r["gold"] for r in res]; v3 = [ref[r["problem_id"]]["v3"]["answer"] == r["gold"] for r in res]
    print(f"all: n={n}  generic {100*sum(ok)/n:.1f}  frozen v3 {100*sum(v3)/n:.1f}  direct {100*sum(d)/n:.1f} | vs v3 {mcn(ok, v3)}  vs direct {mcn(ok, d)} | "
          f"pick alone {100*sum(r['selector']==r['gold'] for r in res)/n:.1f}; tied puzzles {sum(len(r['tied'])>1 for r in res)} "
          f"(right {sum(len(r['tied'])>1 and r['answer']==r['gold'] for r in res)}); no column differs {sum(r['n_diff']==0 for r in res)}; "
          f"exactly one option matches {sum(len(r['all_match'])==1 for r in res)} (right {sum(r['all_match']==[r['gold']] for r in res)}); "
          f"columns checked per puzzle {sum(r['n_diff'] for r in res)/n:.1f}", flush=True)


if __name__ == "__main__":
    bench, v3dir, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    server = sys.argv[4] if len(sys.argv) > 4 else "v2h100"
    bench = bench if os.path.isabs(bench) else os.path.join(V, bench)
    v3dir = v3dir if os.path.isabs(v3dir) else os.path.join(V, v3dir)
    root = os.path.dirname(bench)
    c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
               "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v7g')
    pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "32")))
    print(f"LEVELS={LEVELS} RULE={RULE} CALC={int(CALC)} SUBSET={os.environ.get('SUBSET', 'all')}", flush=True)
    es = [json.loads(l) for l in open(bench)]
    sub = os.environ.get("SUBSET")
    if sub in ("dev", "test"):          # evaluation harness only: the development / test split of MaRs-VQA by source puzzle (seed 0, as in mars_v5m)
        key = {r["id"]: r for r in map(json.loads, open(C + "/cs598_cvh/data/processed/key.jsonl"))}
        cl = sorted({key[e["vcog_id"]]["cluster"] for e in es})
        dev = set(random.Random(0).sample(cl, 16))
        es = [e for e in es if (key[e["vcog_id"]]["cluster"] in dev) == (sub == "dev")]
    if os.environ.get("LIMIT"):
        es = es[:int(os.environ["LIMIT"])]
    done = {json.loads(l)["problem_id"] for l in open(outp)} if os.path.exists(outp) else set()
    todo = [e for e in es if e["problem_id"] not in done]
    print(len(es), "items,", len(todo), "to run", flush=True)
    fh = open(outp, "a")
    with ThreadPoolExecutor(int(os.environ.get("QWORKERS", "6"))) as qp:
        for i, r in enumerate(qp.map(solve, todo), 1):
            fh.write(json.dumps(r) + "\n"); fh.flush()
            if i % 20 == 0 or i == len(todo):
                print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
    fh.close()
    report(outp, {e["problem_id"] for e in es})
