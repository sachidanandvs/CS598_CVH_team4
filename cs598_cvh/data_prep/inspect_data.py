"""Audit the raw VCog-Bench download (MaRs-VQA and RAVEN subsets).

Prints, per subset: case count, folder/file templates, image sizes and modes,
annotation.json structure, how the gold answer is encoded, and (MaRs-VQA) the
source-puzzle / variant structure recoverable from the MaRs-IB filenames.

Usage: python data_prep/inspect_data.py [--raw data/raw/vcog_bench]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

MARS_RE = re.compile(
    r"^tf(?P<form>\d+)_(?P<item>\d+)_(?P<role>M|T\d)_ss(?P<ss>\d+)(?:_(?P<dist>[a-z]+))?\.jpe?g$"
)


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def files_of(case: Path) -> list[Path]:
    return sorted(p for p in case.rglob("*") if p.is_file() and p.name != ".DS_Store")


def generic_summary(root: Path) -> None:
    cases = sorted(p for p in root.iterdir() if p.is_dir())
    print(f"cases: {len(cases)}")
    layouts: Counter = Counter()
    sizes: dict[str, Counter] = defaultdict(Counter)
    for case in cases:
        per_dir: Counter = Counter()
        for f in files_of(case):
            rel_dir = str(f.parent.relative_to(case))
            per_dir[f"{rel_dir}/*{f.suffix}"] += 1
            if f.suffix.lower() in {".jpeg", ".jpg", ".png"}:
                with Image.open(f) as im:
                    sizes[rel_dir][(im.size, im.mode)] += 1
        layouts[tuple(sorted(per_dir.items()))] += 1
    print("layouts (files per folder -> number of cases):")
    for layout, n in layouts.most_common():
        print(f"  {n:4d} cases: {dict(layout)}")
    print("image sizes/modes per folder:")
    for d, c in sorted(sizes.items()):
        print(f"  {d}: {dict(c)}")


def annotation_summary(root: Path) -> None:
    shapes: Counter = Counter()
    example = None
    for ann in sorted(root.glob("*/choice/text/annotation.json")):
        data = json.loads(ann.read_text())
        if isinstance(data, dict):
            vt = Counter(type(v).__name__ for v in data.values())
            shapes[("dict", len(data), tuple(sorted(vt.items())))] += 1
        else:
            shapes[(type(data).__name__, len(data), ())] += 1
        example = example or (ann, data)
    print("annotation.json shapes (type, n_keys, value types -> cases):")
    for s, n in shapes.most_common():
        print(f"  {n:4d}: {s}")
    if example:
        print(f"example ({example[0].parent.parent.parent.name}):")
        print("  " + json.dumps(example[1], indent=2)[:1200].replace("\n", "\n  "))


def inspect_mars(root: Path) -> None:
    print("\n===== MaRs-VQA =====")
    generic_summary(root)
    annotation_summary(root)

    cases = sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: int(p.name))
    bad_names, gold_roles, dist_types = [], Counter(), Counter()
    choice_roles: Counter = Counter()
    by_item: dict[int, list] = defaultdict(list)
    variant_keys: Counter = Counter()
    ann_key_mismatch = gold_not_in_choice = gold_bytes_differ = 0
    q_hashes: Counter = Counter()
    for case in cases:
        q = list((case / "question/image").glob("*"))
        a = list((case / "answer/image").glob("*"))
        ch = sorted((case / "choice/image").glob("*"))
        chx = sorted((case / "choiceX/image").glob("*"))
        names = [p.name for p in q + a + ch + chx]
        parsed = {n: MARS_RE.match(n) for n in names}
        bad_names += [f"{case.name}/{n}" for n, m in parsed.items() if not m]
        if len(q) != 1 or len(a) != 1 or not parsed[q[0].name] or not parsed[a[0].name]:
            print(f"  !! irregular case {case.name}: q={len(q)} a={len(a)}")
            continue
        mq, ma = parsed[q[0].name], parsed[a[0].name]
        gold_roles[ma["role"]] += 1
        dist_types[ma["dist"]] += 1
        choice_roles[tuple(parsed[p.name]["role"] for p in ch if parsed[p.name])] += 1
        if a[0].name not in {p.name for p in ch}:
            gold_not_in_choice += 1
        elif md5(a[0]) != md5(case / "choice/image" / a[0].name):
            gold_bytes_differ += 1
        ann = json.loads((case / "choice/text/annotation.json").read_text())
        if set(ann) != {p.name for p in ch} or {p.name for p in ch} != {p.name for p in chx}:
            ann_key_mismatch += 1
        key = (int(mq["form"]), int(mq["item"]), int(mq["ss"]), ma["dist"])
        variant_keys[key] += 1
        by_item[int(mq["item"])].append(key)
        q_hashes[md5(q[0])] += 1

    print(f"filenames not matching MaRs-IB pattern: {len(bad_names)} {bad_names[:5]}")
    print(f"gold (answer/) role: {dict(gold_roles)}   <- filename leaks the answer if always T1")
    print(f"choice role sets: {dict(choice_roles)}")
    print(f"distractor-type suffix: {dict(dist_types)}")
    print(f"gold file missing from choice/: {gold_not_in_choice}; present but bytes differ: {gold_bytes_differ}")
    print(f"cases where annotation keys / choice / choiceX names disagree: {ann_key_mismatch}")
    print(f"distinct (form,item,shape_set,dist) keys: {len(variant_keys)}; duplicated keys: "
          f"{sum(1 for v in variant_keys.values() if v > 1)}")
    print(f"distinct question images (md5): {len(q_hashes)}; reused by >1 case: "
          f"{sum(1 for v in q_hashes.values() if v > 1)}")
    print(f"distinct source items (item number): {len(by_item)}; "
          f"range {min(by_item)}..{max(by_item)}")
    print(f"variants per source item: {dict(sorted(Counter(len(v) for v in by_item.values()).items()))}")
    print(f"forms: {dict(Counter(k[0] for k in variant_keys))}")
    print(f"shape sets: {dict(Counter(k[2] for k in variant_keys))}")
    # does item number alone identify a puzzle, or item within form?
    forms_per_item = Counter(len({k[0] for k in v}) for v in by_item.values())
    print(f"number of forms each item number appears in: {dict(forms_per_item)}")


def inspect_raven(root: Path) -> None:
    print("\n===== RAVEN =====")
    generic_summary(root)
    annotation_summary(root)
    cases = sorted(p for p in root.iterdir() if p.is_dir())
    print(f"case name examples: {[c.name for c in cases[:6]]}")
    prefixes = Counter(re.sub(r"[_\-]?\d+.*$", "", c.name) for c in cases)
    print(f"case-name prefixes: {dict(prefixes.most_common(12))}")
    ans_names: Counter = Counter()
    match: Counter = Counter()
    for case in cases:
        a = list((case / "answer/image").glob("*"))
        ch = sorted((case / "choice/image").glob("*"))
        if len(a) != 1:
            match["answer count != 1"] += 1
            continue
        ans_names[a[0].name] += 1
        h = md5(a[0])
        same = [p.name for p in ch if md5(p) == h]
        if a[0].name in {p.name for p in ch}:
            match["name in choice/" + ("" if a[0].name in same else " (bytes differ)")] += 1
        elif same:
            match["bytes match a choice (name differs)"] += 1
        else:
            match["no name or byte match"] += 1
    print(f"answer filename distribution: {dict(sorted(ans_names.items()))}")
    print(f"how answer/ maps to choice/: {dict(match)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", type=Path, default=Path("data/raw/vcog_bench"))
    args = ap.parse_args()
    if (args.raw / "marsvqa").is_dir():
        inspect_mars(args.raw / "marsvqa")
    if (args.raw / "raven").is_dir():
        inspect_raven(args.raw / "raven")


if __name__ == "__main__":
    main()
