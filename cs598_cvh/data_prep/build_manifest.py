"""Turn the raw VCog-Bench download into model-ready, answer-free inputs.

For every item this writes, under data/processed/images/<opaque id>/:
    grid.png            the 3x3 question grid with the last cell blank
    cell_rc.png         the 8 visible cells (r, c are 1-based; cell_33 is absent)
    opt_<L>.png         the answer options in shuffled order, L = A, B, ...
    full_<L>.png        the grid completed with option L (for the final check)
and three kinds of index files:
    manifest_<set>.jsonl   what model code may read: opaque ids and image paths
    key.jsonl              what only the scorer may read: gold label, permutation,
                           raw filenames, source puzzle / variant, option texts
    splits.json            seed, sizes and the fixed RAVEN evaluation sample

Leak control: MaRs-IB filenames encode the answer (the target is always `T1`)
and RAVEN's answer/ folder names it, so nothing derived from a raw filename or
case number appears in the manifest or in an image path.

Option order is shuffled once per item from (seed, item id); every method reads
the same manifest and therefore sees the same order.

Usage: python data_prep/build_manifest.py [--seed 598] [--grid-px 672]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import shutil
from pathlib import Path

from PIL import Image

LABELS = "ABCDEFGH"
MARS_RE = re.compile(
    r"^tf(?P<form>\d+)_(?P<item>\d+)_(?P<role>M|T\d)_ss(?P<ss>\d+)(?:_(?P<dist>[a-z]+))?\.jpe?g$"
)
RAVEN_LINE_MARGIN = 4  # px at native 768: grid lines occupy 255-257 and 511-513
WHITE = (255, 255, 255)


def opaque_id(dataset: str, case: str, seed: int) -> str:
    h = hashlib.sha256(f"{seed}|{dataset}|{case}".encode()).hexdigest()[:10]
    return f"{dataset}_{h}"


def item_rng(seed: int, item_id: str) -> random.Random:
    return random.Random(hashlib.sha256(f"{seed}|shuffle|{item_id}".encode()).hexdigest())


def load_rgb(path: Path) -> Image.Image:
    im = Image.open(path)
    if im.mode in ("RGBA", "LA"):
        bg = Image.new("RGBA", im.size, WHITE + (255,))
        im = Image.alpha_composite(bg, im.convert("RGBA"))
    return im.convert("RGB")


def resize(im: Image.Image, px: int) -> Image.Image:
    return im if im.size == (px, px) else im.resize((px, px), Image.LANCZOS)


def split_cells(grid: Image.Image, margin: int) -> dict[str, Image.Image]:
    """Cut a native-resolution grid into 3x3 cells; blank `margin` px on each
    cell edge to drop grid-line remnants (margin=0 for line-free grids)."""
    w = grid.size[0]
    assert grid.size == (w, w) and w % 3 == 0, grid.size
    c = w // 3
    cells = {}
    for r in range(3):
        for col in range(3):
            if (r, col) == (2, 2):
                continue
            cell = grid.crop((col * c, r * c, (col + 1) * c, (r + 1) * c))
            if margin:
                clean = Image.new("RGB", (c, c), WHITE)
                clean.paste(cell.crop((margin, margin, c - margin, c - margin)), (margin, margin))
                cell = clean
            cells[f"{r + 1}{col + 1}"] = cell
    return cells


def complete_grid(grid: Image.Image, option: Image.Image, margin: int) -> Image.Image:
    """Paste an option into the blank bottom-right cell, keeping grid lines."""
    w = grid.size[0]
    c = w // 3
    opt = option if option.size == (c, c) else option.resize((c, c), Image.LANCZOS)
    out = grid.copy()
    out.paste(opt.crop((margin, margin, c, c)), (2 * c + margin, 2 * c + margin))
    return out


def read_case(dataset: str, case: Path) -> dict:
    """Return native-resolution images and bookkeeping for one raw case."""
    q = sorted((case / "question/image").glob("*"))
    a = sorted((case / "answer/image").glob("*"))
    ch = sorted((case / "choice/image").glob("*"), key=lambda p: p.name)
    ann = json.loads((case / "choice/text/annotation.json").read_text())
    assert len(q) == 1 and len(a) == 1, f"{dataset}/{case.name}: q={len(q)} a={len(a)}"
    n_expected = 4 if dataset == "mars" else 8
    assert len(ch) == n_expected, f"{dataset}/{case.name}: {len(ch)} choices"
    assert a[0].name in {p.name for p in ch}, f"{dataset}/{case.name}: gold not among choices"
    assert a[0].read_bytes() == (case / "choice/image" / a[0].name).read_bytes(), \
        f"{dataset}/{case.name}: answer/ and choice/ images differ"
    assert set(ann) == {p.name for p in ch}, f"{dataset}/{case.name}: annotation keys"

    grid = load_rgb(q[0])
    meta: dict = {}
    if dataset == "mars":
        m = MARS_RE.match(q[0].name)
        ma = MARS_RE.match(a[0].name)
        assert m and ma and ma["role"] == "T1", f"mars/{case.name}: unexpected names"
        assert grid.size == (384, 384)
        meta = {
            "source_item": int(m["item"]),
            "form": int(m["form"]),
            "shape_set": int(m["ss"]),
            "distractor_type": ma["dist"],
            # resample this unit in the bootstrap: 80 puzzles x 6 variants
            "cluster": f"mars_item_{int(m['item']):02d}",
            "difficulty": None,  # not in the release; fill from MaRs-IB item data
        }
        margin = 0
    else:
        assert grid.size == (768, 768)
        meta = {"cluster": f"raven_case_{case.name}"}
        margin = RAVEN_LINE_MARGIN
    return {
        "grid": grid,
        "margin": margin,
        "choices": [(p.name, load_rgb(p)) for p in ch],
        "gold_name": a[0].name,
        "question_name": q[0].name,
        "descriptions": ann,
        "meta": meta,
    }


def build_item(dataset: str, case: Path, out_images: Path, seed: int, grid_px: int) -> tuple[dict, dict]:
    raw = read_case(dataset, case)
    item_id = opaque_id(dataset, case.name, seed)
    cell_px = grid_px // 3
    d = out_images / item_id
    d.mkdir(parents=True)

    resize(raw["grid"], grid_px).save(d / "grid.png")
    cells = {}
    for rc, cell in split_cells(raw["grid"], raw["margin"]).items():
        resize(cell, cell_px).save(d / f"cell_{rc}.png")
        cells[rc] = f"images/{item_id}/cell_{rc}.png"

    order = list(range(len(raw["choices"])))  # indices into name-sorted raw choices
    item_rng(seed, item_id).shuffle(order)
    options, key_options, gold_label = [], [], None
    for pos, src in enumerate(order):
        name, img = raw["choices"][src]
        label = LABELS[pos]
        resize(img, cell_px).save(d / f"opt_{label}.png")
        resize(complete_grid(raw["grid"], img, raw["margin"]), grid_px).save(d / f"full_{label}.png")
        options.append({
            "label": label,
            "image": f"images/{item_id}/opt_{label}.png",
            "completed_grid": f"images/{item_id}/full_{label}.png",
        })
        key_options.append({"label": label, "raw_file": name,
                            "description": raw["descriptions"][name]})
        if name == raw["gold_name"]:
            gold_label = label
    assert gold_label is not None

    manifest_row = {
        "id": item_id,
        "dataset": dataset,
        "n_options": len(options),
        "grid": f"images/{item_id}/grid.png",
        "cells": cells,
        "options": options,
    }
    key_row = {
        "id": item_id,
        "dataset": dataset,
        "gold": gold_label,
        "raw_case": case.name,
        "raw_question_file": raw["question_name"],
        "permutation": order,
        "options": key_options,
        **raw["meta"],
    }
    return manifest_row, key_row


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=Path("data/raw/vcog_bench"))
    ap.add_argument("--out", type=Path, default=Path("data/processed"))
    ap.add_argument("--seed", type=int, default=598)
    ap.add_argument("--grid-px", type=int, default=672,
                    help="output grid side; cells and options are a third of it "
                         "(672/224 are multiples of Qwen-VL's 28 px patch unit)")
    ap.add_argument("--raven-sample", type=int, default=140)
    ap.add_argument("--ablation-size", type=int, default=60)
    args = ap.parse_args()
    assert args.grid_px % 3 == 0

    if args.out.exists():
        shutil.rmtree(args.out)
    (args.out / "images").mkdir(parents=True)

    manifests: dict[str, list[dict]] = {}
    keys: list[dict] = []
    for dataset, folder in (("mars", "marsvqa"), ("raven", "raven")):
        cases = sorted((p for p in (args.raw / folder).iterdir() if p.is_dir()),
                       key=lambda p: int(p.name))
        rows = []
        for case in cases:
            m, k = build_item(dataset, case, args.out / "images", args.seed, args.grid_px)
            rows.append(m)
            keys.append(k)
        assert len({r["id"] for r in rows}) == len(rows)
        manifests[dataset] = sorted(rows, key=lambda r: r["id"])
        print(f"{dataset}: {len(rows)} items")

    # Fixed RAVEN evaluation sample, drawn over raw case numbers in sorted order.
    raven_keys = sorted((k for k in keys if k["dataset"] == "raven"), key=lambda k: int(k["raw_case"]))
    chosen = random.Random(f"{args.seed}|raven_sample").sample(
        [k["id"] for k in raven_keys], args.raven_sample)
    chosen_set = set(chosen)
    raven_eval = [r for r in manifests["raven"] if r["id"] in chosen_set]
    raven_rest = [r for r in manifests["raven"] if r["id"] not in chosen_set]

    # Fixed ablation subset: one variant from each of 60 source puzzles.
    by_puzzle: dict[str, list[str]] = {}
    for k in sorted((k for k in keys if k["dataset"] == "mars"), key=lambda k: k["id"]):
        by_puzzle.setdefault(k["cluster"], []).append(k["id"])
    rng = random.Random(f"{args.seed}|mars_ablation")
    ablation = sorted(rng.choice(by_puzzle[c]) for c in rng.sample(sorted(by_puzzle), args.ablation_size))
    (args.out / "ablation_ids.json").write_text(json.dumps(ablation, indent=2) + "\n")

    write_jsonl(args.out / "manifest_mars.jsonl", manifests["mars"])
    write_jsonl(args.out / f"manifest_raven{args.raven_sample}.jsonl", raven_eval)
    write_jsonl(args.out / "manifest_raven_heldout.jsonl", raven_rest)
    write_jsonl(args.out / "key.jsonl", sorted(keys, key=lambda k: k["id"]))
    (args.out / "splits.json").write_text(json.dumps({
        "seed": args.seed,
        "grid_px": args.grid_px,
        "cell_px": args.grid_px // 3,
        "mars_n": len(manifests["mars"]),
        "raven_total": len(manifests["raven"]),
        "raven_eval_ids": sorted(chosen),
        "mars_ablation_ids": ablation,
    }, indent=2) + "\n")
    print(f"raven eval sample: {len(raven_eval)}; held out: {len(raven_rest)}")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
