"""Answer-free item loading for model code. Never reads key.jsonl."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

CELL_ORDER = ["11", "12", "13", "21", "22", "23", "31", "32"]


@dataclass(frozen=True)
class Item:
    id: str
    dataset: str
    grid: Path
    cells: dict[str, Path]            # "11".."32" -> image
    options: dict[str, Path]          # "A".. -> option image
    completed: dict[str, Path]        # "A".. -> grid completed with that option

    @property
    def labels(self) -> list[str]:
        return list(self.options)


def load_manifest(path: Path | str, ids: set[str] | None = None, limit: int | None = None) -> list[Item]:
    path = Path(path)
    root = path.parent
    items = []
    for line in path.read_text().splitlines():
        r = json.loads(line)
        if ids is not None and r["id"] not in ids:
            continue
        items.append(Item(
            id=r["id"],
            dataset=r["dataset"],
            grid=root / r["grid"],
            cells={rc: root / r["cells"][rc] for rc in CELL_ORDER},
            options={o["label"]: root / o["image"] for o in r["options"]},
            completed={o["label"]: root / o["completed_grid"] for o in r["options"]},
        ))
    return items[:limit] if limit else items


def grid_parts(item: Item, with_cells: bool = True) -> list:
    """Message parts showing the puzzle (no options)."""
    parts: list = ["The 3x3 grid. The bottom-right cell (r3c3) is missing:", item.grid]
    if with_cells:
        parts.append("The eight visible cells, enlarged (r = row from the top, c = column from the left):")
        for rc in CELL_ORDER:
            parts += [f"Cell r{rc[0]}c{rc[1]}:", item.cells[rc]]
    return parts


def option_parts(item: Item, labels: list[str] | None = None) -> list:
    parts: list = []
    for label in labels or item.labels:
        parts += [f"Option {label}:", item.options[label]]
    return parts
