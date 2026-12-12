"""Probe (development items only; perception check, not a method): can the model assign size and shade levels itself
when it sees the WHOLE puzzle at once (the 3x3 grid and the 8 options in one image), with nothing drawn by code except
panel labels?  No rings, no reference greys, no pairwise tally.

  MODE=rank   "give equal sizes the same number, 1 = the smallest size that appears" (fully generic; rank levels)
  MODE=scale  the model is told the scale: size 1-6, shade 0 (white) - 9 (black) (the best case for this idea)

Truth: measured values (cs598_cvh/symbolic, diagnostic only) of the 58 CogSense single-shape RAVEN puzzles, the same
set as ruler_probe.py, so the numbers are comparable with the pairwise tally (v4b) and the reference rings / greys (v5).
Output rows carry "size_p" / "shade_p" lists in the format ruler_end2end.py reads (SIZE_FILE / SHADE_FILE).
    python whole_grid_probe.py rank|scale out/<name>.jsonl [server]
"""
import json, os, re, sys, threading, collections, itertools
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFont
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client
mode, outp = sys.argv[1], sys.argv[2]
server = sys.argv[3] if len(sys.argv) > 3 else "v2h100"
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='whole_grid')
P = T + "/data/processed_cogsense/"
truth = json.load(open(V + '/probes/improve_2026-12-11/out/truth_cogsense_single.json'))
CELLS = ["11", "12", "13", "21", "22", "23", "31", "32"]
SZ = [0.21, 0.26, 0.31, 0.36, 0.41, 0.46]
NAME = {cc: f"R{cc[0]}C{cc[1]}" for cc in CELLS}
FONT = ImageFont.load_default(size=26)
S = 300; LAB = 34; GAP = 6


def tile(im, label):
    t = Image.new("RGB", (S, S + LAB), "white"); d = ImageDraw.Draw(t)
    d.text((8, 2), label, fill=(200, 0, 0), font=FONT)
    if im is not None:
        t.paste(im.resize((S, S), Image.BICUBIC), (0, LAB))
    else:
        d.text((S // 2 - 8, LAB + S // 2 - 16), "?", fill=(0, 0, 0), font=FONT)
    d.rectangle((0, LAB, S - 1, S + LAB - 1), outline=(0, 0, 0), width=2)
    return t


def sheet(imgs, letters):
    """One image: the 3x3 grid (missing cell shown as '?') and, under a gap, the options in rows of four. Labels only."""
    grid = [tile(imgs.get(f"{r}{cc}"), f"R{r}C{cc}") for r in (1, 2, 3) for cc in (1, 2, 3)]
    opts = [tile(imgs[L], f"option {L}") for L in letters]
    W = 4 * S + 5 * GAP; rows_o = (len(opts) + 3) // 4
    H = 3 * (S + LAB + GAP) + 50 + rows_o * (S + LAB + GAP) + GAP
    im = Image.new("RGB", (W, H), "white"); x0 = (W - 3 * S - 2 * GAP) // 2
    for i, t in enumerate(grid):
        im.paste(t, (x0 + (i % 3) * (S + GAP), GAP + (i // 3) * (S + LAB + GAP)))
    y0 = 3 * (S + LAB + GAP) + 50
    for i, t in enumerate(opts):
        im.paste(t, (GAP + (i % 4) * (S + GAP), y0 + (i // 4) * (S + LAB + GAP)))
    return im


def ask(imgs, letters):
    names = [NAME[cc] for cc in CELLS] + [f"option {L}" for L in letters]
    if mode == "scale":
        how = ("- size: a whole number from 1 (the smallest size used in these puzzles) to 6 (the largest; the shape nearly fills its panel)\n"
               "- shade: a whole number from 0 (white fill) to 9 (black fill); greys lie in between, darker = higher\n")
    else:
        how = ("- size: a whole number. Give 1 to the smallest size that appears among these panels, 2 to the next larger size, and so on. "
               "Shapes of equal size get the same number, whatever their shape type.\n"
               "- shade: a whole number. Give 0 to the lightest fill that appears among these panels, 1 to the next darker fill, and so on. "
               "Equal fills get the same number.\n")
    q = ("\nEvery labelled panel holds one shape. For each panel, give the size of the shape and the shade of its fill:\n" + how
         + "Answer with one line per panel, in this order and exactly this form:\n" + "\n".join(f"{n}: size <number>, shade <number>" for n in names[:2])
         + "\n...\nPanels: " + ", ".join(names) + ".")
    out = c.chat([("text", "A visual puzzle: a 3x3 grid whose last panel is missing, and the candidate panels (options) below it.\n"),
                  ("image", sheet(imgs, letters)), ("text", q)], max_tokens=420, temperature=0.0)["text"]
    got = {}
    for line in out.split("\n"):
        m = re.match(r"\s*(R\dC\d|option\s+[A-H])\s*:\s*size\s*(\d+)\s*,\s*shade\s*(\d+)", line.strip(), re.I)
        if m:
            k = m.group(1); k = k[1] + k[3] if k[0] in "Rr" else k.split()[-1].upper()
            got.setdefault(k, (int(m.group(2)), int(m.group(3))))
    return out, got


def solve(m):
    paths = {cc: P + m["cells"][cc] for cc in CELLS}; paths.update({o["label"]: P + o["image"] for o in m["options"]})
    imgs = {n: D._open(p) for n, p in paths.items()}
    letters = sorted(n for n in imgs if n not in CELLS)
    out, got = ask(imgs, letters)
    names = CELLS + letters; missing = [n for n in names if n not in got]
    size = {n: got.get(n, (1, 0))[0] for n in names}; shade = {n: got.get(n, (1, 0))[1] for n in names}
    return {"id": m["id"], "raw": out, "missing": missing, "size": size, "shade": shade,
            "size_p": {n: [1.0] * max(0, min(size[n], 9) - 1) for n in names}, "shade_p": {n: [1.0] * min(shade[n], 9) for n in names}}


if __name__ == "__main__":
    ms = [m for m in map(json.loads, open(P + "manifest_cogsense_fluid.jsonl")) if m["id"] in truth]
    if os.environ.get("LIMIT"):
        ms = ms[:int(os.environ["LIMIT"])]
    if os.environ.get("SHEET"):                      # write one sheet for inspection and stop
        m = ms[0]; paths = {cc: P + m["cells"][cc] for cc in CELLS}; paths.update({o["label"]: P + o["image"] for o in m["options"]})
        imgs = {n: D._open(p) for n, p in paths.items()}
        sheet(imgs, sorted(n for n in imgs if n not in CELLS)).save(os.environ["SHEET"]); sys.exit()
    done = {json.loads(l)["id"] for l in open(outp)} if os.path.exists(outp) else set()
    todo = [m for m in ms if m["id"] not in done]
    print(len(ms), "puzzles,", len(todo), "to run", flush=True)
    with open(outp, "a") as fh, ThreadPoolExecutor(8) as qp:
        for r in qp.map(solve, todo):
            fh.write(json.dumps(r) + "\n"); fh.flush()
    print(c.stats, flush=True)
    # ------------------------------------------------------------ report
    res = [json.loads(l) for l in open(outp)]
    S_ = collections.Counter()
    for r in res:
        tr = truth[r["id"]]; names = list(tr)
        tl = {"size": {n: min(range(6), key=lambda k: abs(SZ[k] - tr[n]["size"])) + 1 for n in names}, "shade": {n: tr[n]["color"] for n in names}}
        S_["puzzles"] += 1; S_["parse_missing"] += len(r["missing"]); S_["panels"] += len(names)
        for a in ("size", "shade"):
            v = r[a]
            S_[a, "exact"] += sum(v[n] == tl[a][n] for n in names); S_[a, "within1"] += sum(abs(v[n] - tl[a][n]) <= 1 for n in names)
            S_[a, "table exact"] += all(v[n] == tl[a][n] for n in names)
            allok = True
            for x, y in itertools.combinations(names, 2):
                gap = abs(tl[a][x] - tl[a][y]); g = "same" if gap == 0 else "one apart" if gap == 1 else "two or more"
                sg = lambda d: (d > 0) - (d < 0)
                ok = sg(v[x] - v[y]) == sg(tl[a][x] - tl[a][y])
                S_[a, g, "n"] += 1; S_[a, g, "ok"] += ok; S_[a, "pairs", "n"] += 1; S_[a, "pairs", "ok"] += ok; allok &= ok
            S_[a, "order table"] += allok
            S_[a, "distinct said"] += len(set(v.values())); S_[a, "distinct true"] += len(set(tl[a].values()))
    n = S_["puzzles"]; pn = S_["panels"]
    print(f"#### whole-grid reading, MODE={mode}: {n} puzzles, {pn} panels, panels missing from the answer: {S_['parse_missing']}")
    for a in ("size", "shade"):
        print(f"  {a}: panel level exactly right {100*S_[a,'exact']/pn:.1f}%  within one {100*S_[a,'within1']/pn:.1f}%  whole table exactly right {100*S_[a,'table exact']/n:.1f}%")
        print(f"     order of two panels right: all pairs {100*S_[a,'pairs','ok']/S_[a,'pairs','n']:.1f}% | truly same {100*S_[a,'same','ok']/max(1,S_[a,'same','n']):.1f}% (n={S_[a,'same','n']})"
              f" | one level apart {100*S_[a,'one apart','ok']/max(1,S_[a,'one apart','n']):.1f}% (n={S_[a,'one apart','n']})"
              f" | two or more {100*S_[a,'two or more','ok']/max(1,S_[a,'two or more','n']):.1f}% (n={S_[a,'two or more','n']})")
        print(f"     every pair of the puzzle in the right order {100*S_[a,'order table']/n:.1f}% | distinct levels per puzzle: said {S_[a,'distinct said']/n:.1f}, true {S_[a,'distinct true']/n:.1f}")
