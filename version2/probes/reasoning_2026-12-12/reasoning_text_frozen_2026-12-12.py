"""FROZEN 2026-12-12 13:46, before any test puzzle (puzzles 20-169 of each layout) was run. Development (puzzles 0-19 per layout):
original answer sets, 140 puzzles: A0 68.6, A 67.1, Acot 10.0 at 700 tokens / 26.4 at 2500 (103 of 140 unfinished), D 64.3, C0 79.3, C 54.3, B 92.9;
balanced answer sets, 126 puzzles: A0 13.5, A 19.0, Acot 27.0, D 30.2, C0 88.1, C 69.0, B 99.2. No prompt was changed after the first development run;
added after it: the balanced answer sets and the larger chain-of-thought budget.

Reasoning on TRUE attribute tables, text only (no images, no perception): how much structure does the model need?

Puzzles: the public RAVEN release with generator metadata (raven_meta.py), all seven layouts. Every panel is written
out from the generator's own attribute values, so perception is perfect by construction and nothing here is tuned to
a rendering. All conditions see the same text and answer the same 8-way multiple choice.

  A     one call:      whole puzzle + the 8 options -> the letter
  A0    one call:      the 8 options only, puzzle rows removed (how much the answer set alone gives)
  Acot  one call:      whole puzzle + options, free step-by-step reasoning, then "Answer: X"
  D     model's own decomposition (the proposal's design in text form): a Proposer writes one rule per attribute in
        its own words; a Predictor in a fresh context reads the puzzle and those rules and describes the missing panel;
        a Selector matches the description to an option
  C0    structure given, no rule list: for every column in which the options differ, each candidate value is put into
        row 3 and a Verifier says whether all three rows follow one common rule
  C     structure given, rule found by the model: a Rule-writer sees rows 1-2 of a column and states the rule in one
        sentence; a Checker says, per candidate value, whether row 3 follows that sentence
  B     structure and rule families given (the reasoning stage of our system): the Verifier's prompt lists the rule
        families; numeric columns also get the two arithmetic Verifiers with a Calculator (no code mark)
  For C0, C, B the option is chosen by the fixed tally: sum over checked columns of log support of the option's own
  values (floor 0.001); a Selector call on the best values is recorded as well.

  Answer sets (env ANS):
    original  the release's own 8 options. RAVEN's distractors each change one attribute of the answer, so the answer is
              the most typical option and can be found without the puzzle (condition A0 measures this).
    balanced  options rebuilt in the style of I-RAVEN's attribute bisection tree: three rule-governed attributes of the
              answer each get one wrong value, and the 8 options are all combinations, shuffled. Every value appears in
              exactly half of the options, so the answer set alone carries no information. (Two attributes when only two
              are available: one with a single wrong value, one with three. Puzzles with fewer are skipped.) Only type,
              size and shade are varied, so number and position rules are not tested by this answer set.

    python reasoning_text.py dev|test out/<name>.jsonl [server]     env CONDS=A,A0,Acot,D,C0,C,B  NPER=<puzzles per layout>  ANS=original|balanced
  dev = puzzles 0-19 of each layout's test file (prompt development); test = the next NPER (default 150).
"""
import json, math, os, re, sys, collections
from concurrent.futures import ThreadPoolExecutor
C = os.environ["CS598_ROOT"]; V = C + "/version2"
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, V); sys.path.insert(0, HERE)
from agentic.llm import Client, letter_dist, yes_from_logprobs
import raven_meta as R

LET = list("ABCDEFGH")
NAME = {"Grid": "", "Left": "left", "Right": "right", "Up": "top", "Down": "bottom", "Out": "outer", "In": "inner"}
RULES = ("constant in a row; goes up or down from left to right by a fixed step; the same three values in every row in some order; "
         "or the third value is the sum or the difference of the first two")
RULES_POS = ("the same positions across a row; the positions shift by a fixed number of places from left to right; the same three sets of "
             "positions in every row in some order; or the third set is the first two sets combined, or the first with the second removed")
SIDES = " For shape types, 'goes up' means more sides: triangle, square, pentagon, hexagon, circle."
INTRO = ("A 3x3 puzzle. Each panel is described by its attributes. Size and shade are levels (a larger number is larger / darker); positions are "
         "numbered places inside the panel. Each attribute follows its own rule along every row, the same rule in all three rows (for example: "
         "constant in a row; goes up or down by a fixed step; the same three values in every row in some order; the third value is the sum or "
         "difference of the first two).\n")
ARITH = {"sum": ("plus", "the first value plus the second value"), "difference": ("minus", "the first value minus the second value")}


# ------------------------------------------------------------------ the true table, as text
def uni(vals, f=str):
    vals = [f(v) for v in vals]
    return vals[0] if len(set(vals)) == 1 else "+".join(sorted(vals))


def table(p):
    """-> ({column: [16 values as text]}, [column names]); columns per component: number, positions (multi-place components only), type, size, shade."""
    cols = collections.OrderedDict()
    for ci, comp in enumerate(p["components"]):
        pre = (NAME[comp] + " ") if NAME[comp] else ""
        multi = any(len(pan[ci]) != 1 for pan in p["panels"]) or len({pan[ci][0]["slot"] for pan in p["panels"]}) > 1
        if multi:
            cols[pre + "number"] = [str(len(pan[ci])) for pan in p["panels"]]
            cols[pre + "positions"] = [",".join(str(e["slot"]) for e in pan[ci]) for pan in p["panels"]]
        cols[pre + "type"] = [uni([e["type"] for e in pan[ci]], R.TYPE.get) for pan in p["panels"]]
        cols[pre + "size"] = [uni([e["size"] + 1 for e in pan[ci]]) for pan in p["panels"]]
        cols[pre + "shade"] = [uni([e["color"] for e in pan[ci]]) for pan in p["panels"]]
    return cols


DOMAIN = {"type": list(R.TYPE.values()), "size": [str(i) for i in range(1, 7)], "shade": [str(i) for i in range(10)]}


def rebalance(cols, gold, seed):
    """-> (cols with rebuilt options, new gold letter) or None. See the docstring (ANS=balanced)."""
    import itertools, random
    rng = random.Random(seed); gi = 8 + LET.index(gold)
    elig = [k for k, v in cols.items() if k.rsplit(" ", 1)[-1] in DOMAIN and all("+" not in x for x in v[:8] + [v[gi]])]
    if len(elig) < 2:
        return None
    pick = rng.sample(elig, 3) if len(elig) >= 3 else elig
    alts = []
    for j, k in enumerate(pick):
        pool_ = [x for x in DOMAIN[k.rsplit(" ", 1)[-1]] if x != cols[k][gi]]
        alts.append([cols[k][gi]] + rng.sample(pool_, 1 if (len(pick) == 3 or j == 0) else 3))
    combos = list(itertools.product(*alts)); assert len(combos) == 8
    order = list(range(8)); rng.shuffle(order)
    new = collections.OrderedDict((k, v[:8] + [v[gi]] * 8) for k, v in cols.items())
    for pos, ci in enumerate(order):
        for k, val in zip(pick, combos[ci]):
            new[k][8 + pos] = val
    return new, LET[order.index(0)]


def show(cols, i):
    by = collections.OrderedDict()
    for k, v in cols.items():
        comp, att = (k.rsplit(" ", 1) if " " in k else ("", k))
        by.setdefault(comp, []).append(f"{att} {v[i]}")
    return "; ".join((f"{comp}: " if comp else "") + ", ".join(a) for comp, a in by.items())


def rows_text(cols, last="?"):
    return "".join(f"Row {r+1}: " + " | ".join(show(cols, 3 * r + cc) if 3 * r + cc < 8 else last for cc in range(3)) + "\n" for r in range(3))


def options_text(cols):
    return "".join(f"{L}: {show(cols, 8 + i)}\n" for i, L in enumerate(LET))


def what(col):
    comp, att = (col.rsplit(" ", 1) if " " in col else ("", col))
    who = f"the {comp} part of each panel" if comp else "each panel"
    return {"type": f"the shape type in {who}", "size": f"the size level of the shapes in {who} (a number; larger = larger)",
            "shade": f"the shade level of the shapes in {who} (a number; larger = darker)", "number": f"the number of shapes in {who}",
            "positions": f"the numbered places occupied by shapes in {who}"}[att]


# ------------------------------------------------------------------ one-call conditions
def letter(text, max_tokens=2):
    o = c.chat([("text", text)], max_tokens=max_tokens, temperature=0.0, top_logprobs=20)
    d = letter_dist(o["logprobs"], LET) or {}
    return max(d, key=d.get) if d else o["text"].strip()[:1]


def cond_A(cols):
    return letter(INTRO + rows_text(cols) + "\nOptions for the missing panel:\n" + options_text(cols) + "\nWhich option is the missing panel? Answer with ONLY the letter.")


def cond_A0(cols):
    return letter("The eight candidate answers for the missing panel of a 3x3 puzzle are listed below. The puzzle itself is not shown.\n"
                  + options_text(cols) + "\nWhich option is most likely the correct one? Answer with ONLY the letter.")


def cond_Acot(cols):
    t = (INTRO + rows_text(cols) + "\nOptions for the missing panel:\n" + options_text(cols)
         + "\nWork through the attributes one at a time, briefly, then finish with a last line of the form 'Answer: <letter>'.")
    out = c.chat([("text", t)], max_tokens=COT_TOKENS, temperature=0.0)["text"]
    m = re.findall(r"Answer:\s*\**\(?([A-H])\b", out)
    return (m[-1] if m else None), out


def select_desc(desc, cols):
    return letter("The missing panel of a puzzle is described as:\n" + desc.strip() + "\nOptions:\n" + options_text(cols) + "Which option matches the description best? Answer with ONLY the letter.")


def cond_D(cols):
    rules = c.chat([("text", INTRO + rows_text(cols) + "\nFor each attribute, state in one short line the rule it follows along the rows. Do not give the missing panel.")],
                   max_tokens=350, temperature=0.0)["text"].strip()
    desc = c.chat([("text", "A 3x3 puzzle. Each panel is described by its attributes.\n" + rows_text(cols) + "\nRules of the puzzle, as stated by an analyst:\n" + rules
                    + "\n\nUsing these rules, describe the missing panel (?) in the same format as the other panels. Answer with the description only.")],
                  max_tokens=120, temperature=0.0)["text"].strip().split("\n")[0]
    return select_desc(desc, cols), rules, desc


# ------------------------------------------------------------------ column-wise conditions
def col_rows(v, cand):
    return [[v[3 * r + cc] if 3 * r + cc < 8 else cand for cc in range(3)] for r in range(3)]


def yes(text):
    return yes_from_logprobs(c.chat([("text", text)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def ver_general(col, rows, listed):
    rl = (f" ({RULES_POS})" if col.endswith("positions") else f" ({RULES})" + (SIDES if col.endswith("type") else "")) if listed else ""
    return yes(f"A 3x3 puzzle. The values below are {what(col)}. One rule must hold along every row, the same rule in all three rows{rl}.\n"
               + "".join(f"Row {i+1}: " + " | ".join(r) + "\n" for i, r in enumerate(rows)) + "Do all three rows follow one common rule? Answer yes or no.")


def calculate(a, b, op):
    t = c.chat([("text", f"What is {a} {ARITH[op][0]} {b}? Answer with the number only.")], max_tokens=4, temperature=0.0)["text"]
    m = re.search(r"-?\d+", t.replace("−", "-"))
    return m.group(0) if m else "?"


def ver_arith(rows, op):
    calc = [calculate(r[0], r[1], op) for r in rows]
    return yes("A rule is being checked on each row of a 3x3 table of numbers.\n" + f"Rule: the third value of a row equals {ARITH[op][1]}.\n"
               + "".join(f"Row {i+1}: {', '.join(r)} | first {ARITH[op][0]} second = {calc[i]} | third value = {r[2]}\n" for i, r in enumerate(rows))
               + "The rule holds in a row when the calculated number is the same as the third value. Does the rule hold in all three rows? Answer yes or no.")


def write_rule(col, v):
    rows = col_rows(v, "?")[:2]
    return c.chat([("text", f"A 3x3 puzzle. The values below are {what(col)}.\n" + "".join(f"Row {i+1}: " + " | ".join(r) + "\n" for i, r in enumerate(rows))
                    + "Both rows follow the same rule. State that rule in one short sentence.")], max_tokens=60, temperature=0.0)["text"].strip().split("\n")[0]


def check_rule(col, rows, rule):
    return yes(f"A rule about {what(col)} along the rows of a 3x3 puzzle:\n\"{rule}\"\n" + "".join(f"Row {i+1}: " + " | ".join(r) + "\n" for i, r in enumerate(rows))
               + "Does row 3 follow the same rule as rows 1 and 2? Answer yes or no.")


def numeric(vals):
    return all(re.fullmatch(r"\d+", x) for x in vals)


def columnwise(cols, mode):
    """-> (answer by tally, answer by Selector, {col: {candidate: support}}, extra)"""
    support, extra = {}, {}
    diff = [k for k, v in cols.items() if len(set(v[8:])) > 1]
    for k in diff:
        v = cols[k]; cand = sorted(set(v[8:]))
        if mode == "C":
            rule = write_rule(k, v); extra[k] = rule
            ps = list(pool.map(lambda x: check_rule(k, col_rows(v, x), rule), cand))
        elif mode == "C0":
            ps = list(pool.map(lambda x: ver_general(k, col_rows(v, x), False), cand))
        else:
            def sup(x):
                rows = col_rows(v, x); g = ver_general(k, rows, True)
                if not k.endswith(("type", "positions")) and numeric(v[:8] + [x]):
                    return max(g, ver_arith(rows, "sum"), ver_arith(rows, "difference")), g
                return g, g
            both = list(pool.map(sup, cand)); ps = [b[0] for b in both]; extra[k] = dict(zip(cand, [round(b[1], 3) for b in both]))
        support[k] = dict(zip(cand, [round(p, 4) for p in ps]))
    if not diff:
        return None, None, support, extra
    score = {L: sum(math.log(max(support[k][cols[k][8 + i]], 1e-3)) for k in diff) for i, L in enumerate(LET)}
    tally = max(LET, key=lambda L: score[L])
    pred = {k: max(support[k], key=support[k].get) for k in diff}
    sel = letter("The missing panel must have:\n" + "".join(f"- {k}: {pred[k]}\n" for k in diff) + "Options:\n"
                 + "".join(f"{L}: " + "; ".join(f"{k}: {cols[k][8 + i]}" for k in diff) + "\n" for i, L in enumerate(LET)) + "Which option matches best? Answer with ONLY the letter.")
    return tally, sel, support, extra


def solve(p):
    cols = table(p); gold = p["gold"]
    if ANS == "balanced":
        rb = rebalance(cols, gold, p["id"])
        if rb is None:
            return {"id": p["id"], "config": p["config"], "skipped": True}
        cols, gold = rb
    rec = {"id": p["id"], "config": p["config"], "gold": gold, "rules": p["rules"], "ans": {}}
    if "A" in CONDS: rec["ans"]["A"] = cond_A(cols)
    if "A0" in CONDS: rec["ans"]["A0"] = cond_A0(cols)
    if "Acot" in CONDS:
        rec["ans"]["Acot"], rec["cot"] = cond_Acot(cols)
    if "D" in CONDS:
        rec["ans"]["D"], rec["D_rules"], rec["D_desc"] = cond_D(cols)
    for mode in ("C0", "C", "B"):
        if mode in CONDS:
            t, s, sup, extra = columnwise(cols, mode)
            rec["ans"][mode] = t; rec["ans"][mode + "_selector"] = s; rec[mode + "_support"] = sup; rec[mode + "_extra"] = extra
            if mode == "B":           # free ablation: the general Verifier with the rule list, without the arithmetic Verifiers
                diff = list(sup)
                if diff:
                    sc = {L: sum(math.log(max(extra[k][cols[k][8 + i]], 1e-3)) for k in diff) for i, L in enumerate(LET)}
                    rec["ans"]["B_noarith"] = max(LET, key=lambda L: sc[L])
    rec["gold_row"] = {k: v[8 + LET.index(gold)] for k, v in cols.items()}
    return rec


def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f"{f} / {k}, p = {(min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t) if t else 1.0):.2g}"


def report(outp):
    res = [json.loads(l) for l in open(outp)]
    print("skipped (too few attributes for a balanced answer set):", sum(bool(r.get("skipped")) for r in res))
    res = [r for r in res if not r.get("skipped")]
    conds = [k for k in ("A0", "A", "Acot", "D", "C0", "C", "B_noarith", "B", "C0_selector", "C_selector", "B_selector") if any(k in r["ans"] for r in res)]
    print(f"#### {outp}: {len(res)} puzzles (chance 12.5)")
    print("| layout | n | " + " | ".join(conds) + " |\n|---|---|" + "---|" * len(conds))
    for g in R.CONFIGS + ["all"]:
        rs = [r for r in res if g == "all" or r["config"] == g]
        if rs:
            print(f"| {g} | {len(rs)} | " + " | ".join(f"{100*sum(r['ans'].get(k) == r['gold'] for r in rs)/len(rs):.1f}" for k in conds) + " |")
    ok = lambda k: [r["ans"].get(k) == r["gold"] for r in res]
    for a, b in (("B", "A"), ("B", "Acot"), ("B", "D"), ("B", "C"), ("B", "C0"), ("C", "A"), ("C0", "A"), ("D", "A"), ("Acot", "A"), ("A", "A0"), ("B", "B_noarith")):
        if a in conds and b in conds:
            print(f"  {a} vs {b} (fixes / breaks): {mcn(ok(a), ok(b))}")
    # per column: is the best-supported value the gold option's value, by the generator's rule for that column
    S = collections.Counter()
    for r in res:
        for mode in ("C0", "C", "B"):
            for k, sup in r.get(mode + "_support", {}).items():
                comp, att = (k.rsplit(" ", 1) if " " in k else ("", k))
                grp = r["rules"][0] if not comp else r["rules"][[i for i, n in enumerate(_comp_names(r)) if NAME[n] == comp][0]]
                key = {"type": "Type", "size": "Size", "shade": "Color"}.get(att)
                rule = grp.get(key) if key else (grp.get("Number") if att == "number" else grp.get("Position")) or grp.get("Number/Position") or "free"
                S[mode, rule, "n"] += 1; S[mode, rule, "ok"] += max(sup, key=sup.get) == r["gold_row"][k]
    for mode in ("C0", "C", "B"):
        rules = sorted({k[1] for k in S if k[0] == mode})
        if rules:
            print(f"  {mode}: best-supported value = gold value, by rule of the column: " + ", ".join(f"{x} {100*S[mode,x,'ok']/S[mode,x,'n']:.0f}% (n={S[mode,x,'n']})" for x in rules))


def _comp_names(r):
    return {"center_single": ["Grid"], "distribute_four": ["Grid"], "distribute_nine": ["Grid"], "left_center_single_right_center_single": ["Left", "Right"],
            "up_center_single_down_center_single": ["Up", "Down"], "in_center_single_out_center_single": ["Out", "In"], "in_distribute_four_out_center_single": ["Out", "In"]}[r["config"]]


if __name__ == "__main__":
    subset, outp = sys.argv[1], sys.argv[2]
    if subset == "report":
        report(outp); sys.exit()
    server = sys.argv[3] if len(sys.argv) > 3 else "h100a"
    CONDS = os.environ.get("CONDS", "A,A0,Acot,D,C0,C,B").split(",")
    nper = int(os.environ.get("NPER", "150")); ANS = os.environ.get("ANS", "original"); COT_TOKENS = int(os.environ.get("COT_TOKENS", "2500"))
    c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
               "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='reason')
    pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "48")))
    ps = [p for cfg in R.CONFIGS for p in (R.load(cfg, 20, 0) if subset == "dev" else R.load(cfg, nper, 20))]
    done = {json.loads(l)["id"] for l in open(outp)} if os.path.exists(outp) else set()
    todo = [p for p in ps if p["id"] not in done]
    print(f"{subset}: {len(ps)} puzzles, {len(todo)} to run; conditions {CONDS}; answer sets {ANS}; cot tokens {COT_TOKENS}", flush=True)
    with open(outp, "a") as fh, ThreadPoolExecutor(int(os.environ.get("QWORKERS", "8"))) as qp:
        for i, r in enumerate(qp.map(solve, todo), 1):
            fh.write(json.dumps(r) + "\n"); fh.flush()
            if i % 50 == 0 or i == len(todo):
                print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
    report(outp)
