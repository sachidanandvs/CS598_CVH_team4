"""DIAGNOSTIC (development items): compare a size / shade table with the measured values (raven_v5_calib.py), in a way
that does not depend on the scale of the table's numbers: for every two panels of a puzzle, is their order
(smaller / same / larger) the one the measurement gives?  Works for v5b, the uniform ladder and the pairwise tally.
    python raven_v6_check.py <label> <out.jsonl> [...]        (paths relative to this folder or absolute; several files are pooled)"""
import itertools, json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
truth = json.load(open(HERE + "/../improve_2026-12-11/out/raven_v5_truth_dev.json"))
SZ = {"single": [0.16, 0.235, 0.305, 0.385, 0.46], "up_down": [0.17, 0.24, 0.32, 0.40, 0.47], "left_right": [0.17, 0.24, 0.32, 0.40, 0.47],
      "in_center": [0.15, 0.23, 0.295, 0.36, 0.44]}
GL = [255, 192, 128, 64, 0]
sg = lambda d: (d > 0) - (d < 0)
res = [json.loads(l) for f in sys.argv[2:] for l in open(f if os.path.isabs(f) else os.path.join(HERE, f))]
S = collections.Counter(); puzzles = 0
for r in res:
    lay = r["route"]
    if lay == "judge" or r["vcog_id"] not in truth or truth[r["vcog_id"]]["layout"] != lay:
        continue
    t = truth[r["vcog_id"]]["panels"]; puzzles += 1; all_cols = True
    for col, vals in r["table"].items():
        comp, att = col.rsplit(" ", 1)
        if att == "type":
            continue
        tl = {}
        for n in vals:
            mm = t.get(f"{n}/{comp}")
            if not mm:
                continue
            if att == "size":
                lv = [0.385, 0.46] if comp == "outer" else [0.17, 0.25, 0.31, 0.38, 0.465] if (lay == "in_center" and mm["type"] == "circle") else SZ[lay]
                tl[n] = min(range(len(lv)), key=lambda i: abs(lv[i] - mm["size"]))
            else:
                tl[n] = min(range(5), key=lambda i: abs(GL[i] - mm["grey"]))
        ok_col = True
        for a, b in itertools.combinations(sorted(tl), 2):
            gap = abs(tl[a] - tl[b]); g = "same" if gap == 0 else "one apart" if gap == 1 else "two or more"
            ok = sg(int(vals[a]) - int(vals[b])) == sg(tl[a] - tl[b])
            for key in (g, "all"):
                S[att, key, "n"] += 1; S[att, key, "ok"] += ok
            ok_col &= ok
        S[att, "cols"] += 1; S[att, "cols ok"] += ok_col; all_cols &= ok_col
        S[att, "said"] += len(set(vals.values())); S[att, "true"] += len(set(tl.values()))
    S["tables ok"] += all_cols; S["right"] += r["answer"] == r["gold"]; S["tables ok & right"] += all_cols and r["answer"] == r["gold"]
print(f"#### {sys.argv[1]}: {puzzles} routed development puzzles with measured truth")
for att in ("size", "shade"):
    pc = lambda k: f"{100*S[att,k,'ok']/max(1,S[att,k,'n']):.1f}%"
    print(f"  {att}: two panels in the right order: all pairs {pc('all')} | truly same {pc('same')} | one level apart {pc('one apart')} | two or more {pc('two or more')}"
          f" | whole column in the right order {S[att,'cols ok']} of {S[att,'cols']} ({100*S[att,'cols ok']/max(1,S[att,'cols']):.1f}%)"
          f" | distinct values per column: said {S[att,'said']/max(1,S[att,'cols']):.1f}, true {S[att,'true']/max(1,S[att,'cols']):.1f}")
print(f"  every size and shade column in the right order: {S['tables ok']} of {puzzles} puzzles (answered right {S['tables ok & right']}); answered right overall {S['right']} ({100*S['right']/max(1,puzzles):.1f}%)")
