"""FROZEN 2026-12-12 13:57, before any test puzzle was run with this condition. Defaults NAMER=puzzle, EXTRACT=panel.
Development (puzzles 0-19 per layout; balanced 126 puzzles / original 140): whole column per call 82.5 / 71.4; names and values from
one panel 78.6 / 63.6; names from the puzzle, values one panel per call (frozen) 91.3 / 82.9.

Condition E of the text-only reasoning study: the model finds the structure itself.

Nothing about attributes or rules is supplied. The only thing imposed is the generic procedure "one attribute at a
time, one candidate value at a time":
  1. Attribute-namer   reads the puzzle rows and lists the attributes that describe the panels (its own list).
  2. Extractor         for each attribute it named and each of the 16 panels: one call reads that one panel's description
                       and gives the attribute's value. Code collects the answers into a table (the model's own table).
                       (EXTRACT=bulk is the first version, a whole column per call; it miscopied about a quarter of the
                       columns on development puzzles.)
  3. Verifier          for every column in which the extracted option values differ: each candidate value is put into
                       row 3 and the model says whether all three rows follow one common rule. NO rule list. The prompt
                       names the column only by the model's own attribute name.
     For columns whose values are all whole numbers, two more Verifiers check "third = first + second" and
     "third = first - second" with the Calculator (no code mark), as in condition B. This is generic: it applies to any
     numeric column. E_noarith is the same without them.
  4. The option is chosen by the fixed tally of log supports over the checked columns.

Same puzzles, same answer sets and same text as reasoning_text_frozen_2026-12-12.py (imported for the puzzle text).
    python reasoning_text_E.py dev|test out/<name>.jsonl [server]      env ANS=original|balanced  NPER
"""
import json, math, os, re, sys, collections
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
C = os.environ["CS598_ROOT"]; V = C + "/version2"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V); sys.path.insert(0, HERE)
from agentic.llm import Client, yes_from_logprobs
import raven_meta as R
T = import_module("reasoning_text_frozen_2026-12-12")
LET = T.LET


NAMER = os.environ.get("NAMER", "puzzle")          # puzzle (the Attribute-namer sees the puzzle rows) | panel (it sees one panel: it then mixes names and values)
EXTRACT = os.environ.get("EXTRACT", "panel")      # panel (one panel per call; chosen on development puzzles) | bulk (first version: a whole column per call)


def name_attributes(cols):
    if EXTRACT == "bulk" or NAMER == "puzzle":
        text = "Below is a 3x3 puzzle; the last panel is missing.\n" + T.rows_text(cols) + "\nList the attributes by which the panels are described"
    else:
        text = "One panel of a puzzle is described as:\n" + T.show(cols, 0) + "\nList the attributes by which the panel is described"
    out = c.chat([("text", text + ", one per line, using the exact words that appear in the description (if a panel has named parts, write the part and the "
                   "attribute together, for example 'left size'). Answer with the list only.")], max_tokens=120, temperature=0.0)["text"]
    names = []
    for line in out.split("\n"):
        n = re.sub(r"^[\s\-\*\d\.\)]+", "", line).strip().strip(".:").lower()
        if n and n not in names and len(n) < 40:
            names.append(n)
    return names[:14]


def extract_bulk(cols, attr):
    g = c.chat([("text", "A 3x3 puzzle; the last panel is missing.\n" + T.rows_text(cols) + f"\nCopy the value of the attribute \"{attr}\" from every panel, in exactly this form:\n"
                 "Row 1: <value> | <value> | <value>\nRow 2: <value> | <value> | <value>\nRow 3: <value> | <value> | ?\nAnswer with the three lines only.")],
               max_tokens=120, temperature=0.0)["text"]
    o = c.chat([("text", "Eight panels, labelled A to H:\n" + T.options_text(cols) + f"\nCopy the value of the attribute \"{attr}\" from every panel, one line per panel, in exactly this form:\n"
                 "A: <value>\nB: <value>\n...\nH: <value>\nAnswer with the eight lines only.")], max_tokens=140, temperature=0.0)["text"]
    grid = {}
    for m in re.finditer(r"Row\s*(\d)\s*:\s*(.+)", g):
        grid[int(m.group(1))] = [x.strip().lower() for x in m.group(2).split("|")]
    opts = {m.group(1): m.group(2).strip().lower() for m in re.finditer(r"^\s*([A-H])\s*:\s*(.+)$", o, re.M)}
    ok = all(r in grid for r in (1, 2, 3)) and len(grid[1]) == 3 and len(grid[2]) == 3 and len(grid[3]) >= 2 and all(L in opts for L in LET)
    if not ok:
        return None
    return grid[1] + grid[2] + grid[3][:2], [opts[L] for L in LET]


def extract(cols, attr):
    """One panel per call: the model reads one panel's description and gives the value of one attribute."""
    if EXTRACT == "bulk":
        return extract_bulk(cols, attr)
    def one(i):
        t = c.chat([("text", "One panel of a puzzle is described as:\n" + T.show(cols, i) + f"\nWhat is the value of the attribute \"{attr}\"? Answer with the value only.")],
                   max_tokens=40, temperature=0.0)["text"]
        return t.strip().split("\n")[0].strip().strip(".").lower()
    v = list(pool2.map(one, range(16)))
    return v[:8], v[8:]


def yes(text):
    return yes_from_logprobs(c.chat([("text", text)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def verify(attr, rows):
    return yes(f"A 3x3 puzzle. The values below are the \"{attr}\" of each panel. One rule must hold along every row, the same rule in all three rows.\n"
               + "".join(f"Row {i+1}: " + " | ".join(r) + "\n" for i, r in enumerate(rows)) + "Do all three rows follow one common rule? Answer yes or no.")


def solve(p):
    cols = T.table(p); gold = p["gold"]
    if ANS == "balanced":
        rb = T.rebalance(cols, gold, p["id"])
        if rb is None:
            return {"id": p["id"], "config": p["config"], "skipped": True}
        cols, gold = rb
    names = name_attributes(cols)
    got = dict(zip(names, pool.map(lambda a: extract(cols, a), names)))
    mine = {a: v for a, v in got.items() if v}
    diff = [a for a, (g, o) in mine.items() if len(set(o)) > 1]
    sup, sup_g = {}, {}
    for a in diff:
        g, o = mine[a]; cand = sorted(set(o))
        def s(x):
            rows = [g[0:3], g[3:6], g[6:8] + [x]]; gen = verify(a, rows)
            if all(re.fullmatch(r"\d+", v) for v in g + [x]):
                return max(gen, T.ver_arith(rows, "sum"), T.ver_arith(rows, "difference")), gen
            return gen, gen
        both = list(pool.map(s, cand)); sup[a] = dict(zip(cand, [round(b[0], 4) for b in both])); sup_g[a] = dict(zip(cand, [round(b[1], 4) for b in both]))
    ans = {}
    for tag, sp in (("E", sup), ("E_noarith", sup_g)):
        if diff:
            sc = {L: sum(math.log(max(sp[a][mine[a][1][i]], 1e-3)) for a in diff) for i, L in enumerate(LET)}
            ans[tag] = max(LET, key=lambda L: sc[L])
        else:
            ans[tag] = None
    # how well the model's own table matches the true one (diagnostic; not used by the method)
    true = {k.lower(): v for k, v in cols.items()}
    exact = sum(1 for a, (g, o) in mine.items() if a in true and g == [x.lower() for x in true[a][:8]] and o == [x.lower() for x in true[a][8:]])
    return {"id": p["id"], "config": p["config"], "gold": gold, "rules": p["rules"], "ans": ans, "attributes": names, "n_true_columns": len(cols),
            "columns_extracted_exactly": exact, "unparsed": [a for a in names if not got[a]], "E_support": sup, "table": {a: list(v) for a, v in mine.items()}}


def report(outp):
    res = [json.loads(l) for l in open(outp)]
    print("skipped:", sum(bool(r.get("skipped")) for r in res)); res = [r for r in res if not r.get("skipped")]
    print(f"#### {outp}: {len(res)} puzzles")
    for g in R.CONFIGS + ["all"]:
        rs = [r for r in res if g == "all" or r["config"] == g]
        if rs:
            n = len(rs)
            print(f"| {g} | {n} | E {100*sum(r['ans']['E'] == r['gold'] for r in rs)/n:.1f} | E_noarith {100*sum(r['ans']['E_noarith'] == r['gold'] for r in rs)/n:.1f} | "
                  f"attributes named {sum(len(r['attributes']) for r in rs)/n:.1f} (true columns {sum(r['n_true_columns'] for r in rs)/n:.1f}); "
                  f"true columns copied exactly {100*sum(r['columns_extracted_exactly'] for r in rs)/sum(r['n_true_columns'] for r in rs):.1f}%; "
                  f"puzzles with every true column copied exactly {100*sum(r['columns_extracted_exactly'] == r['n_true_columns'] for r in rs)/n:.1f}%")


if __name__ == "__main__":
    subset, outp = sys.argv[1], sys.argv[2]
    if subset == "report":
        report(outp); sys.exit()
    server = sys.argv[3] if len(sys.argv) > 3 else "h100a"
    ANS = os.environ.get("ANS", "original"); nper = int(os.environ.get("NPER", "150"))
    c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
               "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='reason')
    T.c = c
    pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "48")))
    pool2 = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "48")))
    ps = [p for cfg in R.CONFIGS for p in (R.load(cfg, 20, 0) if subset == "dev" else R.load(cfg, nper, 20))]
    done = {json.loads(l)["id"] for l in open(outp)} if os.path.exists(outp) else set()
    todo = [p for p in ps if p["id"] not in done]
    print(f"{subset}: {len(ps)} puzzles, {len(todo)} to run; answer sets {ANS}", flush=True)
    with open(outp, "a") as fh, ThreadPoolExecutor(int(os.environ.get("QWORKERS", "8"))) as qp:
        for i, r in enumerate(qp.map(solve, todo), 1):
            fh.write(json.dumps(r) + "\n"); fh.flush()
            if i % 50 == 0 or i == len(todo):
                print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
    report(outp)
