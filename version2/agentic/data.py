"""Benchmark loading, family routing, dev-100 split, and image tools."""
from __future__ import annotations

import json
import os
import random
from collections import defaultdict
from functools import lru_cache

from PIL import Image, ImageDraw


def load_bench(path: str) -> list[dict]:
    with open(path) as f:
        return [json.loads(l) for l in f if l.strip()]


def source_group(ds: str) -> str:
    for p in ("ARC-AGI-2", "ARC-AGI", "CVR", "STARE", "KiVA", "MarsVQA", "PGM", "Bongard-HOI",
              "Bongard-RWR+", "Bongard-LOGO"):
        if ds.startswith(p):
            return p
    if "RAVEN" in ds:
        return "RAVEN/" + ds.split("/")[-1]
    return ds


def family(entry) -> str:
    g = source_group(entry["data_source"])
    if g.startswith("Bongard"):
        return "concept"
    if g == "CVR":
        return "odd"
    if g.startswith("RAVEN") or g in ("PGM", "MarsVQA"):
        return "matrix"
    if g == "KiVA":
        return "kiva"
    if g.startswith("ARC"):
        return "arc"
    return "generic"  # STARE


def dev_split(entries: list[dict], n: int = 100, seed: int = 0) -> list[str]:
    """Stratified by source group, proportional with at least 1 per group."""
    by = defaultdict(list)
    for e in entries:
        by[source_group(e["data_source"])].append(str(e["problem_id"]))
    rng = random.Random(seed)
    total = len(entries)
    quota = {g: max(1, round(n * len(v) / total)) for g, v in by.items()}
    while sum(quota.values()) > n:
        g = max(quota, key=lambda k: quota[k])
        quota[g] -= 1
    while sum(quota.values()) < n:
        g = max(by, key=lambda k: len(by[k]) / quota[k])
        quota[g] += 1
    ids = []
    for g in sorted(by):
        ids += rng.sample(sorted(by[g]), quota[g])
    return sorted(ids, key=int)


# ---------------------------------------------------------------- image tools
@lru_cache(maxsize=512)
def _open(path: str) -> Image.Image:
    return Image.open(path).convert("RGB")


def grid_cells(path: str, n: int = 3) -> list[Image.Image]:
    """Crop an n x n matrix image into equal cells (RAVEN 480, PGM 500, MaRs 384 px)."""
    im = _open(path)
    W, H = im.size
    cells = []
    for r in range(n):
        for c in range(n):
            box = (round(c * W / n), round(r * H / n), round((c + 1) * W / n), round((r + 1) * H / n))
            cells.append(im.crop(box))
    return cells


def strip(images: list[Image.Image], cell: int | None = None, gap: int = 6) -> Image.Image:
    """Lay panels side by side on a white canvas, separated by black bars."""
    cell = cell or max(max(i.size) for i in images)
    tiles = []
    for im in images:
        im = im.copy()
        im.thumbnail((cell, cell))
        t = Image.new("RGB", (cell, cell), "white")
        t.paste(im, ((cell - im.width) // 2, (cell - im.height) // 2))
        tiles.append(t)
    W = len(tiles) * cell + (len(tiles) + 1) * gap
    canvas = Image.new("RGB", (W, cell + 2 * gap), "black")
    for i, t in enumerate(tiles):
        canvas.paste(t, (gap + i * (cell + gap), gap))
    return canvas


def completed_grid(path: str, option_path: str, n: int = 3) -> Image.Image:
    """The matrix with the candidate pasted into the missing (last) cell."""
    cells = grid_cells(path, n)
    cells[-1] = _open(option_path)
    cell = max(max(c.size) for c in cells[:-1])
    rows = [strip(cells[r * n:(r + 1) * n], cell) for r in range(n)]
    W = rows[0].width
    canvas = Image.new("RGB", (W, sum(r.height for r in rows)), "black")
    y = 0
    for r in rows:
        canvas.paste(r, (0, y))
        y += r.height
    return canvas


def labelled(img: Image.Image, text: str) -> Image.Image:
    """Adds a small caption bar above an image (used for option tiles)."""
    out = Image.new("RGB", (img.width, img.height + 22), "white")
    out.paste(img, (0, 22))
    ImageDraw.Draw(out).text((4, 4), text, fill="black")
    return out


def path_list(entry) -> list[str]:
    p = entry["path"]
    return [p] if isinstance(p, str) else list(p)


def abspath(root: str, rel: str) -> str:
    return os.path.join(root, rel)
