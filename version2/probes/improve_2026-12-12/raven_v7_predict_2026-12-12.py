"""FROZEN 2026-12-12 16:10, before any run on raven140 or raven_devC. "Predict-then-match" variant of the RAVEN pipeline.

Everything up to the attribute table is the frozen v5b / v6 code, imported unchanged (Describer, route, sub-panels, Reader,
size / shade reading with calibrated or uniform references or by pairs). Only the reasoning stage differs:

  v5b (reported system)   for every column in which the options differ, each candidate value is put into row 3 and a
                          Verifier returns P(yes) that all rows follow one rule (plus Calculator + arithmetic Verifiers
                          for size / shade); the best-supported value is the prediction.
  v7  (this script)       for every such column a Predictor is shown the eight known values with "?" in the empty cell
                          and WRITES the missing value itself (design R2 of step2a_reasoning.py, same wording, the
                          attribute description and rule list of the v5b Verifier). No candidate values are shown, no
                          probabilities are read, no Calculator.
  Then, as in v5b: the Selector picks the option that matches the predicted values; options with identical table rows
  (and every puzzle on the "judge" route) go to the frozen v3 Judge.

    python raven_v7_predict_2026-12-12.py <bench.jsonl> <v3 run dir> <out.jsonl> [server]      env PERC=calibrated|uniform|pairs, ONLY=<route>, LIMIT=n
"""
import json, os, re, sys, threading
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V); sys.path.insert(0, V + '/probes/improve_2026-12-11'); sys.path.insert(0, HERE)
from agentic import data as D
from agentic.llm import Client
m = import_module("raven_v5b_frozen_2026-12-11")
v6 = import_module("raven_v6_frozen_2026-12-12")

PERC = os.environ.get("PERC", "calibrated")
CELLS, LET = m.CELLS, m.LET


def predict(col, rows):
    """Predictor: one column, the missing value written by the model."""
    t = (f"In a 3x3 puzzle, {m.what(col)} follows one rule along every row, the same rule in all three rows ({m.RULES})."
         + (m.SIDES if col.endswith("type") else "") + "\n"
         + "".join(f"Row {i+1}: " + ", ".join(x if x is not None else "?" for x in r) + "\n" for i, r in enumerate(rows))
         + "What is the missing value (?). Answer with ONLY the value.")
    return m.c.chat([("text", t)], max_tokens=6, temperature=0.0)["text"].strip().strip(".").lower()


def table(lay, imgs, names):
    if PERC == "calibrated":
        return m.table(lay, imgs, names)
    return (v6.table_uniform if PERC == "uniform" else v6.table_pairs)(lay, imgs, names)[0]


def solve(e):
    letters = LET[:len(e["options"])]
    cells = D.grid_cells(os.path.join(m.root, e["path"][0]))
    imgs = dict(zip(CELLS, cells[:8])); imgs.update({L: D._open(os.path.join(m.root, o)) for L, o in zip(letters, e["options"])})
    names = CELLS + letters
    desc = dict(zip(names, m.pool.map(lambda n: m.describe(imgs[n]), names)))
    route = m.route_of(desc)
    if os.environ.get("ONLY") and os.environ["ONLY"] != route:
        return None
    val = table(route, imgs, names) if route != "judge" else {}
    diff = [k for k in val if len({val[k][L] for L in letters}) > 1]
    pred = {}
    for k in diff:
        rows = [[val[k][f"{r}{cc}"] if f"{r}{cc}" in CELLS else None for cc in (1, 2, 3)] for r in (1, 2, 3)]
        pred[k] = predict(k, rows)
    if diff:
        pick = m.select(pred, val, letters)
        if pick not in letters:
            pick = letters[0]
        tied = [L for L in letters if all(val[k][L] == val[k][pick] for k in diff)]
    else:
        pick, tied = None, list(letters)
    ans = m.duel_pick(e["problem_id"], tied) if len(tied) > 1 else pick
    return {"problem_id": e["problem_id"], "vcog_id": e.get("vcog_id"), "gold": re.search(r"<answer>(\w)", e["solution"]).group(1), "route": route,
            "answer": ans, "selector": pick, "tied": tied, "pred": pred, "table": val,
            "pred_in_options": {k: pred[k] in {val[k][L] for L in letters} for k in diff},
            "all_match": [L for L in letters if diff and all(val[k][L] == pred[k] for k in diff)]}


if __name__ == "__main__":
    bench, v3dir, outp = sys.argv[1], sys.argv[2], sys.argv[3]
    server = sys.argv[4] if len(sys.argv) > 4 else "v2h100"
    bench = bench if os.path.isabs(bench) else os.path.join(V, bench)
    m.v3dir = v3dir if os.path.isabs(v3dir) else os.path.join(V, v3dir)
    m.root = os.path.dirname(bench)
    m.c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
                 "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v5r')
    m.pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "48")))
    print(f"PERC={PERC} reasoning=predict-then-match", flush=True)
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
    res = [json.loads(l) for l in open(outp)]
    for g in ("all", "covered", "judge"):
        rs = [r for r in res if g == "all" or (r["route"] == "judge") == (g == "judge")]
        if rs:
            n = len(rs); cols = [x for r in rs for x in r["pred_in_options"].values()]
            print(f"{g}: n={n}  predict-then-match {100 * sum(r['answer'] == r['gold'] for r in rs) / n:.1f}%  | tied puzzles {sum(len(r['tied']) > 1 for r in rs)}"
                  + (f" | predicted value is one of the option values in {100 * sum(cols) / len(cols):.0f}% of {len(cols)} columns" if cols else ""), flush=True)
