"""Feasibility, part 2: Qwen3-VL reads each panel's attributes; the same code rule search decides.

usage: python symbolic/run_vlm_reader.py ROOT --endpoint HOST:PORT [--split pilot|heldout|all]
Also reports how often the model's reading agrees with the image measurement.
"""
from __future__ import annotations

import argparse, collections, json, os, random, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "src"))
from llm import LLM, user  # noqa: E402
from solver import GRID_K, attrs_from_shapes, panel_attrs, solve_attrs  # noqa: E402

TYPES = ["triangle", "square", "pentagon", "hexagon", "circle"]
SCHEMA = {
    "type": "object",
    "properties": {"shapes": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "row": {"type": "integer", "minimum": 1, "maximum": 3},
            "col": {"type": "integer", "minimum": 1, "maximum": 3},
            "type": {"enum": TYPES},
            "size": {"type": "integer", "minimum": 1, "maximum": 6},
            "shade": {"type": "integer", "minimum": 0, "maximum": 9},
        },
        "required": ["row", "col", "type", "size", "shade"]}}},
    "required": ["shapes"],
}


def prompt(layout: str) -> str:
    k = GRID_K[layout]
    where = ("The panel holds a single shape in its centre; use row 1, col 1."
             if k == 1 else
             f"Shapes sit on an invisible {k}x{k} grid of slots; give each shape's slot as row and column (1 = top / left).")
    return (
        "This image is one panel of a visual puzzle. List every shape in it.\n"
        f"{where}\n"
        "For each shape give:\n"
        "- type: triangle, square, pentagon, hexagon or circle (a diamond is a rotated square);\n"
        "- size: 1 (smallest) to 6 (largest), relative to the space it occupies (1 = about 40%, 6 = about 90%);\n"
        "- shade: the fill colour, 0 = white, 9 = black, in 10 even grey steps.\n"
        "Answer with JSON only.")


def read_panel(llm: LLM, path: Path, layout: str, item_id: str, step: str) -> dict | None:
    text = llm.chat([user(prompt(layout), path)], item_id=item_id, method="vlm_reader",
                    step=step, max_tokens=1024, temperature=0.0)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    k = GRID_K[layout]
    shapes = [{"slot": (min(s["row"], k) - 1) * k + (min(s["col"], k) - 1),
               "type": TYPES.index(s["type"]) + 1,
               "size": s["size"] - 1, "color": s["shade"]} for s in data.get("shapes", [])]
    return attrs_from_shapes(shapes, layout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--endpoint", required=True)
    ap.add_argument("--split", default="pilot")
    ap.add_argument("--workers", type=int, default=32)
    a = ap.parse_args()

    C = a.root / "data/processed_cogsense"
    key = {json.loads(l)["id"]: json.loads(l) for l in open(C / "key_cogsense.jsonl")}
    man = {json.loads(l)["id"]: json.loads(l) for l in open(C / "manifest_cogsense_fluid.jsonl")}
    pilot = set(json.load(open(C / "pilot30_ids.json")))
    direct = {json.loads(l)["id"]: json.loads(l)["pred"]
              for l in open(a.root / "runs/cogsense_fluid_t1536/preds_direct.jsonl")}
    ids = [i for i in man if key[i]["source"].startswith("raven")]
    ids = [i for i in ids if (i in pilot) == (a.split == "pilot")] if a.split != "all" else ids

    run = a.root / "runs/symbolic_vlm_reader"
    llm = LLM(f"http://{a.endpoint}/v1", "Qwen/Qwen3-VL-8B-Instruct", run / "cache", run / "calls.jsonl",
              api_key=os.environ.get("VLLM_API_KEY", "EMPTY"),
              extra_body={"response_format": {"type": "json_schema",
                                              "json_schema": {"name": "panel", "schema": SCHEMA}}})

    jobs = []
    for i in ids:
        layout = key[i]["source"].replace("raven_", "")
        m = man[i]
        for c, p in m["cells"].items():
            jobs.append((i, layout, f"cell{c}", C / p))
        for o in m["options"]:
            jobs.append((i, layout, f"opt{o['label']}", C / o["image"]))
    with ThreadPoolExecutor(a.workers) as ex:
        res = list(ex.map(lambda j: read_panel(llm, j[3], j[1], j[0], j[2]), jobs))
    read = collections.defaultdict(dict)
    for (i, layout, name, path), r in zip(jobs, res):
        read[i][name] = (r, path, layout)

    stats = collections.defaultdict(collections.Counter)
    agree = collections.Counter()
    rng = random.Random(0)
    for i in sorted(ids, key=lambda i: key[i]["source"]):
        layout = key[i]["source"].replace("raven_", "")
        gold = key[i]["gold"]
        P = {n[4:]: v[0] for n, v in read[i].items() if n.startswith("cell")}
        O = {n[3:]: v[0] for n, v in read[i].items() if n.startswith("opt")}
        bad = [n for n, v in read[i].items() if v[0] is None]
        if bad:
            best = []
        else:
            r = solve_attrs(P, O, layout)
            best = r["best"]
        pick = best[0] if len(best) == 1 else (direct[i] if direct.get(i) in best
                                                else (rng.choice(best) if best else direct[i]))
        # agreement of the model's reading with the image measurement, per attribute
        for n, (rv, path, _) in read[i].items():
            if rv is None:
                continue
            mv = panel_attrs(path, layout)
            for at in ("number", "position", "type", "size", "color"):
                agree[(layout, at, "n")] += 1
                agree[(layout, at, "same")] += rv[at] == mv[at]
        for s in (key[i]["source"], "ALL"):
            st = stats[s]
            st["n"] += 1
            st["unparsed"] += bool(bad)
            st["unique"] += len(best) == 1
            st["unique_correct"] += best == [gold]
            st["gold_in_best"] += gold in best
            st["acc"] += pick == gold
            st["direct"] += direct.get(i) == gold
        print(f"{i} {layout:15s} gold {gold} best {''.join(best) or '-':8s}")

    print(f"\n{'source':24s} {'n':>4s} {'unparsed':>8s} {'unique':>6s} {'uniq✓':>6s} {'gold∈best':>9s} {'acc':>6s} {'direct':>6s}")
    for s, st in sorted(stats.items()):
        n = st["n"]
        print(f"{s:24s} {n:4d} {st['unparsed']:8d} {st['unique']:6d} {st['unique_correct']:6d} "
              f"{100*st['gold_in_best']/n:8.1f}% {100*st['acc']/n:5.1f}% {100*st['direct']/n:5.1f}%")
    print("\nModel reading == image measurement (per panel):")
    for layout in sorted({k[0] for k in agree}):
        print(f"  {layout:15s} " + "  ".join(
            f"{at} {100*agree[(layout, at, 'same')]/max(1, agree[(layout, at, 'n')]):5.1f}%"
            for at in ("number", "position", "type", "size", "color")))


if __name__ == "__main__":
    main()
