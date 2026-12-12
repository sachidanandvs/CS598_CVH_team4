"""Combined report of the text-only reasoning study: conditions of reasoning_text (A0, A, Acot, D, C, C0, B) and of
reasoning_text_E (E) on the same puzzles, per answer-set type.
    python reasoning_report.py test|dev [balanced|original]"""
import json, math, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import raven_meta as R
subset = sys.argv[1]
SHORT = {"center_single": "one centred shape", "distribute_four": "2x2 grid", "distribute_nine": "3x3 grid", "left_center_single_right_center_single": "left + right",
         "up_center_single_down_center_single": "top + bottom", "in_center_single_out_center_single": "outer + inner", "in_distribute_four_out_center_single": "outer + inner 2x2 grid"}
ORDER = ["A0", "A", "Acot", "D", "C", "C0", "E_noarith", "E", "B_noarith", "B"]


def mcn(a, b):
    f = sum(x and not y for x, y in zip(a, b)); k = sum(y and not x for x, y in zip(a, b)); m = min(f, k); t = f + k
    return f"{f} / {k}, p = {(min(1.0, 2 * sum(math.comb(t, i) for i in range(m + 1)) / 2 ** t) if t else 1.0):.2g}"


for ans in (sys.argv[2:] or ["balanced", "original"]):
    f1 = f"{HERE}/out/{subset}_{ans}.jsonl"; f2 = f"{HERE}/out/{subset}E_{ans}.jsonl"
    if subset == "dev":
        f1 = f"{HERE}/out/dev_{'balanced' if ans == 'balanced' else 'r1'}.jsonl"; f2 = f"{HERE}/out/devE3_{ans}.jsonl"
    main = {r["id"]: r for r in map(json.loads, open(f1)) if not r.get("skipped")}
    e = {r["id"]: r for r in map(json.loads, open(f2)) if not r.get("skipped")} if os.path.exists(f2) else {}
    ids = [i for i in main if not e or i in e]
    for i in ids:
        if e:
            assert e[i]["gold"] == main[i]["gold"], i
            main[i]["ans"].update(e[i]["ans"])
    res = [main[i] for i in ids]; conds = [k for k in ORDER if any(k in r["ans"] for r in res)]
    print(f"\n#### {subset}, {ans} answer sets: {len(res)} puzzles (chance 12.5)")
    print("| layout | n | " + " | ".join(conds) + " |\n|---|---|" + "---|" * len(conds))
    for g in R.CONFIGS + ["all"]:
        rs = [r for r in res if g == "all" or r["config"] == g]
        if rs:
            print(f"| {SHORT.get(g, g)} | {len(rs)} | " + " | ".join(f"{100*sum(r['ans'].get(k) == r['gold'] for r in rs)/len(rs):.1f}" for k in conds) + " |")
    ok = lambda k: [r["ans"].get(k) == r["gold"] for r in res]
    for a, b in (("A", "A0"), ("Acot", "A"), ("D", "A"), ("C", "A"), ("C0", "A"), ("E", "A"), ("B", "A"), ("B", "C0"), ("B", "B_noarith"), ("E", "E_noarith"), ("C0", "C"), ("B", "E"), ("E", "D"), ("B_noarith", "C0")):
        if a in conds and b in conds:
            print(f"  {a} vs {b} (fixes / breaks): {mcn(ok(a), ok(b))}")
    if "Acot" in conds:
        un = [r for r in res if r["ans"].get("Acot") is None]; fin = [r for r in res if r["ans"].get("Acot") is not None]
        print(f"  Acot: no final answer within the token budget in {len(un)} of {len(res)} puzzles; among the {len(fin)} finished: {100*sum(r['ans']['Acot'] == r['gold'] for r in fin)/max(1,len(fin)):.1f}% right")
    if e:
        n = len(res); tc = sum(e[i]["n_true_columns"] for i in ids)
        print(f"  E: attributes named {sum(len(e[i]['attributes']) for i in ids)/n:.1f} per puzzle (true columns {tc/n:.1f}); true columns reproduced exactly {100*sum(e[i]['columns_extracted_exactly'] for i in ids)/tc:.1f}%; "
              f"puzzles with every true column reproduced {100*sum(e[i]['columns_extracted_exactly'] == e[i]['n_true_columns'] for i in ids)/n:.1f}%")
    names = {"center_single": ["Grid"], "distribute_four": ["Grid"], "distribute_nine": ["Grid"], "left_center_single_right_center_single": ["Left", "Right"],
             "up_center_single_down_center_single": ["Up", "Down"], "in_center_single_out_center_single": ["Out", "In"], "in_distribute_four_out_center_single": ["Out", "In"]}
    NAME = {"Grid": "", "Left": "left", "Right": "right", "Up": "top", "Down": "bottom", "Out": "outer", "In": "inner"}
    S = collections.Counter()
    for r in res:
        for mode in ("C0", "C", "B"):
            for k, sup in r.get(mode + "_support", {}).items():
                comp, att = (k.rsplit(" ", 1) if " " in k else ("", k))
                grp = r["rules"][[NAME[x] for x in names[r["config"]]].index(comp)]
                key = {"type": "Type", "size": "Size", "shade": "Color"}.get(att)
                rule = (grp.get(key) if key else (grp.get("Number") if att == "number" else grp.get("Position"))) or ("Constant" if grp.get("Number/Position") == "Constant" else "not governed")
                S[mode, rule, "n"] += 1; S[mode, rule, "ok"] += max(sup, key=sup.get) == r["gold_row"][k]
        if "B_extra" in r:
            for k, sup in r["B_extra"].items():
                comp, att = (k.rsplit(" ", 1) if " " in k else ("", k)); grp = r["rules"][[NAME[x] for x in names[r["config"]]].index(comp)]
                key = {"type": "Type", "size": "Size", "shade": "Color"}.get(att)
                rule = (grp.get(key) if key else (grp.get("Number") if att == "number" else grp.get("Position"))) or ("Constant" if grp.get("Number/Position") == "Constant" else "not governed")
                S["B_noarith", rule, "n"] += 1; S["B_noarith", rule, "ok"] += max(sup, key=sup.get) == r["gold_row"][k]
    rules = ["Constant", "Progression", "Distribute_Three", "Arithmetic", "not governed"]
    print("  best-supported value is the correct value, by the generator's rule for that column:")
    print("  | condition | " + " | ".join(rules) + " |")
    for mode in ("C", "C0", "B_noarith", "B"):
        if any(k[0] == mode for k in S):
            print(f"  | {mode} | " + " | ".join((f"{100*S[mode,x,'ok']/S[mode,x,'n']:.1f} (n={S[mode,x,'n']})" if S[mode, x, 'n'] else "-") for x in rules) + " |")
