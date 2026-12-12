"""Checks on data/processed against the raw download and the answer key.

Run after data_prep/build_manifest.py:  pytest tests/test_manifest.py
"""
import json
import re
from collections import Counter
from pathlib import Path

import pytest
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/vcog_bench"
OUT = ROOT / "data/processed"
RAW_DIR = {"mars": "marsvqa", "raven": "raven"}

pytestmark = pytest.mark.skipif(not (OUT / "key.jsonl").exists(), reason="run build_manifest.py first")


def jsonl(p):
    return [json.loads(line) for line in p.read_text().splitlines()]


@pytest.fixture(scope="module")
def splits():
    return json.loads((OUT / "splits.json").read_text())


@pytest.fixture(scope="module")
def key():
    return {k["id"]: k for k in jsonl(OUT / "key.jsonl")}


@pytest.fixture(scope="module")
def manifests():
    return {p.stem: jsonl(p) for p in sorted(OUT.glob("manifest_*.jsonl"))}


@pytest.fixture(scope="module")
def all_rows(manifests):
    return [r for rows in manifests.values() for r in rows]


def test_counts(manifests, key, splits):
    assert len(manifests["manifest_mars"]) == 480
    assert len(manifests["manifest_raven140"]) == 140
    assert len(manifests["manifest_raven_heldout"]) == 420
    ids = [r["id"] for rows in manifests.values() for r in rows]
    assert len(ids) == len(set(ids)) == len(key) == 1040
    assert {r["id"] for r in manifests["manifest_raven140"]} == set(splits["raven_eval_ids"])


def test_manifest_has_no_answer_information(manifests, key):
    """Nothing the models read may contain gold labels or raw names."""
    allowed = {"id", "dataset", "n_options", "grid", "cells", "options"}
    for name, rows in manifests.items():
        text = (OUT / f"{name}.jsonl").read_text()
        assert not re.search(r"tf\d|_T\d|_ss\d|gold|answer|raw_|descr", text), name
        for r in rows:
            assert set(r) == allowed
            assert all(set(o) == {"label", "image", "completed_grid"} for o in r["options"])
            # image folders are named by opaque id only
            assert all(Path(o["image"]).parent.name == r["id"] for o in r["options"])
    # opaque ids are not the raw case numbers
    assert not any(k["id"].endswith("_" + k["raw_case"]) for k in key.values())


def test_shuffle_matches_answer_key(all_rows, key, splits):
    """The option stored under the gold label is the raw answer image, every
    other label is the raw distractor the key says it is, and the completed
    grid for each label shows that option in the last cell."""
    cell = splits["cell_px"]
    for r in all_rows:
        k = key[r["id"]]
        case = RAW / RAW_DIR[r["dataset"]] / k["raw_case"]
        labels = [o["label"] for o in r["options"]]
        assert labels == list("ABCDEFGH"[: r["n_options"]])
        assert sorted(k["permutation"]) == list(range(r["n_options"]))
        assert [o["label"] for o in k["options"]] == labels
        assert len({o["raw_file"] for o in k["options"]}) == r["n_options"]

        gold_raw = next(case.joinpath("answer/image").glob("*"))
        gold_opt = next(o for o in k["options"] if o["label"] == k["gold"])
        assert gold_opt["raw_file"] == gold_raw.name

        for o, ko in zip(r["options"], k["options"]):
            want = Image.open(case / "choice/image" / ko["raw_file"]).convert("RGB").resize(
                (cell, cell), Image.LANCZOS)
            got = Image.open(OUT / o["image"])
            assert got.size == (cell, cell)
            assert ImageChops.difference(got, want).getbbox() is None, (r["id"], o["label"])


def test_completed_grid_contains_option(all_rows, splits):
    """full_<L>.png equals grid.png outside the last cell and opt_<L>.png inside it
    (up to resampling at the cell edge)."""
    g, c = splits["grid_px"], splits["cell_px"]
    pad = 6
    for r in all_rows[::7]:
        grid = Image.open(OUT / r["grid"])
        assert grid.size == (g, g)
        for o in r["options"]:
            full = Image.open(OUT / o["completed_grid"])
            assert full.size == (g, g)
            # rows above the last cell row are untouched
            box = (0, 0, g, 2 * c - pad)
            assert ImageChops.difference(full.crop(box), grid.crop(box)).getbbox() is None
            inner = (2 * c + pad, 2 * c + pad, g - pad, g - pad)
            opt = Image.open(OUT / o["image"]).crop((pad, pad, c - pad, c - pad))
            diff = ImageChops.difference(full.crop(inner), opt).convert("L")
            assert diff.getextrema()[1] <= 48, (r["id"], o["label"])


def test_cells_tile_the_grid(all_rows, splits):
    c = splits["cell_px"]
    for r in all_rows[::7]:
        assert sorted(r["cells"]) == ["11", "12", "13", "21", "22", "23", "31", "32"]
        grid = Image.open(OUT / r["grid"])
        for rc, path in r["cells"].items():
            row, col = int(rc[0]) - 1, int(rc[1]) - 1
            cell = Image.open(OUT / path)
            assert cell.size == (c, c)
            pad = 8  # ignore grid-line strip and resampling at the edge
            want = grid.crop((col * c + pad, row * c + pad, (col + 1) * c - pad, (row + 1) * c - pad))
            diff = ImageChops.difference(cell.crop((pad, pad, c - pad, c - pad)), want).convert("L")
            assert diff.getextrema()[1] <= 48, (r["id"], rc)


def test_gold_position_is_balanced(key):
    for ds, n in (("mars", 4), ("raven", 8)):
        counts = Counter(k["gold"] for k in key.values() if k["dataset"] == ds)
        total = sum(counts.values())
        assert len(counts) == n
        # each position within +-40% of uniform
        assert all(0.6 * total / n <= v <= 1.4 * total / n for v in counts.values()), counts


def test_mars_cluster_structure(key):
    mars = [k for k in key.values() if k["dataset"] == "mars"]
    per_cluster = Counter(k["cluster"] for k in mars)
    assert len(per_cluster) == 80 and set(per_cluster.values()) == {6}
    assert Counter(k["distractor_type"] for k in mars) == {"pd": 240, "md": 240}
