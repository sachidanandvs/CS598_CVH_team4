"""Plan v4, step 1 (development items only): does the v3 matrix Judge get better when it is given the
Comparer's lines (how each panel differs from an earlier panel, in a fixed vocabulary)?

  condition b  rows + two versions of row 3 as images, plus the Comparer lines
  condition c  the Comparer lines only (no images): can the model reason from the comparisons alone?
The baseline (condition a) is the frozen v3 duel, run separately with run.py on the same items.

    python step1_facts_duel.py benches/vcog/raven_devA.jsonl out/step1_devA.jsonl [server]
"""
import json, os, re, sys, threading
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client
from agentic.protocol import gt_letter, option_letters
from agentic.v3 import up, p_first, ASK
bench, outp = sys.argv[1], sys.argv[2]
server = sys.argv[3] if len(sys.argv) > 3 else "v2h100"
bench = bench if os.path.isabs(bench) else os.path.join(V, bench)
root = os.path.dirname(bench)
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v4_step1')
pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "48")))
FIELDS = [("count", ("more", "fewer", "same")), ("type", ("same", "different")), ("size", ("larger", "smaller", "same", "mixed")),
          ("shade", ("darker", "lighter", "same", "mixed")), ("position", ("same", "different"))]
CMP = ("\nCompare the shapes in panel 2 with the shapes in panel 1. Answer with exactly five lines:\n"
       "count: more | fewer | same\ntype: same | different\nsize: larger | smaller | same | mixed\n"
       "shade: darker | lighter | same | mixed\nposition: same | different")

def compare(a, b, cell):
    """Comparer: how panel b differs from panel a -> one normalised line."""
    img = up(D.strip([a, b], cell))
    t = c.chat([("text", "Two panels side by side: panel 1 (left) and panel 2 (right).\n"), ("image", img), ("text", CMP)],
               max_tokens=40, temperature=0.0)["text"].lower()
    out = []
    for k, vals in FIELDS:
        m = re.search(rf"{k}\s*:\s*([a-z]+)", t)
        out.append(f"{k} {m.group(1) if m and m.group(1) in vals else 'unclear'}")
    return "; ".join(out)

def solve(e):
    letters = option_letters(e)
    cells = D.grid_cells(os.path.join(root, e["path"][0])); cell = max(cells[0].size)
    opts = [D._open(os.path.join(root, o)) for o in e["options"]]
    jobs = {}
    for r in (0, 1):
        x = cells[3 * r:3 * r + 3]
        jobs[f"r{r+1}:2v1"] = (x[0], x[1]); jobs[f"r{r+1}:3v2"] = (x[1], x[2]); jobs[f"r{r+1}:3v1"] = (x[0], x[2])
    jobs["r3:2v1"] = (cells[6], cells[7])
    for L, o in zip(letters, opts):
        jobs[f"{L}:v2"] = (cells[7], o); jobs[f"{L}:v1"] = (cells[6], o)
    keys = list(jobs)
    facts = dict(zip(keys, pool.map(lambda k: compare(*jobs[k], cell), keys)))
    r1 = up(D.strip(cells[0:3], cell)); r2 = up(D.strip(cells[3:6], cell))
    ver = {L: up(D.strip(cells[6:8] + [o], cell)) for L, o in zip(letters, opts)}
    def lines(a, b):
        s = "Comparisons made by an observer who looked at pairs of panels (each says how the later panel differs from the earlier one):\n"
        for r in (1, 2):
            s += (f"Row {r}: panel 2 vs panel 1: {facts[f'r{r}:2v1']}. Panel 3 vs panel 2: {facts[f'r{r}:3v2']}. "
                  f"Panel 3 vs panel 1: {facts[f'r{r}:3v1']}.\n")
        s += f"Row 3: panel 2 vs panel 1: {facts['r3:2v1']}.\n"
        for i, L in ((1, a), (2, b)):
            s += f"Version {i}: last panel vs panel 2: {facts[f'{L}:v2']}. Last panel vs panel 1: {facts[f'{L}:v1']}.\n"
        return s
    def judge(a, b, images):
        if images:
            parts = [("text", "A 3x3 visual puzzle. Rows 1 and 2 follow the same rules from left to right.\nRow 1:"), ("image", r1),
                     ("text", "\nRow 2:"), ("image", r2),
                     ("text", "\n\nTwo versions of row 3 follow; they differ only in the last panel. Exactly one version follows the same rules as rows 1 and 2.\nVersion 1:"), ("image", ver[a]),
                     ("text", "\nVersion 2:"), ("image", ver[b]),
                     ("text", "\n\n" + lines(a, b) + "Use these comparisons together with the images: the last step of row 3 must behave like the last step of rows 1 and 2.\n"
                              "Which version of row 3 follows the same rules as rows 1 and 2?" + ASK)]
        else:
            parts = [("text", "A 3x3 visual puzzle (images not shown). Rows 1 and 2 follow the same rules from left to right. "
                              "Two versions of row 3 differ only in the last panel; exactly one follows the same rules as rows 1 and 2.\n\n"
                              + lines(a, b) + "The last step of row 3 must behave like the last step of rows 1 and 2.\n"
                              "Which version of row 3 follows the same rules as rows 1 and 2?" + ASK)]
        return p_first(c.chat(parts, max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])
    pairs = [(a, b) for a in letters for b in letters if a != b]
    pb = dict(zip([f"{a}>{b}" for a, b in pairs], pool.map(lambda ab: judge(*ab, True), pairs)))
    pc = dict(zip([f"{a}>{b}" for a, b in pairs], pool.map(lambda ab: judge(*ab, False), pairs)))
    return {"problem_id": e["problem_id"], "vcog_id": e["vcog_id"], "gt": gt_letter(e), "facts": facts, "duel_b": pb, "duel_c": pc}

es = [json.loads(l) for l in open(bench)]
done = set()
if os.path.exists(outp):
    done = {json.loads(l)["problem_id"] for l in open(outp)}
todo = [e for e in es if e["problem_id"] not in done]
print(len(es), "items,", len(todo), "to run", flush=True)
lock = threading.Lock(); fh = open(outp, "a")
with ThreadPoolExecutor(int(os.environ.get("QWORKERS", "6"))) as qp:
    for i, r in enumerate(qp.map(solve, todo), 1):
        with lock:
            fh.write(json.dumps(r) + "\n"); fh.flush()
        if i % 10 == 0 or i == len(todo): print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
print("done", flush=True)
