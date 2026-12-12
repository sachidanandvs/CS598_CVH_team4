"""Development check of the sector-panel perception: which places are occupied, against the benchmark's option descriptions.
    python mars_site_eval.py out/<run>.jsonl [...]"""
import json, re, sys, collections
C = __import__("os").environ["CS598_ROOT"]
key = {r["id"]: r for r in map(json.loads, open(C + "/cs598_cvh/data/processed/key.jsonl"))}
MAP = {"top": "top", "center top": "top", "top center": "top", "left-bottom": "bottom-left", "right-bottom": "bottom-right", "center": "centre", "middle": "centre"}


def truth(d):
    d = d.lower(); got = set()
    for m in re.finditer(r"\b(?:at|in|on) (?:the )?((?:center top|top center|left-bottom|right-bottom|top|center|middle|bottom|two ends|each end|either side|ends|right|left)\b)", d):
        if m.group(1) not in MAP:
            return None
        got.add(MAP[m.group(1)])
    return got or None


def seen(line):
    got = set()
    for part in line.split(";"):
        m = re.match(r"\s*([a-z-]+)\s*:\s*(.+)", part.strip())
        if m and not re.match(r"(empty|none|nothing)", m.group(2).strip()):
            got.add(m.group(1).replace("center", "centre"))
    return got


for f in sys.argv[1:]:
    S = collections.Counter(); lay = collections.Counter(); site = collections.Counter()
    for r in map(json.loads, open(f)):
        k = key[r["id"]]; isY = k["options"][0]["description"].lower().startswith("split")
        lay[("key sector" if isY else "key other", "agent " + r["layout"])] += 1
        if r["layout"] != "sector" or not isY:
            continue
        S["puz"] += 1; S["right"] += r["answer"] == r["gold"]
        for o in k["options"]:
            t = truth(o["description"])
            if t is None:
                continue
            g = seen(r["options"][o["label"]]); S["opt"] += 1; S["exact"] += g == t; S["extra"] += bool(g - t); S["missing"] += bool(t - g)
            for s in g - t: site["extra " + s] += 1
            for s in t - g: site["missing " + s] += 1
    print(f.split("/")[-1], "\n   layout:", dict(lay), f"\n   sector puzzles {S['puz']}, right {S['right']} | option panels checked {S['opt']}: occupied places exactly right {100*S['exact']/max(1,S['opt']):.1f}%, "
          f"a place wrongly filled {100*S['extra']/max(1,S['opt']):.1f}%, an object missed {100*S['missing']/max(1,S['opt']):.1f}%\n   ", dict(site))
