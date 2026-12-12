"""Diagnostics on the Comparer lines produced in step 1 (single-shape development items only; no model calls).
 1. Consistency with the option descriptions: two options compared with the SAME reference panel must be
    ordered the way their described sizes / shades are ordered.
 2. Sanity: on single-shape panels count and position should always be 'same'.
 3. Signal check (analysis only, NOT a method): if the last step of rows 1 and 2 agrees on an attribute,
    does the gold option show the same last step, and how many options do?"""
import json, re, collections
C = __import__("os").environ["CS598_ROOT"]; H = C + "/version2/probes/matrix_2026-12-11"
key = {r["id"]: r for r in map(json.loads, open(C + "/cs598_cvh/data/processed/key.jsonl"))}
SIZES = ["tiny", "small", "medium", "large", "huge"]; SHADES = ["white", "light gray", "gray", "dark gray", "black"]
PAT = re.compile(r"^(?:One|A|An) (tiny|small|medium|large|huge) (white|light gray|gray|dark gray|black) (\w+) at center\.?$")
ORD = {"smaller": -1, "lighter": -1, "same": 0, "larger": 1, "darker": 1}
rows = [json.loads(l) for f in ("devA", "devS") for l in open(f"{H}/out/step1_{f}.jsonl")]
def parse(line): return dict(f.split(" ", 1) for f in line.split("; "))
S = collections.Counter(); sane = collections.Counter(); sig = collections.defaultdict(collections.Counter); n_items = 0
for r in rows:
    att = {}
    for o in key[r["vcog_id"]]["options"]:
        m = PAT.match(o["description"])
        if m: att[o["label"]] = (SIZES.index(m.group(1)), SHADES.index(m.group(2)), m.group(3))
    if len(att) < 8: continue
    n_items += 1
    F = {k: parse(v) for k, v in r["facts"].items()}
    for k, f in F.items():
        sane["lines"] += 1; sane["count same"] += f["count"] == "same"; sane["position same"] += f["position"] == "same"
    labs = sorted(att)
    for ref in ("v2", "v1"):
        for i, a in enumerate(labs):
            for b in labs[i + 1:]:
                for ai, name in ((0, "size"), (1, "shade")):
                    if att[a][ai] == att[b][ai]: continue
                    hi, lo = (a, b) if att[a][ai] > att[b][ai] else (b, a)
                    oh, ol = ORD.get(F[f"{hi}:{ref}"][name]), ORD.get(F[f"{lo}:{ref}"][name])
                    if oh is None or ol is None: S[name + " unusable"] += 1; continue
                    S[name + " n"] += 1; S[name + " violated"] += oh < ol; S[name + " separated"] += oh > ol
                S["type n"] += 1
                same_t = att[a][2] == att[b][2]; ta, tb = F[f"{a}:{ref}"]["type"], F[f"{b}:{ref}"]["type"]
                S["type consistent"] += (ta == tb) if same_t else not (ta == tb == "same")
    # signal check
    gt = r["gt"]
    for lvl in ("direction", "same / not same"):
        def v(x): return x if lvl == "direction" else ("same" if x == "same" else "changed")
        req = {}
        for name in ("type", "size", "shade"):
            for step, ck in (("3v2", "v2"), ("3v1", "v1")):
                a, b = v(F[f"r1:{step}"][name]), v(F[f"r2:{step}"][name])
                if a == b: req[(name, ck)] = a
        ok = [L for L in labs if all(v(F[f"{L}:{ck}"][name]) == val for (name, ck), val in req.items())]
        s = sig[lvl]; s["items"] += 1; s["requirements"] += len(req); s["gold fits"] += gt in ok; s["fitting options"] += len(ok)
        s["expected acc"] += (1 / len(ok)) if gt in ok else 0.0
        s["unique and right"] += ok == [gt]; s["unique"] += len(ok) == 1
print(f"{n_items} single-shape items with fully described options")
print(f"1. order consistency vs descriptions: size: usable {S['size n']}, violated {100*S['size violated']/S['size n']:.1f}%, strictly separated {100*S['size separated']/S['size n']:.1f}%")
print(f"                                      shade: usable {S['shade n']}, violated {100*S['shade violated']/S['shade n']:.1f}%, strictly separated {100*S['shade separated']/S['shade n']:.1f}%")
print(f"                                      type: consistent {100*S['type consistent']/S['type n']:.1f}% of {S['type n']}")
print(f"2. sanity: count 'same' {100*sane['count same']/sane['lines']:.1f}% (should be 100), position 'same' {100*sane['position same']/sane['lines']:.1f}% (should be 100)")
for lvl, s in sig.items():
    n = s["items"]
    print(f"3. signal ({lvl}): requirements per item {s['requirements']/n:.1f} of 6; gold fits {100*s['gold fits']/n:.1f}%; options fitting {s['fitting options']/n:.1f} of 8; "
          f"exactly one fits {100*s['unique']/n:.1f}% (right {s['unique and right']}/{s['unique']}); accuracy if picking at random among fitting {100*s['expected acc']/n:.1f}%")
