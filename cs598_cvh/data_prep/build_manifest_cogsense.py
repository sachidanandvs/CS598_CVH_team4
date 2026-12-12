"""Turn the 3x3-matrix items of CogSense-Bench into this repo's manifest format.

CogSense-Bench (PediaMedAI/CogSense-Bench) has 1000 items; only its Fluid
Intelligence dimension (276 items: RAVEN 169, PGM 94, MaRs-VQA 13) consists of
3x3 matrix puzzles, which is what the proposer/verifier pipeline is built for.
Each item is one square question grid whose bottom-right cell is masked (RAVEN:
black square, PGM: grey "?" box, MaRs: blank) plus 8 or 4 option images.

Writes to --out (default data/processed_cogsense/), in the same format as
build_manifest.py so the model code is unchanged:
    images/<opaque id>/grid.png, cell_rc.png, opt_<L>.png, full_<L>.png
    manifest_cogsense_fluid.jsonl   model-readable (no answers, no raw names)
    key_cogsense.jsonl              gold label + bookkeeping, for eval/score.py only
    pilot30_ids.json                fixed stratified 30-item pilot subset

Differences from build_manifest.py, by design:
  * options keep the benchmark's original order (the CogSense paper protocol),
    so labels match the benchmark's own answer letters;
  * the grid is resized to --grid-px first and then cut into thirds (PGM grids
    are 500 px, which is not divisible by 3).

Usage: python data_prep/build_manifest_cogsense.py --bench <dir with CogSense-Bench.jsonl>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import shutil
from collections import defaultdict
from pathlib import Path

from build_manifest import LABELS, load_rgb, resize, split_cells

MARS_ITEM = re.compile(r"tf\d+_(\d+)_M_")


def opaque_id(problem_id: int, seed: int) -> str:
    return "cogsense_" + hashlib.sha256(f"{seed}|cogsense|{problem_id}".encode()).hexdigest()[:10]


def source_of(entry: dict) -> str:
    src = entry["data_source"]
    if src.startswith("HuggingFaceM4/RAVEN/"):
        return "raven_" + src.split("/")[-1]
    return {"PGM": "pgm", "MarsVQA": "mars"}[src]


def complete(grid672, option, cell_px: int):
    out = grid672.copy()
    out.paste(resize(option, cell_px), (2 * cell_px, 2 * cell_px))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", type=Path, required=True, help="folder holding CogSense-Bench.jsonl")
    ap.add_argument("--out", type=Path, default=Path("data/processed_cogsense"))
    ap.add_argument("--seed", type=int, default=598)
    ap.add_argument("--grid-px", type=int, default=672)
    args = ap.parse_args()
    assert args.grid_px % 3 == 0
    cell_px = args.grid_px // 3

    rows = [json.loads(line) for line in (args.bench / "CogSense-Bench.jsonl").read_text().splitlines()]
    fluid = [r for r in rows if r["reasoning_category"] == "Fluid Intelligence"]

    if args.out.exists():
        shutil.rmtree(args.out)
    (args.out / "images").mkdir(parents=True)

    manifest, keys = [], []
    for e in fluid:
        assert len(e["path"]) == 1 and "pattern" not in e, e["problem_id"]
        item_id = opaque_id(e["problem_id"], args.seed)
        d = args.out / "images" / item_id
        d.mkdir()
        grid = resize(load_rgb(args.bench / e["path"][0]), args.grid_px)
        grid.save(d / "grid.png")
        cells = {}
        for rc, cell in split_cells(grid, 0).items():
            cell.save(d / f"cell_{rc}.png")
            cells[rc] = f"images/{item_id}/cell_{rc}.png"
        options = []
        for i, rel in enumerate(e["options"]):
            label = LABELS[i]
            img = load_rgb(args.bench / rel)
            resize(img, cell_px).save(d / f"opt_{label}.png")
            complete(grid, img, cell_px).save(d / f"full_{label}.png")
            options.append({"label": label, "image": f"images/{item_id}/opt_{label}.png",
                            "completed_grid": f"images/{item_id}/full_{label}.png"})
        gold = re.search(r"<answer>([A-Z])</answer>", e["solution"]).group(1)
        assert gold in LABELS[: len(options)]
        src = source_of(e)
        m = MARS_ITEM.search(e["path"][0]) if src == "mars" else None
        manifest.append({"id": item_id, "dataset": "cogsense_fluid", "n_options": len(options),
                         "grid": f"images/{item_id}/grid.png", "cells": cells, "options": options})
        keys.append({"id": item_id, "dataset": "cogsense_fluid", "gold": gold, "source": src,
                     "problem_id": e["problem_id"], "data_source": e["data_source"],
                     "cluster": f"mars_item_{int(m.group(1)):02d}" if m else f"cogsense_{e['problem_id']}"})

    manifest.sort(key=lambda r: r["id"])
    keys.sort(key=lambda k: k["id"])
    (args.out / "manifest_cogsense_fluid.jsonl").write_text("".join(json.dumps(r) + "\n" for r in manifest))
    (args.out / "key_cogsense.jsonl").write_text("".join(json.dumps(k) + "\n" for k in keys))

    # Fixed pilot: 5 per RAVEN configuration, 10 PGM, 5 MaRs.
    by_src = defaultdict(list)
    for k in keys:
        by_src[k["source"]].append(k["id"])
    quota = {"raven_center_single": 5, "raven_distribute_four": 5, "raven_distribute_nine": 5, "pgm": 10, "mars": 5}
    rng = random.Random(f"{args.seed}|cogsense_pilot")
    pilot = sorted(i for s, n in quota.items() for i in rng.sample(sorted(by_src[s]), n))
    (args.out / "pilot30_ids.json").write_text(json.dumps(pilot, indent=2) + "\n")
    print(f"{len(manifest)} items; sources: { {s: len(v) for s, v in sorted(by_src.items())} }; pilot {len(pilot)}")


if __name__ == "__main__":
    main()
