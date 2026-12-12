"""FROZEN 2026-12-12 16:10, before any run on the MaRs-VQA test items. "Predict-then-match" variant of the MaRs-VQA pipeline.

A copy of mars_v5m_frozen_2026-12-11.py in which only the reasoning stage differs (perception, table, Judge unchanged):

  v5m (reported system)  for every column in which the options differ, each option value is put into row 3 and the Verifier
                         returns P(yes) that all rows follow one rule; an option's score is the sum of log P(yes) of its values.
  v7m (this script)      for every such column a Predictor is shown the eight known values with "?" in the empty cell and
                         WRITES the missing value itself (design R2 of step2a_reasoning.py; the attribute description and
                         rule examples are those of the v5m Verifier prompt). No candidate values are shown and no
                         probabilities are read. The v4m Selector call then picks the option that matches the predicted
                         values; options with the same table row as the pick go to the frozen v3 Judge.

    python mars_v7_predict_2026-12-12.py dev|test|all out/<name>.jsonl [server]
"""
import json, math, os, random, re, sys, threading, collections
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client, letter_dist, yes_from_logprobs
subset, outp = sys.argv[1], sys.argv[2]
server = sys.argv[3] if len(sys.argv) > 3 else "h100a"
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='v4m')
pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "32")))
B = V + "/benches/vcog/"
key = {r["id"]: r for r in map(json.loads, open(T + "/data/processed/key.jsonl"))}
POS = ["top-left", "top", "top-right", "left", "center", "right", "bottom-left", "bottom", "bottom-right"]
COL = ["red", "orange", "yellow", "green", "blue", "purple", "pink", "black", "gray", "white", "brown", "teal"]
SIZ = ["small", "medium", "large", "tiny", "big"]
LETTERS = "ABCD"
PERC = os.environ.get("PERC", "views")
MARK_R = int(os.environ.get("MARK_R", "36")); CORE_R = int(os.environ.get("CORE_R", "18")); MARGIN = float(os.environ.get("MARGIN", "0")); OBJCOL = os.environ.get("OBJCOL", "0") == "1"; TALLY = os.environ.get("TALLY", "1") == "1"
SHAPES = ("circle, hollow circle, half circle, arc, circle with one notch, circle with two notches, circle with three notches, circle with many notches, "
          "ring of small circles, star, sun with rays, square, hollow square, rectangle, triangle, cross, line")
# the four places of a sector panel in a 224-px panel (found on development panels with a diagnostic script)
SITES = {"top": (112, 50), "bottom-left": (59, 148), "bottom-right": (167, 147), "centre": (112, 111)}
NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "a": 1, "an": 1}


def dev_clusters():
    cl = sorted({key[json.loads(l)["vcog_id"]]["cluster"] for l in open(B + "mars480.jsonl")})
    return set(random.Random(0).sample(cl, 16))


def big(im, s=3):
    return im.resize((im.width * s, im.height * s))


# ------------------------------------------------------------------ Layout agent
def layout_vote(img):
    o = c.chat([("text", "One panel of a visual puzzle.\n"), ("image", big(img)),
                ("text", "\nLook only at the thin light-grey lines in the background (ignore the coloured objects). Which describes them?\n"
                         "A: three lines that meet in the middle of the panel like the letter Y\nB: a grid of lines that divides the panel into 3 x 3 cells\n"
                         "C: there are no grey lines\nAnswer with ONLY the letter.")], max_tokens=2, temperature=0.0, top_logprobs=20)
    d = letter_dist(o["logprobs"], list("ABC")) or {}
    return max(d, key=d.get) if d else "C"


# ------------------------------------------------------------------ sector panels
def entries(text):
    """'1 blue hollow circle + 1 red circle with three notches' -> [{count, colour, shape}, ...]; 'empty' -> []"""
    out = []
    for part in re.split(r"\s\+\s|\band\b|,", text):
        words = re.findall(r"[a-z0-9-]+", part.lower())
        if not words or words[0] in ("empty", "none", "nothing"):
            continue
        n = "1"
        if words[0].isdigit():
            n = words.pop(0)
        elif words[0] in NUM:
            n = str(NUM[words.pop(0)])
        col = next((w for w in words if w in COL), "none")
        shape = " ".join(w for w in words if w not in COL and w not in SIZ and w not in ("a", "an", "the", "of")) or "none"
        shape = re.sub(r"\b(circle|square|triangle|rectangle|line|star|dot|notche|ray|arc|cross|bar)s\b", r"\1", shape).replace("notche", "notch")
        if col in ("gray", "grey") and re.search(r"line|\by\b", shape):
            continue                                    # the divider, not an object
        out.append({"count": n, "colour": col, "shape": shape})
    return out[:2]


def describe_slots(img):
    q = ("\nThree thin grey lines split this panel into three sectors: top, bottom-left and bottom-right. Objects sit in a sector, or at the centre where the lines meet.\n"
         "Say what is at each of the four places, in exactly this form:\n"
         "top: <content>; bottom-left: <content>; bottom-right: <content>; centre: <content>\n"
         "<content> is 'empty', or '<number> <colour> <shape>', for example '1 blue circle with two notches' or '4 red circles'. "
         "If one object sits inside or on top of another, give both, the outer one first, joined by ' + '.\n"
         f"- colour: one of: {', '.join(COL[:9])}\n- shape: a short name with its distinguishing detail, chosen from or modelled on: {SHAPES}\n"
         "The grey lines are not objects. Answer with the one line only.")
    line = c.chat([("text", "One panel of a visual puzzle.\n"), ("image", big(img)), ("text", q)], max_tokens=110, temperature=0.0)["text"].strip().split("\n")[0].lower()
    got = {}
    for part in line.split(";"):
        m = re.match(r"\s*([a-z-]+)\s*:\s*(.+)", part.strip())
        if m:
            k = m.group(1).replace("center", "centre")
            if k in SITES and k not in got:
                got[k] = entries(m.group(2))
    return line, {s: got.get(s, []) for s in SITES}


def site_view(img, site, s=3):
    """The panel with everything that is nearer to another place blanked out (and nothing beyond 46 px of this place).
    MARGIN > 0 moves the border that many pixels towards this place, so that the rim of a neighbouring object stays out."""
    import numpy as np
    a = np.asarray(img.convert("RGB").resize((224 * s, 224 * s))).copy(); cx, cy = SITES[site]
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]] / s
    d = np.hypot(xx - cx, yy - cy); blank = d > 46
    for k, (ox, oy) in SITES.items():
        if k != site:
            blank |= d > np.hypot(xx - ox, yy - oy) - MARGIN
    a[blank] = 255
    im = Image.fromarray(a)
    return im.crop((max(0, (cx - 50) * s), max(0, (cy - 50) * s), min(im.width, (cx + 50) * s), min(im.height, (cy + 50) * s)))


def describe_view(img, site):
    q = ("\nThis is one part of a puzzle panel; the rest has been blanked out. What is in it?\n"
         "Answer 'empty' if there is no object. Thin grey lines are not objects, and small slivers cut off at the border do not count.\n"
         "Otherwise answer '<number> <colour> <shape>', for example '1 blue circle with two notches' or '4 red circles'. "
         "If one object sits inside or on top of another, give both, the outer one first, joined by ' + '.\n"
         f"- colour: one of: {', '.join(COL[:9])}\n- shape: a short name with its distinguishing detail, chosen from or modelled on: {SHAPES}\nAnswer with the one line only.")
    return c.chat([("text", "Part of a visual puzzle panel.\n"), ("image", site_view(img, site)), ("text", q)], max_tokens=40, temperature=0.0)["text"].strip().split("\n")[0].lower()


def describe_mark(img, site, s=3):
    """The whole panel, with a red circle drawn round the place in question (nothing is cut)."""
    im = img.convert("RGB").resize((224 * s, 224 * s)); d = ImageDraw.Draw(im); cx, cy = SITES[site]; r = MARK_R
    d.ellipse(((cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s), outline=(255, 0, 0), width=3)
    q = ("\nA red circle marks one place in this panel. What sits inside the red circle?\n"
         "Answer 'empty' if no object sits there. Thin grey lines are not objects, and an object that sits mostly outside the red circle does not count.\n"
         "Otherwise answer '<number> <colour> <shape>', for example '1 blue circle with two notches' or '4 green circles'. "
         "If one object sits inside or on top of another, give both, the outer one first, joined by ' + '.\n"
         f"- colour: one of: {', '.join(c_ for c_ in COL[:9] if c_ != 'red')}, red\n- shape: a short name with its distinguishing detail, chosen from or modelled on: {SHAPES}\nAnswer with the one line only.")
    return c.chat([("text", "One panel of a visual puzzle.\n"), ("image", im), ("text", q)], max_tokens=40, temperature=0.0)["text"].strip().split("\n")[0].lower()


def disc(img, site, r, s):
    """Only the disc of radius r (panel pixels) round the place, enlarged s times; the rest is blank."""
    cx, cy = SITES[site]; im = img.convert("RGB").resize((224 * s, 224 * s))
    mask = Image.new("L", im.size, 0); ImageDraw.Draw(mask).ellipse(((cx - r) * s, (cy - r) * s, (cx + r) * s, (cy + r) * s), fill=255)
    out = Image.composite(im, Image.new("RGB", im.size, (255, 255, 255)), mask)
    return out.crop((max(0, (cx - r - 2) * s), max(0, (cy - r - 2) * s), min(im.width, (cx + r + 2) * s), min(im.height, (cy + r + 2) * s)))


def core_p(img, site):
    """Is the middle of the place occupied? Only the innermost 18 px are shown, where no neighbouring object reaches."""
    o = c.chat([("text", "A small cut-out of a picture.\n"), ("image", disc(img, site, CORE_R, 8)),
                ("text", "\nIs any coloured or black mark visible in it? Thin light-grey lines do not count. Answer yes or no.")], max_tokens=1, temperature=0.0, top_logprobs=20)
    return yes_from_logprobs(o["logprobs"])


def describe_disc(img, site):
    q = ("\nThis cut-out shows one place of a puzzle panel. What sits in the middle of the cut-out?\n"
         "Answer 'empty' if the middle is empty. Thin grey lines are not objects. Pieces of other objects that are cut off at the border belong to other places: ignore them.\n"
         "Otherwise answer '<number> <colour> <shape>', for example '1 blue circle with two notches' or '4 red circles'. "
         "If one object sits inside or on top of another, give both, the outer one first, joined by ' + '.\n"
         f"- colour: one of: {', '.join(COL[:9])}\n- shape: a short name with its distinguishing detail, chosen from or modelled on: {SHAPES}\nAnswer with the one line only.")
    return c.chat([("text", "Part of a visual puzzle panel.\n"), ("image", disc(img, site, 44, 4)), ("text", q)], max_tokens=40, temperature=0.0)["text"].strip().split("\n")[0].lower()


def read_sector_panel(img):
    if PERC == "slots":
        return describe_slots(img)
    if PERC == "gate":
        raw = {s: (describe_view(img, s) if core_p(img, s) > 0.5 else "empty") for s in SITES}
        return "; ".join(f"{s}: {t}" for s, t in raw.items()), {s: entries(t) for s, t in raw.items()}
    raw = {s: {"mark": describe_mark, "disc": describe_disc}.get(PERC, describe_view)(img, s) for s in SITES}
    return "; ".join(f"{s}: {t}" for s, t in raw.items()), {s: entries(t) for s, t in raw.items()}


def sector_objs(slots):
    """-> {slot name: {count, colour, shape}} with one slot per place and rank (first / second thing there)."""
    objs = {}; where = collections.defaultdict(list)
    for s, ents in slots.items():
        for i, e in enumerate(ents):
            objs[f"{'thing' if i == 0 else 'second thing'} at the {s}"] = e
            if e["colour"] != "none" and s not in where[e["colour"]]:
                where[e["colour"]].append(s)
    if OBJCOL:                       # the same answers seen by object: one column per colour saying at which place(s) that colour sits
        for col, ss in where.items():
            objs[f"{col} object"] = {"place": " and ".join(ss)}
    return objs


# ------------------------------------------------------------------ other panels: the frozen v4m perception
def describe(img):
    q = ("\nList every object in this panel, one after another, in exactly this form:\n"
         "<position>: <colour> <size> <shape>; <position>: <colour> <size> <shape>\n"
         f"- position: where the object sits in the panel, one of: {', '.join(POS)}\n- colour: one of: {', '.join(COL[:9])}\n- size: small, medium or large\n"
         "- shape: a short name with its distinguishing detail, chosen from or modelled on: circle, hollow circle, circle with one notch, circle with two notches, "
         "circle with three notches, circle with many notches, ring of small circles, star, sun with rays, square, hollow square, rectangle, triangle, cross, "
         "vertical line, horizontal line\n"
         "Ignore thin gray divider lines. Answer with the one line only.")
    out = c.chat([("text", "One panel of a visual puzzle.\n"), ("image", big(img)), ("text", q)], max_tokens=90, temperature=0.0)["text"]
    return out.strip().split("\n")[0].lower()


def parse(line):
    objs = {}
    for part in re.split(r";", line):
        m = re.match(r"\s*([a-z-]+)\s*:\s*(.+)", part.strip())
        if not m:
            continue
        pos = m.group(1).replace("centre", "center").replace("middle", "center")
        pos = {"top-center": "top", "bottom-center": "bottom", "center-left": "left", "center-right": "right", "left-top": "top-left",
               "right-top": "top-right", "left-bottom": "bottom-left", "right-bottom": "bottom-right"}.get(pos, pos)
        if pos not in POS:
            continue
        words = re.findall(r"[a-z-]+", m.group(2))
        col = next((w for w in words if w in COL), "none")
        shape = " ".join(w for w in words if w not in COL and w not in SIZ and w not in ("a", "an", "the")) or "none"
        if col == "gray" and re.search(r"line|\by\b|y-shape|cross", m.group(2)):
            continue                     # a panel divider, not an object
        k = pos
        while k in objs:
            k += "+"
        objs[k] = {"colour": col, "shape": shape}
    def rank(k):
        q = k.rstrip("+")
        return (0 if q.startswith("top") else 1, 0 if "left" in q else 2 if "right" in q else 1, 1 if q.startswith("bottom") else 0, k)
    return {f"object {i+1}": objs[k] for i, k in enumerate(sorted(objs, key=rank))}


# ------------------------------------------------------------------ reasoning (as v4m)
def check(col_name, rows, v, sector):
    slot, att = col_name.rsplit(" | ", 1)
    if sector and att == "place":
        what = f"the place of the {slot} in each panel (top, bottom-left, bottom-right or centre; 'none' = no {slot} in the panel)"
    elif sector:
        what = {"count": "how many objects make up", "colour": "the colour of", "shape": "the shape of"}[att] + f" the {slot} of each panel ('none' = nothing there)"
    else:
        what = f"the {att} of {slot} (objects counted from the top, then left to right) of each panel ('none' = no such object)"
    t = (f"A 3x3 puzzle. The values below are {what}. "
         "One rule must hold along every row, the same rule in all three rows (for example: the same value across the row; "
         "the same three values in every row, in the same or a different order; a steady change from left to right).\n"
         + "".join(f"Row {i+1}: " + " | ".join(x if x is not None else v for x in r) + "\n" for i, r in enumerate(rows))
         + "Do all three rows follow one common rule? Answer yes or no.")
    return yes_from_logprobs(c.chat([("text", t)], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def predict(col_name, rows, sector):
    """Predictor: one column, the missing value written by the model."""
    slot, att = col_name.rsplit(" | ", 1)
    if sector and att == "place":
        what = f"the place of the {slot} in each panel (top, bottom-left, bottom-right or centre; 'none' = no {slot} in the panel)"
    elif sector:
        what = {"count": "how many objects make up", "colour": "the colour of", "shape": "the shape of"}[att] + f" the {slot} of each panel ('none' = nothing there)"
    else:
        what = f"the {att} of {slot} (objects counted from the top, then left to right) of each panel ('none' = no such object)"
    t = (f"In a 3x3 puzzle, the values below are {what}. "
         "One rule holds along every row, the same rule in all three rows (for example: the same value across the row; "
         "the same three values in every row, in the same or a different order; a steady change from left to right).\n"
         + "".join(f"Row {i+1}: " + " | ".join(x if x is not None else "?" for x in r) + "\n" for i, r in enumerate(rows))
         + "What is the missing value (?). Answer with ONLY the value.")
    return c.chat([("text", t)], max_tokens=12, temperature=0.0)["text"].strip().split("\n")[0].strip().strip(".").lower()


def select(pred, opt_vals):
    cols = list(pred)
    name = lambda k: k.replace(" | ", " ")
    t = ("The missing panel must have:\n" + "".join(f"- {name(k)}: {pred[k]}\n" for k in cols) + "Options:\n"
         + "".join(f"{L}: " + "; ".join(f"{name(k)}: {opt_vals[L][k]}" for k in cols) + "\n" for L in LETTERS)
         + "Which option matches best? Answer with ONLY the letter.")
    o = c.chat([("text", t)], max_tokens=2, temperature=0.0, top_logprobs=20)
    d = letter_dist(o["logprobs"], list(LETTERS)) or {}
    return max(d, key=d.get) if d else o["text"].strip()[:1]


v3rec = {}
ids = {e["problem_id"]: e["vcog_id"] for e in map(json.loads, open(B + "mars480.jsonl"))}
for r in map(json.loads, open(V + "/runs/vcog_mars480_v3/records.jsonl")):
    v3rec[ids[r["problem_id"]]] = (r["direct"]["answer"], r["v3"]["answer"], f"{V}/runs/vcog_mars480_v3/traces/{r['problem_id']}.json")


def duel_pick(pid, tied):
    dp = json.load(open(v3rec[pid][2]))["duel_p"]
    sc = {o: 0.0 for o in tied}
    for i, a in enumerate(tied):
        for b in tied[i + 1:]:
            w = (dp[f"{a}>{b}"] + 1 - dp[f"{b}>{a}"]) / 2
            sc[a] += w; sc[b] += 1 - w
    return max(tied, key=lambda o: sc[o])


def solve(e):
    pid = e["vcog_id"]; gold = key[pid]["gold"]
    cells = D.grid_cells(B + e["path"][0])[:8]; opts = [D._open(B + o) for o in e["options"]]
    votes = list(pool.map(layout_vote, [cells[0], cells[4], opts[0]]))
    sector = votes.count("A") >= 2
    if sector:
        got = list(pool.map(read_sector_panel, cells + opts))
        lines = [g[0] for g in got]; objs = [sector_objs(g[1]) for g in got]; atts = ("count", "colour", "shape", "place")
    else:
        lines = list(pool.map(describe, cells + opts)); objs = [parse(x) for x in lines]; atts = ("colour", "shape")
    P, O = objs[:8], dict(zip(LETTERS, objs[8:]))
    slots = sorted({k for p in objs for k in p})
    val = lambda p, k: p.get(k.rsplit(" | ", 1)[0], {}).get(k.rsplit(" | ", 1)[1], "none")
    cols = [f"{s} | {a}" for s in slots for a in atts]
    opt_vals = {L: {k: val(O[L], k) for k in cols} for L in LETTERS}
    diff = [k for k in cols if len({opt_vals[L][k] for L in LETTERS}) > 1]
    pred, support = {}, {}
    for k in diff:
        rows = [[val(P[3 * r + cc], k) if 3 * r + cc < 8 else None for cc in range(3)] for r in range(3)]
        cand = sorted({opt_vals[L][k] for L in LETTERS})
        pred[k] = predict(k, rows, sector); support[k] = {"predicted_is_an_option_value": pred[k] in cand}
    score = {}
    if False:
        # bookkeeping fixed in advance: an option's score is the sum, over the checked columns, of log P(yes) the Verifier gave to the
        # option's own value (floor 0.001); the best score wins; options with the same table row share a score and go to the Judge
        score = {L: round(sum(math.log(max(support[k][opt_vals[L][k]], 1e-3)) for k in diff), 4) for L in LETTERS}
        pick = max(LETTERS, key=lambda L: score[L])
        tied = [L for L in LETTERS if abs(score[L] - score[pick]) < 1e-9]
    elif diff:
        pick = select(pred, opt_vals)
        if pick not in LETTERS:
            pick = "A"
        tied = [L for L in LETTERS if all(opt_vals[L][k] == opt_vals[pick][k] for k in diff)]
    else:
        pick, tied = None, list(LETTERS)
    ans = duel_pick(pid, tied) if len(tied) > 1 else pick
    return {"id": pid, "gold": gold, "answer": ans, "selector": pick, "tied": tied, "layout": "sector" if sector else "other", "votes": votes,
            "pred": pred, "support": support, "score": score, "cells": lines[:8], "options": dict(zip(LETTERS, lines[8:])), "n_diff": len(diff),
            "all_match": [L for L in LETTERS if diff and all(opt_vals[L][k] == pred[k] for k in diff)]}


dev = dev_clusters()
es = [json.loads(l) for l in open(B + "mars480.jsonl")]
es = [e for e in es if subset == "all" or (key[e["vcog_id"]]["cluster"] in dev) == (subset == "dev")]
if os.environ.get("LIMIT"):
    es = es[:int(os.environ["LIMIT"])]
done = {json.loads(l)["id"] for l in open(outp)} if os.path.exists(outp) else set()
todo = [e for e in es if e["vcog_id"] not in done]
print(len(es), "items,", len(todo), "to run", flush=True)
lock = threading.Lock(); fh = open(outp, "a")
with ThreadPoolExecutor(int(os.environ.get("QWORKERS", "6"))) as qp:
    for i, r in enumerate(qp.map(solve, todo), 1):
        with lock:
            fh.write(json.dumps(r) + "\n"); fh.flush()
        if i % 20 == 0 or i == len(todo):
            print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
fh.close()
res = [json.loads(l) for l in open(outp)]
S = collections.Counter()
for r in res:
    d, v3, _ = v3rec[r["id"]]; ty = key[r["id"]]["distractor_type"]
    for g in ("all", ty, "layout:" + r["layout"]):
        S[(g, "n")] += 1; S[(g, "v5m")] += r["answer"] == r["gold"]; S[(g, "v3")] += v3 == r["gold"]; S[(g, "direct")] += d == r["gold"]
        S[(g, "selector")] += r["selector"] == r["gold"]; S[(g, "tied")] += len(r["tied"]) > 1
        S[(g, "unique")] += len(r["all_match"]) == 1; S[(g, "uniqueok")] += r["all_match"] == [r["gold"]]
for g in ("all", "md", "pd", "layout:sector", "layout:other"):
    m = S[(g, "n")]
    if m:
        print(f"{subset} {g}: n={m}  predict-then-match {100*S[(g,'v5m')]/m:.1f}  frozen v3 {100*S[(g,'v3')]/m:.1f}  direct {100*S[(g,'direct')]/m:.1f} | Selector alone {100*S[(g,'selector')]/m:.1f}; "
              f"puzzles with tied options {S[(g,'tied')]}; exactly one option matches {S[(g,'unique')]} (right {S[(g,'uniqueok')]})")
