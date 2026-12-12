"""DIAGNOSTIC (development items, no model calls): re-tally the stored pairwise supports of a PERC=pairs run with other
bookkeeping settings and compare the resulting levels with the measured values (order agreement, as raven_v6_check.py).
    python pairs_tally_explore.py out/pairs_devS.jsonl [...]"""
import itertools, json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
truth = json.load(open(HERE + "/../improve_2026-12-11/out/raven_v5_truth_dev.json"))
SZ = {"single": [0.16, 0.235, 0.305, 0.385, 0.46], "up_down": [0.17, 0.24, 0.32, 0.40, 0.47], "left_right": [0.17, 0.24, 0.32, 0.40, 0.47], "in_center": [0.15, 0.23, 0.295, 0.36, 0.44]}
GL = [255, 192, 128, 64, 0]; sg = lambda d: (d > 0) - (d < 0)
res = [json.loads(l) for f in sys.argv[1:] for l in open(f if os.path.isabs(f) else os.path.join(HERE, f))]


def tally(names, sup, hi, share):
    rel = {}
    for (a, b), s in sup.items():
        v = 1 if s > hi else -1 if s < 1 - hi else 0
        rel[(a, b)] = v; rel[(b, a)] = -v
    score = {n: sum(rel.get((n, x), 0) for x in names if x != n) for n in names}
    levels, group, lvl = {}, [], 0
    for n in sorted(names, key=lambda n: (score[n], n)):
        if group and sum(rel.get((n, x)) == 0 for x in group) / len(group) >= share:
            group.append(n); levels[n] = lvl
            continue
        lvl += 1; group = [n]; levels[n] = lvl
    return levels


for att in ("size", "shade"):
    for hi in (0.6, 0.75, 0.9, 0.97):
        for share in (0.3, 0.5, 0.7):
            S = collections.Counter()
            for r in res:
                lay = r["route"]
                if lay == "judge" or r["vcog_id"] not in truth or truth[r["vcog_id"]]["layout"] != lay:
                    continue
                t = truth[r["vcog_id"]]["panels"]
                for col, raw in r["raw"].items():
                    comp, a = col.rsplit(" ", 1)
                    if a != att:
                        continue
                    sup = {tuple(k.split(">")): v for k, v in raw.items()}; names = sorted({x for k in sup for x in k})
                    lv = tally(names, sup, hi, share); tl = {}
                    for n in names:
                        mm = t.get(f"{n}/{comp}")
                        if not mm: continue
                        if att == "size":
                            z = [0.385, 0.46] if comp == "outer" else [0.17, 0.25, 0.31, 0.38, 0.465] if (lay == "in_center" and mm["type"] == "circle") else SZ[lay]
                            tl[n] = min(range(len(z)), key=lambda i: abs(z[i] - mm["size"]))
                        else:
                            tl[n] = min(range(5), key=lambda i: abs(GL[i] - mm["grey"]))
                    ok_col = True
                    for x, y in itertools.combinations(sorted(tl), 2):
                        g = "same" if tl[x] == tl[y] else "diff"; ok = sg(lv[x] - lv[y]) == sg(tl[x] - tl[y])
                        S[g, "n"] += 1; S[g, "ok"] += ok; ok_col &= ok
                    S["cols"] += 1; S["cols ok"] += ok_col; S["said"] += len(set(lv.values()))
            print(f"{att} hi={hi} share={share}: same {100*S['same','ok']/max(1,S['same','n']):.1f}%  different {100*S['diff','ok']/max(1,S['diff','n']):.1f}%  column right {S['cols ok']}/{S['cols']}  levels said {S['said']/max(1,S['cols']):.1f}")
