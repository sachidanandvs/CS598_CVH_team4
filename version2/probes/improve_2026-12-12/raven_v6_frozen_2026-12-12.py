"""FROZEN 2026-12-12 10:20, before any run on raven_devC or raven140. Two reported configurations, both with the defaults
LADDER=T, BOOK=count, VERIFIER=arith_plain, QSIZE=larger:  PERC=uniform ("uniform references")  and  PERC=pairs ("no references").
Development (devA + devS, 115 routed puzzles): uniform 68.7 (shifted ladder Th 68.7; rank 63.5; general Verifier 61.7); pairs 38.3
(general Verifier 38.3; QSIZE=enclose 40.8 vs 36.7 on devS only, not adopted); tuned references (v5b) 85.2.

RAVEN (VCog rendering), 2026-12-12: two variants of v5b that differ ONLY in how size and shade are read.
Route, cut-outs, Reader, Verifiers (no code mark), Selector and Judge are the frozen v5b code, imported unchanged.

  PERC=uniform  (option 1, "untuned ladder"): drawn rings and reference greys as in v5b, but ONE evenly spaced ladder
                for every layout, component and benchmark; no rung is placed with reference to a renderer's levels.
                  LADDER=T   "ten equal steps", fixed before any run:
                             rings at 5 %, 10 %, ..., 45 % of the sub-panel side; greys at 255 x k / 10 (230 ... 26)
                  LADDER=Th  the same ladder shifted by half a step (sensitivity check on development items only):
                             rings at 7.5 %, ..., 47.5 %; greys at 242 ... 13
                value = the number of the largest ring passed / the number of greys the patch is darker than
  PERC=pairs    (option 2, "no drawn reference"): the 16 cut-outs of a component are compared with each other, every
                pair in both display orders (the v4r Comparer):
                  size   two cut-outs side by side, "In which panel is the shape larger?"
                  shade  the two centre patches edge to edge, "Which half is darker?"
                code tally of those answers into rank levels (the v4r rule: support > 0.75 = above, < 0.25 = below,
                otherwise same; sort by above-minus-below; a panel joins a level if it was "same" as at least half of it)
  QSIZE=larger|enclose   (pairs only) wording of the size question; enclose was a development try
  BOOK=count|rank   (uniform only) count = the ladder value as it is; rank = the distinct values of a column renumbered
                    1..k within the puzzle (bookkeeping)
  VERIFIER=arith_plain|general   as in v5b (arith_plain = Calculator + arithmetic Verifiers without a code mark)

    python raven_v6.py <bench.jsonl> <v3 run dir> <out.jsonl> [server]        env ONLY=<route>, LIMIT=n, QWORKERS, CWORKERS
"""
import itertools, json, os, re, sys, threading, collections
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'
OLD = V + '/probes/improve_2026-12-11'
sys.path.insert(0, V); sys.path.insert(0, OLD)
from agentic import data as D
from agentic.llm import Client
from agentic.v3 import up, p_first
m = import_module("raven_v5b_frozen_2026-12-11")

PERC = os.environ.get("PERC", "uniform")
LADDER = os.environ.get("LADDER", "T")
BOOK = os.environ.get("BOOK", "count")
m.VERIFIER = os.environ.get("VERIFIER", "arith_plain")
RINGS_U = {"T": [round(0.05 * k, 3) for k in range(1, 10)], "Th": [round(0.025 + 0.05 * k, 3) for k in range(1, 10)]}
GREYS_U = {"T": [round(255 * k / 10) for k in range(9, 0, -1)], "Th": [round(255 * (k + 0.5) / 10) for k in range(9, -1, -1)]}
CELLS, LET, COMPONENTS, NO_SHADE = m.CELLS, m.LET, m.COMPONENTS, m.NO_SHADE


# ------------------------------------------------------------------ option 1: one evenly spaced ladder
def table_uniform(lay, imgs, names):
    rings, greys = RINGS_U[LADDER], GREYS_U[LADDER]
    subs = {(n, k): m.sub_panel(imgs[n], lay, k) for n in names for k in COMPONENTS[lay]}
    keys = list(subs)
    types = dict(zip(keys, m.pool.map(lambda nk: m.read_type(subs[nk]), keys)))
    sj = [(nk, r) for nk in keys for r in rings]
    sp = dict(zip(sj, m.pool.map(lambda j: m.beyond_ring(subs[j[0]], j[1], types[j[0]]), sj)))
    gj = [(nk, g) for nk in keys if (lay, nk[1]) not in NO_SHADE for g in greys]
    patches = {nk: m.centre_patch(subs[nk], m.PATCH) for nk in keys}
    gp = dict(zip(gj, m.pool.map(lambda j: m.darker_than(patches[j[0]], j[1]), gj)))
    val, raw = {}, {}
    for k in COMPONENTS[lay]:
        val[f"{k} type"] = {n: types[(n, k)] for n in names}
        val[f"{k} size"] = {n: str(max([i + 1 for i, r in enumerate(rings) if m.yes(sp[((n, k), r)])], default=0)) for n in names}
        raw[f"{k} size"] = {n: [round(sp[((n, k), r)], 3) for r in rings] for n in names}
        if (lay, k) not in NO_SHADE:
            val[f"{k} shade"] = {n: str(sum(m.yes(gp[((n, k), g)]) for g in greys)) for n in names}
            raw[f"{k} shade"] = {n: [round(gp[((n, k), g)], 3) for g in greys] for n in names}
    return val, raw


# ------------------------------------------------------------------ option 2: the puzzle's own panels compared in pairs
QSIZE = os.environ.get("QSIZE", "larger")      # larger (v4r wording) | enclose = "the smallest circle that fits round the shape" (development try)


def size_p(a, b):
    if QSIZE == "enclose":
        return p_first(m.c.chat([("text", "Two panels side by side: panel 1 (left) and panel 2 (right). Each shows one shape.\n"), ("image", up(D.strip([a, b], 224))),
                                 ("text", "\nImagine the smallest circle that fits round each shape. In which panel is that circle larger? Answer with a single digit: 1 or 2.")],
                                max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
    return p_first(m.c.chat([("text", "Two panels side by side: panel 1 (left) and panel 2 (right). Each shows one shape.\n"), ("image", up(D.strip([a, b], 224))),
                             ("text", "\nIn which panel is the shape larger? Answer with a single digit: 1 or 2.")], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def shade_p(pa, pb):
    from PIL import Image
    im = Image.new("RGB", (480, 240)); im.paste(pa, (0, 0)); im.paste(pb, (240, 0))
    return p_first(m.c.chat([("text", "One image made of two halves: half 1 (left) and half 2 (right).\n"), ("image", im),
                             ("text", "\nWhich half is darker? Answer with a single digit: 1 or 2.")], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def tally(names, sup):
    """Bookkeeping only (the v4r rule, unchanged): sup[(a, b)] = the Comparer's support that a is larger / darker than b
    (both display orders averaged). > 0.75 = 'a above b', < 0.25 = 'b above a', else 'same'. score = above-count minus
    below-count; sort; a panel joins the current level if it was 'same' as at least half of that level's members."""
    rel = {}
    for (a, b), s in sup.items():
        v = 1 if s > 0.75 else -1 if s < 0.25 else 0
        rel[(a, b)] = v; rel[(b, a)] = -v
    score = {n: sum(rel.get((n, x), 0) for x in names if x != n) for n in names}
    levels, group, lvl = {}, [], 0
    for n in sorted(names, key=lambda n: (score[n], n)):
        if group and sum(rel.get((n, x)) == 0 for x in group) / len(group) >= 0.5:
            group.append(n); levels[n] = lvl
            continue
        lvl += 1; group = [n]; levels[n] = lvl
    return levels


def table_pairs(lay, imgs, names):
    subs = {(n, k): m.sub_panel(imgs[n], lay, k) for n in names for k in COMPONENTS[lay]}
    keys = list(subs)
    types = dict(zip(keys, m.pool.map(lambda nk: m.read_type(subs[nk]), keys)))
    patches = {nk: m.centre_patch(subs[nk], m.PATCH) for nk in keys}
    pairs = list(itertools.combinations(names, 2))
    val, raw = {}, {}
    for k in COMPONENTS[lay]:
        val[f"{k} type"] = {n: types[(n, k)] for n in names}
        s = list(m.pool.map(lambda ab: (size_p(subs[(ab[0], k)], subs[(ab[1], k)]) + 1 - size_p(subs[(ab[1], k)], subs[(ab[0], k)])) / 2, pairs))
        sup = dict(zip(pairs, s)); val[f"{k} size"] = {n: str(v) for n, v in tally(names, sup).items()}
        raw[f"{k} size"] = {f"{a}>{b}": round(p, 3) for (a, b), p in sup.items()}
        if (lay, k) not in NO_SHADE:
            s = list(m.pool.map(lambda ab: (shade_p(patches[(ab[0], k)], patches[(ab[1], k)]) + 1 - shade_p(patches[(ab[1], k)], patches[(ab[0], k)])) / 2, pairs))
            sup = dict(zip(pairs, s)); val[f"{k} shade"] = {n: str(v) for n, v in tally(names, sup).items()}
            raw[f"{k} shade"] = {f"{a}>{b}": round(p, 3) for (a, b), p in sup.items()}
    return val, raw


def rank(col):
    order = sorted({int(v) for v in col.values()})
    return {n: str(order.index(int(v)) + 1) for n, v in col.items()}


# ------------------------------------------------------------------ one puzzle (the tail is v5b's solve, unchanged)
def solve(e):
    letters = LET[:len(e["options"])]
    cells = D.grid_cells(os.path.join(m.root, e["path"][0]))
    imgs = dict(zip(CELLS, cells[:8])); imgs.update({L: D._open(os.path.join(m.root, o)) for L, o in zip(letters, e["options"])})
    names = CELLS + letters
    desc = dict(zip(names, m.pool.map(lambda n: m.describe(imgs[n]), names)))
    route = m.route_of(desc)
    if os.environ.get("ONLY") and os.environ["ONLY"] != route:
        return None
    val, raw = ({}, {}) if route == "judge" else (table_uniform if PERC == "uniform" else table_pairs)(route, imgs, names)
    if PERC == "uniform" and BOOK == "rank":
        val = {k: (v if k.endswith("type") else rank(v)) for k, v in val.items()}
    diff = [k for k in val if len({val[k][L] for L in letters}) > 1]
    pred, support = {}, {}
    for k in diff:
        rows = [[val[k][f"{r}{cc}"] if f"{r}{cc}" in CELLS else None for cc in (1, 2, 3)] for r in (1, 2, 3)]
        cand = sorted({val[k][L] for L in letters})
        ps = list(m.pool.map(lambda v: m.support_of(k, rows, v), cand))
        pred[k] = cand[max(range(len(cand)), key=lambda i: ps[i])]; support[k] = dict(zip(cand, [round(p, 3) for p in ps]))
    if diff:
        pick = m.select(pred, val, letters)
        if pick not in letters:
            pick = letters[0]
        tied = [L for L in letters if all(val[k][L] == val[k][pick] for k in diff)]
    else:
        pick, tied = None, list(letters)
    ans = m.duel_pick(e["problem_id"], tied) if len(tied) > 1 else pick
    return {"problem_id": e["problem_id"], "vcog_id": e.get("vcog_id"), "gold": re.search(r"<answer>(\w)", e["solution"]).group(1), "route": route,
            "answer": ans, "selector": pick, "tied": tied, "pred": pred, "support": support, "desc": {n: desc[n][0] for n in names}, "table": val, "raw": raw,
            "all_match": [L for L in letters if diff and all(val[k][L] == pred[k] for k in diff)],
            "n_match": {L: sum(val[k][L] == pred[k] for k in diff) for L in letters}}


if __name__ == "__main__":
    bench, v3dir, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    server = sys.argv[4] if len(sys.argv) > 4 else "v2h100"
    bench = bench if os.path.isabs(bench) else os.path.join(V, bench)
    m.v3dir = v3dir if os.path.isabs(v3dir) else os.path.join(V, v3dir)
    m.root = os.path.dirname(bench)
    m.c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
                 "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v5r')
    m.pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "48")))
    print(f"PERC={PERC} LADDER={LADDER} BOOK={BOOK} VERIFIER={m.VERIFIER}" + (f" rings {RINGS_U[LADDER]} greys {GREYS_U[LADDER]}" if PERC == "uniform" else ""), flush=True)
    es = [json.loads(l) for l in open(bench)]
    if os.environ.get("LIMIT"):
        es = es[:int(os.environ["LIMIT"])]
    done = {json.loads(l)["problem_id"] for l in open(outp)} if os.path.exists(outp) else set()
    todo = [e for e in es if e["problem_id"] not in done]
    print(len(es), "items,", len(todo), "to run", flush=True)
    fh = open(outp, "a")
    with ThreadPoolExecutor(int(os.environ.get("QWORKERS", "6"))) as qp:
        for i, r in enumerate(qp.map(solve, todo), 1):
            if r is not None:
                fh.write(json.dumps(r) + "\n"); fh.flush()
            if i % 10 == 0 or i == len(todo):
                print(f"[{i}/{len(todo)}] {m.c.stats}", flush=True)
    fh.close()
    m.report(outp, m.v3dir)
