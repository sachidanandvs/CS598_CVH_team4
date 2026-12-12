"""FROZEN 2026-12-11 22:20 as "v5b" (before any run on raven140): identical to raven_v5_frozen_2026-12-11.py except that the default
arithmetic Verifier is VERIFIER=arith_plain: code no longer marks a row "holds / does not hold"; the Verifier reads the Calculator's
number and the third value of each row and judges that itself. VERIFIER=arith gives the earlier frozen behaviour (code mark).

Plan v5 for RAVEN (VCog rendering), all layouts: one system, the route is chosen from the Describer's own output.

  Describer   one call per panel (8 cells + 8 options): every shape as "<position>: <shape type>"  (the v4r Describer).
  Route       the position pattern that the Describer gives in at least 15 of the 16 panels:
                center                 -> single      (one centred shape)
                top + bottom           -> up_down     (two components)
                left + right           -> left_right  (two components)
                center + center (or outer + inner) -> in_center (outer shape with one centred inner shape; two components,
                                          the outer one read for type and size only)
                anything else          -> judge       (no table; every option goes to the frozen v3 Judge, as in v4r)
  Views       code cuts each panel into one sub-panel per component by fixed geometry (raven_v5_views.py).
  Per component, every answer is the model's; code only draws fixed references and counts answers:
    Reader    shape type of the sub-panel
    Size      fixed rings round the sub-panel centre, smallest first, one question per ring;
              level = 1 + the number of the largest ring the shape is said to reach beyond (0 if none)
                circle (by the Reader): ring drawn on top, "Which is larger: the red circle or the shape with the black outline?"
                other shapes: the inside of the ring is erased, two views (white / solid red disc), "is anything visible
                              outside?"; beyond if either view says yes
    Shade     the sub-panel's centre patch edge to edge with each reference grey, "Which half is darker?", both display
              orders; level = number of reference greys the patch is darker than (0 = white)
    Tie rule (fixed in advance): supports are rounded to 4 decimals; an answer counts as yes / beyond / darker only if its
              support is > 0.5. Exactly 0.5 (the two display orders cancel, or no usable token) counts as no.
  Reasoning, one column of the table at a time, for every column in which the options differ:
    Verifier  each option value is put into row 3 and an independent Verifier says whether all three rows follow one
              rule (P(yes)); this is the v4r Verifier.
    Arithmetic Verifiers (size and shade columns; two more independent checks per value, one for "third = first +
              second", one for "third = first - second"): a Calculator works out first + second (or first - second)
              of each row; a row is marked "holds" when the Calculator's number is the row's third value (a string
              comparison); a Verifier reads the three marked rows and says whether the rule holds in all three.
              (The 8B model cannot check sums in a yes/no call: sum / difference columns were 48% / 21% right with
              the general Verifier alone on measured tables, 98.9% of all level columns with the Calculator.)
    A value's support is the highest P(yes) among its Verifiers; the best-supported value is the prediction.
    Selector  picks the option that matches the predicted values.
    Judge     the frozen v3 Judge (duel answers of the v3 run on the same items) separates options with identical
              table rows, and answers every puzzle on the "judge" route.
  Reference positions (rings as a fraction of the sub-panel side, greys) sit midway between the levels the VCog rendering
  uses in each layout, found on development panels with the diagnostic measuring tool (raven_v5_calib.py).

    python raven_v5.py <bench.jsonl> <v3 run dir> <out.jsonl> [server]
    env ONLY=single|up_down|left_right|in_center|judge (development), LIMIT=n, QWORKERS, CWORKERS
"""
import json, os, re, sys, threading, collections, math
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V); sys.path.insert(0, HERE)
from agentic import data as D
from agentic.llm import Client, letter_dist, yes_from_logprobs
from agentic.v3 import up, p_first
from importlib import import_module
_views = import_module("raven_v5_views_frozen_2026-12-11")
sub_panel, ring_erased, ring_drawn, ref_shape, centre_patch, beside_grey, COMPONENTS = (getattr(_views, n) for n in ("sub_panel", "ring_erased", "ring_drawn", "ref_shape", "centre_patch", "beside_grey", "COMPONENTS"))

CELLS = ["11", "12", "13", "21", "22", "23", "31", "32"]
LET = list("ABCDEFGH")
TYPES = ("triangle", "square", "pentagon", "hexagon", "circle")
PATTERN = {("center",): "single", ("bottom", "top"): "up_down", ("left", "right"): "left_right",
           ("center", "center"): "in_center", ("inner", "outer"): "in_center"}
MIN_PANELS = 15
_TWO = [0.205, 0.28, 0.36, 0.435]
RINGS = {("single", "shape"): [0.198, 0.27, 0.345, 0.422], ("up_down", "top"): _TWO, ("up_down", "bottom"): _TWO, ("left_right", "left"): _TWO, ("left_right", "right"): _TWO,
         ("in_center", "outer"): [0.422], ("in_center", "inner"): [0.187, 0.257, 0.327, 0.399]}
RINGS_CIRCLE = {("in_center", "inner"): [0.21, 0.28, 0.345, 0.42]}    # small circles are drawn slightly larger than small polygons of the same level
NO_SHADE = {("in_center", "outer")}                # its centre is erased; the outer fill is not read
GREYS = [224, 160, 96, 32]
PATCH = 0.04
SIZE = os.environ.get("SIZE", "rings")            # rings (frozen) | ref = same-type reference outline (tried on development items: worse)
VERIFIER = os.environ.get("VERIFIER", "arith_plain")    # arith (frozen) | general = v4r Verifier only | specific = one Verifier per rule family (no gain)
FAMILIES = {
    "constant": "in every row the three values are equal",
    "progression": "in every row the values change from left to right by one fixed step (always up, or always down), with the same step in all three rows",
    "sum": "in every row the third value equals the first value plus the second value",
    "difference": "in every row the third value equals the first value minus the second value",
    "three values": "every row contains the same three different values, each exactly once, in any order",
}
RULES = ("constant in a row; goes up or down from left to right by a fixed step; the same three values in every row in some order; "
         "or the third value is the sum or the difference of the first two")
SIDES = " For shape types, 'goes up' means more sides: triangle, square, pentagon, hexagon, circle."


# ------------------------------------------------------------------ perception agents
def describe(img):
    q = ("\nList every shape in this panel, one after another, in exactly this form:\n<position>: <shape type>; <position>: <shape type>\n"
         "- position: where the shape sits in the panel, one of: top-left, top, top-right, left, center, right, bottom-left, bottom, bottom-right. "
         "If one shape is inside another, call them outer and inner.\n"
         "- shape type: triangle, square, pentagon, hexagon or circle\nAnswer with the one line only.")
    out = c.chat([("text", "One panel of a visual puzzle.\n"), ("image", up(img)), ("text", q)], max_tokens=90, temperature=0.0)["text"]
    line = out.strip().split("\n")[0].lower()
    pos = []
    for part in line.split(";"):
        m = re.match(r"\s*([a-z-]+)\s*:\s*(.+)", part.strip())
        if m and any(w in m.group(2) for w in TYPES):
            pos.append({"middle": "center", "centre": "center", "outside": "outer", "inside": "inner"}.get(m.group(1), m.group(1)))
    return line, tuple(sorted(pos))


def route_of(desc):
    n = collections.Counter(PATTERN.get(desc[k][1]) for k in desc)
    lay, k = n.most_common(1)[0]
    return lay if lay and k >= MIN_PANELS else "judge"


def read_type(sub):
    t = c.chat([("text", "This panel shows one shape.\n"), ("image", up(sub)),
                ("text", "\nWhat is the shape? Answer with one word: triangle, square, pentagon, hexagon or circle.")], max_tokens=4, temperature=0.0)["text"].lower()
    return next((w for w in TYPES if w in t), "unclear")


def _yes(parts):
    return yes_from_logprobs(c.chat(parts, max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def larger_than_ref(sub, r, typ):
    """Support that the shape is larger than a red outline of the same shape type with circumradius r."""
    nm = typ if typ in TYPES else "shape"; red = typ if typ in ("triangle", "square", "pentagon", "hexagon") else "circle"
    lp = c.chat([("text", f"A panel with a {nm} that has a black outline, and a thin red {red} drawn on top with the same centre.\n"), ("image", ref_shape(sub, r, typ)),
                 ("text", f"\nWhich is larger: the red {red} or the {nm} with the black outline? Answer with one word: red or black.")],
                max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"]
    x = y = 0.0
    for tok, l in (lp[0]["top"] if lp else []):
        w = tok.strip().lower()
        if w == "black": x += math.exp(l)
        elif w == "red": y += math.exp(l)
    return x / (x + y) if x + y > 1e-9 else 0.5


def beyond_ring(sub, r, typ):
    """Support that the shape reaches beyond the ring of radius r."""
    if SIZE == "ref":
        return larger_than_ref(sub, r, typ)
    if typ == "circle":
        lp = c.chat([("text", "A panel with a round shape that has a black outline, and a thin red circle drawn on top with the same centre.\n"), ("image", ring_drawn(sub, r)),
                     ("text", "\nWhich is larger: the red circle or the shape with the black outline? Answer with one word: red or black.")],
                    max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"]
        x = y = 0.0
        for tok, l in (lp[0]["top"] if lp else []):
            w = tok.strip().lower()
            if w == "black": x += math.exp(l)
            elif w == "red": y += math.exp(l)
        return x / (x + y) if x + y > 1e-9 else 0.5
    a = _yes([("text", "A panel in which everything inside the red circle has been erased.\n"), ("image", ring_erased(sub, r, 5, False)),
              ("text", "\nIs any part of a shape (a piece of outline or of a filled area) visible outside the red circle? Answer yes or no.")])
    b = _yes([("text", "A white panel with a solid red disc in the middle.\n"), ("image", ring_erased(sub, r, 3, True)),
              ("text", "\nIs anything else drawn on the panel outside the red disc (black or grey outlines, corners or filled areas)? Answer yes or no.")])
    return max(a, b)


def darker_than(patch, g):
    """Support that the patch is darker than the reference grey g (mean over the two display orders)."""
    q = [("text", "One image made of two halves: half 1 (left) and half 2 (right).\n"), None, ("text", "\nWhich half is darker? Answer with a single digit: 1 or 2.")]
    def ask(first):
        q2 = list(q); q2[1] = ("image", beside_grey(patch, g, first))
        return p_first(c.chat(q2, max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
    return (ask(True) + 1 - ask(False)) / 2


def yes(p):
    return round(p, 4) > 0.5          # the tie rule: exactly 0.5 counts as no


# ------------------------------------------------------------------ reasoning agents
def what(col):
    comp, att = col.rsplit(" ", 1)
    who = "the shape" if comp == "shape" else f"the {comp} shape"
    if att == "type":
        return "the shape type" if comp == "shape" else f"the shape type of {who}"
    return f"the {att} level of {who} (a number; larger = {'larger' if att == 'size' else 'darker'})"


def check(col, rows, v):
    t = (f"A 3x3 puzzle. The values below are {what(col)}. One rule must hold along every row, the same rule in all three rows ({RULES})."
         + (SIDES if col.endswith("type") else "") + "\n" + "".join(f"Row {i+1}: " + ", ".join(x if x is not None else v for x in r) + "\n" for i, r in enumerate(rows))
         + "Do all three rows follow one common rule? Answer yes or no.")
    return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def check_family(col, rows, v, fam):
    t = (f"A 3x3 table. The values are {what(col)}.\n" + "".join(f"Row {i+1}: " + ", ".join(x if x is not None else v for x in r) + "\n" for i, r in enumerate(rows))
         + f"Check this statement against each of the three rows: {FAMILIES[fam]}.\nIs the statement true for all three rows? Answer yes or no.")
    return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


ARITH = {"sum": ("plus", "the first value plus the second value"), "difference": ("minus", "the first value minus the second value")}


def calculate(a, b, op):
    """Calculator: one sum or difference, written out by the model."""
    t = c.chat([("text", f"What is {a} {ARITH[op][0]} {b}? Answer with the number only.")], max_tokens=4, temperature=0.0)["text"]
    m = re.search(r"-?\d+", t.replace("\u2212", "-"))
    return m.group(0) if m else "?"


def check_arith(col, rows, v, op):
    """Arithmetic Verifier (two agents): the Calculator works out first (+ or -) second for each row; a row is marked
    'holds' when the Calculator's number is the row's third value (a string comparison); the Verifier reads the three
    lines and says whether the rule holds in all three rows."""
    full = [[x if x is not None else v for x in r] for r in rows]
    calc = [calculate(r[0], r[1], op) for r in full]
    if VERIFIER == "arith_plain":      # no mark by code: the Verifier itself compares the Calculator's number with the third value
        t = (f"A rule is being checked on each row of a 3x3 table of numbers.\nRule: the third value of a row equals {ARITH[op][1]}.\n"
             + "".join(f"Row {i+1}: {', '.join(r)} | first {ARITH[op][0]} second = {calc[i]} | third value = {r[2]}\n" for i, r in enumerate(full))
             + "The rule holds in a row when the calculated number is the same as the third value. Does the rule hold in all three rows? Answer yes or no.")
        return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
    t = (f"A rule was checked on each row of a 3x3 table of numbers.\nRule: the third value of a row equals {ARITH[op][1]}.\n"
         + "".join(f"Row {i+1}: {', '.join(r)} | first {ARITH[op][0]} second = {calc[i]} | third = {r[2]} | {'holds' if calc[i] == r[2] else 'does not hold'}\n" for i, r in enumerate(full))
         + "Does the rule hold in all three rows? Answer yes or no.")
    return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def support_of(col, rows, v):
    """Level columns with VERIFIER=specific: one independent Verifier per rule family; the value's support is the
    highest support any family gives it. Type columns (and VERIFIER=general): the single general Verifier."""
    if VERIFIER == "specific" and not col.endswith("type"):
        return max(check_family(col, rows, v, f) for f in FAMILIES)
    if VERIFIER in ("arith", "arith_plain") and not col.endswith("type"):
        return max(check(col, rows, v), check_arith(col, rows, v, "sum"), check_arith(col, rows, v, "difference"))
    return check(col, rows, v)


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


# ------------------------------------------------------------------ one puzzle
def table(lay, imgs, names):
    """-> {column: {panel: value}} for one routed layout. Columns: '<component> type', '<component> size', '<component> shade'."""
    subs = {(n, k): sub_panel(imgs[n], lay, k) for n in names for k in COMPONENTS[lay]}
    keys = list(subs)
    types = dict(zip(keys, pool.map(lambda nk: read_type(subs[nk]), keys)))
    rings = {nk: (RINGS_CIRCLE if types[nk] == "circle" else RINGS).get((lay, nk[1]), RINGS[(lay, nk[1])]) for nk in keys}
    sj = [(nk, r) for nk in keys for r in rings[nk]]
    sp = dict(zip(sj, pool.map(lambda j: beyond_ring(subs[j[0]], j[1], types[j[0]]), sj)))
    gj = [(nk, g) for nk in keys if (lay, nk[1]) not in NO_SHADE for g in GREYS]
    patches = {nk: centre_patch(subs[nk], PATCH) for nk in keys}
    gp = dict(zip(gj, pool.map(lambda j: darker_than(patches[j[0]], j[1]), gj)))
    val = {}
    for k in COMPONENTS[lay]:
        val[f"{k} type"] = {n: types[(n, k)] for n in names}
        val[f"{k} size"] = {n: str(1 + max([i + 1 for i, r in enumerate(rings[(n, k)]) if yes(sp[((n, k), r)])], default=0)) for n in names}
        if (lay, k) not in NO_SHADE:
            val[f"{k} shade"] = {n: str(sum(yes(gp[((n, k), g)]) for g in GREYS)) for n in names}
    return val


def solve(e):
    letters = LET[:len(e["options"])]
    cells = D.grid_cells(os.path.join(root, e["path"][0]))
    imgs = dict(zip(CELLS, cells[:8])); imgs.update({L: D._open(os.path.join(root, o)) for L, o in zip(letters, e["options"])})
    names = CELLS + letters
    desc = dict(zip(names, pool.map(lambda n: describe(imgs[n]), names)))
    route = route_of(desc)
    if os.environ.get("ONLY") and os.environ["ONLY"] != route:
        return None
    val = table(route, imgs, names) if route != "judge" else {}
    diff = [k for k in val if len({val[k][L] for L in letters}) > 1]
    pred, support = {}, {}
    for k in diff:
        rows = [[val[k][f"{r}{cc}"] if f"{r}{cc}" in CELLS else None for cc in (1, 2, 3)] for r in (1, 2, 3)]
        cand = sorted({val[k][L] for L in letters})
        ps = list(pool.map(lambda v: support_of(k, rows, v), cand))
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
            "answer": ans, "selector": pick, "tied": tied, "pred": pred, "support": support, "desc": {n: desc[n][0] for n in names}, "table": val,
            "all_match": [L for L in letters if diff and all(val[k][L] == pred[k] for k in diff)],
            "n_match": {L: sum(val[k][L] == pred[k] for k in diff) for L in letters}}


def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f, k, round(min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t), 4) if t else 1.0


def report(outp, v3dir):
    ref = {r["problem_id"]: r for r in map(json.loads, open(f"{v3dir}/records.jsonl"))}
    res = [json.loads(l) for l in open(outp)]
    for g in ("all", "single", "up_down", "left_right", "in_center", "routed (all four)", "judge"):
        rs = [r for r in res if g == "all" or r["route"] == g or (g.startswith("routed") and r["route"] != "judge")]
        if not rs:
            continue
        n = len(rs); ok = [r["answer"] == r["gold"] for r in rs]
        v3 = [ref[r["problem_id"]]["v3"]["answer"] == r["gold"] for r in rs]; d = [ref[r["problem_id"]]["direct"]["answer"] == r["gold"] for r in rs]
        print(f"{g}: n={n}  v5 {100*sum(ok)/n:.1f}  frozen v3 {100*sum(v3)/n:.1f}  direct {100*sum(d)/n:.1f} | v5 vs v3 {mcn(ok, v3)}  v5 vs direct {mcn(ok, d)} | "
              f"Selector alone {100*sum(r['selector']==r['gold'] for r in rs)/n:.1f}; tied puzzles {sum(len(r['tied'])>1 for r in rs)}; "
              f"exactly one option matches {sum(len(r['all_match'])==1 for r in rs)} (right {sum(r['all_match']==[r['gold']] for r in rs)}); "
              f"Selector's pick is not a best-matching option {sum(bool(r['pred']) and r['n_match'][r['selector']] < max(r['n_match'].values()) for r in rs)}", flush=True)


if __name__ == "__main__":
    bench, v3dir, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    server = sys.argv[4] if len(sys.argv) > 4 else "v2h100"
    bench = bench if os.path.isabs(bench) else os.path.join(V, bench)
    v3dir = v3dir if os.path.isabs(v3dir) else os.path.join(V, v3dir)
    root = os.path.dirname(bench)
    c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
               "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v5r')
    pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "32")))
    es = [json.loads(l) for l in open(bench)]
    if os.environ.get("LIMIT"):
        es = es[:int(os.environ["LIMIT"])]
    done = {json.loads(l)["problem_id"] for l in open(outp)} if os.path.exists(outp) else set()
    todo = [e for e in es if e["problem_id"] not in done]
    print(len(es), "items,", len(todo), "to run", flush=True)
    lock = threading.Lock(); fh = open(outp, "a")
    with ThreadPoolExecutor(int(os.environ.get("QWORKERS", "4"))) as qp:
        for i, r in enumerate(qp.map(solve, todo), 1):
            if r is not None:
                with lock:
                    fh.write(json.dumps(r) + "\n"); fh.flush()
            if i % 10 == 0 or i == len(todo):
                print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
    fh.close()
    report(outp, v3dir)
