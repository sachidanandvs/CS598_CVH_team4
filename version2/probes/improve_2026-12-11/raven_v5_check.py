"""DIAGNOSTIC (development items): compare the plan-v5 perception table with the measured values (raven_v5_calib.py),
and split end-to-end errors into perception / Verifier / Selector.
    python raven_v5_check.py out/<raven_v5 output>.jsonl [...]"""
import json, os, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__))
truth = json.load(open(HERE + "/out/raven_v5_truth_dev.json"))
SZ = {"single": [0.16, 0.235, 0.305, 0.385, 0.46], "up_down": [0.17, 0.24, 0.32, 0.40, 0.47], "left_right": [0.17, 0.24, 0.32, 0.40, 0.47],
      "in_center": [0.15, 0.23, 0.295, 0.36, 0.44]}
GL = [255, 192, 128, 64, 0]
res = [json.loads(l) for f in sys.argv[1:] for l in open(f if os.path.isabs(f) else os.path.join(HERE, f))]
S = collections.defaultdict(collections.Counter)
for r in res:
    lay = r["route"]
    if lay == "judge" or r["vcog_id"] not in truth or truth[r["vcog_id"]]["layout"] != lay:
        continue
    t = truth[r["vcog_id"]]["panels"]; s = S[lay]; s["puzzles"] += 1; allok = True; goldok = True
    for col, vals in r["table"].items():
        comp, att = col.rsplit(" ", 1)
        for n, v in vals.items():
            m = t.get(f"{n}/{comp}")
            if not m:
                continue
            if att == "type": want = m["type"]
            elif att == "size":
                lv = [0.385, 0.46] if comp == "outer" else [0.17, 0.25, 0.31, 0.38, 0.465] if (lay == "in_center" and m["type"] == "circle") else SZ[lay]
                want = str(1 + min(range(len(lv)), key=lambda i: abs(lv[i] - m["size"])))
            else: want = str(min(range(5), key=lambda i: abs(GL[i] - m["grey"])))
            ok = v == want; s[att + " n"] += 1; s[att + " ok"] += ok; allok &= ok
            if n == r["gold"]: goldok &= ok
            if att == "size": s[f"size {m['type']} n"] += 1; s[f"size {m['type']} ok"] += ok
    s["table ok"] += allok; s["right"] += r["answer"] == r["gold"]; s["table ok & right"] += allok and r["answer"] == r["gold"]
for lay, s in S.items():
    print(f"{lay}: {s['puzzles']} puzzles | panel value right: " + ", ".join(f"{a} {100*s[a+' ok']/max(1,s[a+' n']):.1f}%" for a in ("type", "size", "shade"))
          + f" | size by type: " + ", ".join(f"{ty} {100*s[f'size {ty} ok']/s[f'size {ty} n']:.0f}%" for ty in ("triangle", "square", "pentagon", "hexagon", "circle") if s[f"size {ty} n"])
          + f" | whole table right {s['table ok']} of {s['puzzles']} (of those answered right {s['table ok & right']}); answered right {s['right']}")
