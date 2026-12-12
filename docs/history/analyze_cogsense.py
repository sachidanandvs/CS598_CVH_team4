"""Analyse CogSense-Bench result_lvip_*.json files.

Usage: python -I analyze_cogsense.py BENCH_JSONL RESULT_JSON [RESULT_JSON ...]
"""
import collections
import json
import re
import sys

DIMS = ["Fluid Intelligence", "Crystallized Intelligence", "Visuospatial Cognition",
        "Mental Simulation", "Visual Routines"]
PAPER_BASE = dict(zip(DIMS, [31.2, 34.8, 31.0, 45.3, 40.9]))
PAPER_BASE["Overall"] = 35.5

bench = {r["problem_id"]: r for r in map(json.loads, open(sys.argv[1]))}


def gt(r):
    return re.search(r"<answer>([A-Z])</answer>", r["ground_truth"]).group(1)


def source_group(src):
    if src.startswith("HuggingFaceM4/RAVEN"):
        return "RAVEN/" + src.split("/")[-1]
    if src.startswith("CVR"):
        return "CVR"
    if src.startswith(("ARC-AGI-2", "ARC-AGI")):
        return src.split("/")[0]
    return src.split("/")[0]


def chance(rows):
    return 100 * sum(1 / len(bench[r["problem_id"]]["options"]) for r in rows) / len(rows)


for path in sys.argv[2:]:
    res = json.load(open(path))
    print(f"\n### {path}\n\nN = {len(res)}\n")
    by_dim = collections.defaultdict(list)
    for r in res:
        by_dim[r["reasoning_category"]].append(r)
    print("| Dimension | N | Acc | Paper base | Δ | Chance |")
    print("|---|---|---|---|---|---|")
    for d in DIMS + ["Overall"]:
        rows = res if d == "Overall" else by_dim[d]
        if not rows:
            continue
        acc = 100 * sum(r["is_correct"] for r in rows) / len(rows)
        print(f"| {d} | {len(rows)} | {acc:.1f} | {PAPER_BASE[d]} | {acc - PAPER_BASE[d]:+.1f} | {chance(rows):.1f} |")

    print("\n| Source | Dimension | N | Acc | Chance |")
    print("|---|---|---|---|---|")
    by_src = collections.defaultdict(list)
    for r in res:
        by_src[(r["reasoning_category"], source_group(r["data_source"]))].append(r)
    for (d, s), rows in sorted(by_src.items(), key=lambda kv: (DIMS.index(kv[0][0]), kv[0][1])):
        acc = 100 * sum(r["is_correct"] for r in rows) / len(rows)
        print(f"| {s} | {d} | {len(rows)} | {acc:.1f} | {chance(rows):.1f} |")

    errors = [r for r in res if str(r["model_response"]).startswith("ERROR")]
    bare = re.compile(r"^\s*(\(?[A-Z]\)?\.?|<answer>\s*[A-Z]\s*</answer>)\s*$")
    nonbare = [r for r in res if not errors.count(r) and not bare.match(r["model_response"] or "")]
    noext = [r for r in res if not r["extraction_success"]]
    print(f"\nErrors: {len(errors)} | non-bare replies: {len(nonbare)} | extraction failed: {len(noext)}")
    for r in nonbare[:8]:
        print(f"  - id {r['problem_id']}: extracted={r['extracted_answer']} reply={r['model_response'][:160]!r}")
    for r in errors[:5]:
        print(f"  - ERROR id {r['problem_id']}: {r['model_response'][:200]}")

    print("\nPredicted vs ground-truth letter distribution (by option count):")
    for k in sorted({len(b["options"]) for b in bench.values()}):
        rows = [r for r in res if len(bench[r["problem_id"]]["options"]) == k]
        pred = collections.Counter(r["extracted_answer"] for r in rows)
        g = collections.Counter(gt(r) for r in rows)
        letters = [chr(65 + i) for i in range(k)]
        print(f"  {k} options (n={len(rows)}): pred " + " ".join(f"{l}:{pred.get(l, 0)}" for l in letters)
              + f" none:{pred.get(None, 0)} | gt " + " ".join(f"{l}:{g.get(l, 0)}" for l in letters))
