"""Convert the team's VCog-Bench manifests (cs598_cvh/data/processed) into the CogSense-Bench
jsonl format that version2/run.py reads. No images are changed: paths point at the team's
prepared 672 px grids and 224 px option panels, in the team's seeded option order.

    python benches/vcog/build_vcog_bench.py

Writes mars480.jsonl and raven140.jsonl next to this file. Problem ids start at 100001 (MaRs)
and 200001 (RAVEN) so they never collide with CogSense ids (1-1000) or its dev-100 split.
The question sentence is the one CogSense-Bench uses for the same puzzle type.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROC = HERE.parents[2] / "cs598_cvh" / "data" / "processed"
key = {r["id"]: r for r in map(json.loads, open(PROC / "key.jsonl"))}
SPEC = [
    ("manifest_mars.jsonl", "mars480.jsonl", 100001, "MarsVQA/VCog-Bench",
     "Based on the pattern shown in the question image, which option completes the sequence?"),
    ("manifest_raven140.jsonl", "raven140.jsonl", 200001, "VCog-Bench/RAVEN/vcog140",
     "Based on the pattern shown in the question image, which choice completes the pattern?"),
]
for src, dst, base, source, problem in SPEC:
    items = [json.loads(l) for l in open(PROC / src)]
    with open(HERE / dst, "w") as f:
        for i, it in enumerate(items):
            labels = [o["label"] for o in it["options"]]
            assert labels == list("ABCDEFGH")[:len(labels)], it["id"]
            gold = key[it["id"]]["gold"]
            assert gold in labels
            f.write(json.dumps({
                "problem_id": base + i, "vcog_id": it["id"], "problem": problem,
                "data_type": "image", "problem_type": "multiple choice",
                "options": [o["image"] for o in it["options"]],
                "solution": f"<answer>{gold}</answer>", "path": [it["grid"]],
                "data_source": source, "reasoning_category": "Fluid Intelligence"}) + "\n")
    print(dst, len(items))
