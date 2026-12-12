"""Clean check set for plan v5: the 247 VCog RAVEN pool items that are in neither raven_devA nor raven_devS
(and never in the 140 test items). Same format and id scheme as make_dev.py (300001 + index in the 420-item manifest)."""
import json
from pathlib import Path
C = Path(__import__("os").environ["CS598_ROOT"]); P = C / "cs598_cvh/data/processed"; B = C / "version2/benches/vcog"
key = {r["id"]: r for r in map(json.loads, open(P / "key.jsonl"))}
test = {json.loads(l)["id"] for l in open(P / "manifest_raven140.jsonl")}
used = {json.loads(l)["vcog_id"] for f in ("raven_devA.jsonl", "raven_devS.jsonl") for l in open(B / f)}
items = [json.loads(l) for l in open(P / "manifest_raven_heldout.jsonl")]
n = 0
with open(B / "raven_devC.jsonl", "w") as f:
    for i, it in enumerate(items):
        if it["id"] in used or it["id"] in test:
            continue
        gold = key[it["id"]]["gold"]; n += 1
        f.write(json.dumps({"problem_id": 300001 + i, "vcog_id": it["id"],
                            "problem": "Based on the pattern shown in the question image, which choice completes the pattern?",
                            "data_type": "image", "problem_type": "multiple choice",
                            "options": [o["image"] for o in it["options"]], "solution": f"<answer>{gold}</answer>",
                            "path": [it["grid"]], "data_source": "VCog-Bench/RAVEN/dev420",
                            "reasoning_category": "Fluid Intelligence"}) + "\n")
print(B / "raven_devC.jsonl", n, "of", len(items), "| used", len(used))
