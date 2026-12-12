"""Probe (development items only; perception check, not a method): can the model read a size or shade LEVEL when
code gives it a fixed reference to compare against?

  mask   as ring, but everything inside the circle is erased: "Is any part of a shape visible outside the red circle?"
  ring   a thin red circle of fixed radius is drawn round the panel centre (5 radii, every 5% of the panel side);
         "Does any part of the shape lie outside the red circle?"  -> level = number of rings the shape crosses
  shade  the panel's centre patch is placed edge to edge with a reference grey (9 greys, a uniform ladder);
         "Which half is darker?" in both display orders        -> level = number of references the patch is darker than

Truth: measured values (cs598_cvh/symbolic, diagnostic only) of the 58 CogSense single-shape RAVEN puzzles.
    python ruler_probe.py ring|mask|shade out/<name>.jsonl [server]
"""
import json, os, sys, threading, collections
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'; T = C + '/cs598_cvh'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client, yes_from_logprobs
from agentic.v3 import p_first
mode, outp = sys.argv[1], sys.argv[2]
server = sys.argv[3] if len(sys.argv) > 3 else "v2h100"
c = Client(f"http://{open(f'{C}/server/endpoint_{server}').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='ruler_probe')
pool = ThreadPoolExecutor(int(os.environ.get("CWORKERS", "48")))
P = T + "/data/processed_cogsense/"
truth = json.load(open(V + '/probes/improve_2026-12-11/out/truth_cogsense_single.json'))
CELLS = ["11", "12", "13", "21", "22", "23", "31", "32"]
RINGS = [0.235, 0.285, 0.335, 0.385, 0.435]            # radius / panel side
GREYS = [238, 210, 182, 154, 126, 98, 70, 42, 14]      # uniform ladder, lightest first
S = int(os.environ.get("SCALE", "3"))
WORD = os.environ.get("WORD", "a")


def ring_p(im, r):
    big = im.resize((im.width * S, im.height * S), Image.BICUBIC); d = ImageDraw.Draw(big)
    cx, cy, rr = big.width / 2, big.height / 2, r * big.width
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(230, 0, 0), width=3)
    o = c.chat([("text", "This panel shows one shape, and a thin red circle drawn round the centre of the panel.\n"), ("image", big),
                ("text", "\nDoes any part of the shape lie outside the red circle? Answer yes or no.")], max_tokens=1, temperature=0.0, top_logprobs=20)
    return yes_from_logprobs(o["logprobs"])


def mask_p(im, r):
    """Everything inside the ring is erased, so the question becomes whether anything is left outside it.
    WORD: a = "is any part of a shape visible outside the red circle"   b = "any black or grey marks just outside"
          c = "is the area outside the red circle completely empty" (answer inverted)
          e = the erased disc is painted solid red; "is anything drawn outside the red disc" """
    big = im.resize((im.width * S, im.height * S), Image.BICUBIC); d = ImageDraw.Draw(big)
    cx, cy, rr = big.width / 2, big.height / 2, r * big.width
    d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(230, 0, 0) if WORD == "e" else (255, 255, 255), outline=(230, 0, 0), width=3)
    head = "A panel in which everything inside the red circle has been erased.\n"
    if WORD == "a":
        q = "\nIs any part of a shape (a piece of outline or of a filled area) visible outside the red circle? Answer yes or no."
    elif WORD == "b":
        q = "\nLook at the white area just outside the red circle. Are there any black or grey marks there, however small? Answer yes or no."
    elif WORD == "c":
        q = "\nIs the area outside the red circle completely empty (plain white, nothing drawn)? Answer yes or no."
    else:
        head = "A white panel with a solid red disc in the middle.\n"
        q = "\nIs anything else drawn on the panel outside the red disc (black or grey outlines, corners or filled areas)? Answer yes or no."
    o = c.chat([("text", head), ("image", big), ("text", q)], max_tokens=1, temperature=0.0, top_logprobs=20)
    p = yes_from_logprobs(o["logprobs"])
    return 1 - p if WORD == "c" else p


def patch(im):
    w, h = im.size
    return im.crop((round(.42 * w), round(.42 * h), round(.58 * w), round(.58 * h))).resize((240, 240), Image.NEAREST)


def darker_p(a, b):
    im = Image.new("RGB", (480, 240)); im.paste(a, (0, 0)); im.paste(b, (240, 0))
    return p_first(c.chat([("text", "One image made of two halves: half 1 (left) and half 2 (right).\n"), ("image", im),
                           ("text", "\nWhich half is darker? Answer with a single digit: 1 or 2.")], max_tokens=1, temperature=0.0, top_logprobs=20)["logprobs"])


def shade_p(im, g):
    a = patch(im); b = Image.new("RGB", (240, 240), (g, g, g))
    return (darker_p(a, b) + 1 - darker_p(b, a)) / 2      # support that the patch is darker than the reference


def solve(m):
    paths = {cc: P + m["cells"][cc] for cc in CELLS}; paths.update({o["label"]: P + o["image"] for o in m["options"]})
    imgs = {n: D._open(p) for n, p in paths.items()}
    jobs = [(n, k) for n in imgs for k in (GREYS if mode == "shade" else RINGS)]
    fn = {"ring": ring_p, "mask": mask_p, "shade": shade_p}[mode]
    ps = list(pool.map(lambda nk: fn(imgs[nk[0]], nk[1]), jobs))
    rec = collections.defaultdict(list)
    for (n, k), p in zip(jobs, ps):
        rec[n].append(round(p, 4))
    return {"id": m["id"], "p": rec}


ms = [m for m in map(json.loads, open(P + "manifest_cogsense_fluid.jsonl")) if m["id"] in truth]
if os.environ.get("LIMIT"):
    ms = ms[:int(os.environ["LIMIT"])]
done = {json.loads(l)["id"] for l in open(outp)} if os.path.exists(outp) else set()
todo = [m for m in ms if m["id"] not in done]
print(len(ms), "puzzles,", len(todo), "to run", flush=True)
lock = threading.Lock(); fh = open(outp, "a")
with ThreadPoolExecutor(int(os.environ.get("QWORKERS", "4"))) as qp:
    for i, r in enumerate(qp.map(solve, todo), 1):
        with lock:
            fh.write(json.dumps(r) + "\n"); fh.flush()
        if i % 10 == 0 or i == len(todo):
            print(f"[{i}/{len(todo)}] {c.stats}", flush=True)
fh.close()
# ---------------------------------------------------------------- report
res = [json.loads(l) for l in open(outp)]
SZ = [0.21, 0.26, 0.31, 0.36, 0.41, 0.46]
ans = collections.Counter(); lvl = collections.Counter(); tab = 0; bytype = collections.Counter(); near = collections.Counter()
for r in res:
    ok_all = True
    for n, ps in r["p"].items():
        t = truth[r["id"]][n]
        if mode != "shade":
            true_l = min(range(6), key=lambda i: abs(SZ[i] - t["size"])); thr = RINGS
            true_bits = [t["size"] > x for x in thr]
        else:
            true_l = t["color"]; true_bits = [true_l > i for i in range(9)]     # darker than reference i  <=>  level index > i
        bits = [p > 0.5 for p in ps]
        for i, (b, tb) in enumerate(zip(bits, true_bits)):
            ans["n"] += 1; ans["ok"] += b == tb
            adj = (i == true_l or i == true_l - 1)                               # reference next to the true level
            near[("adj" if adj else "far", "n")] += 1; near[("adj" if adj else "far", "ok")] += b == tb
        got = sum(bits); mono = bits == sorted(bits, reverse=True)
        lvl["n"] += 1; lvl["ok"] += got == true_l; lvl["within1"] += abs(got - true_l) <= 1; lvl["mono"] += mono
        bytype[(t["type"], "n")] += 1; bytype[(t["type"], "ok")] += got == true_l
        ok_all &= got == true_l
    tab += ok_all
print(f"{mode}: {len(res)} puzzles | single answers right {100*ans['ok']/ans['n']:.1f}% (reference next to the true level {100*near[('adj','ok')]/near[('adj','n')]:.1f}%, "
      f"further away {100*near[('far','ok')]/max(1,near[('far','n')]):.1f}%) | panel level exactly right {100*lvl['ok']/lvl['n']:.1f}%, within one {100*lvl['within1']/lvl['n']:.1f}%, "
      f"answers consistent (monotone) {100*lvl['mono']/lvl['n']:.1f}% | whole 16-panel table right {100*tab/len(res):.1f}%")
print("  level right by shape type:", {t: f"{100*bytype[(t,'ok')]/bytype[(t,'n')]:.0f}% of {bytype[(t,'n')]}" for t in ("triangle", "square", "pentagon", "hexagon", "circle") if bytype[(t, 'n')]})
