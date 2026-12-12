"""Development split for plan v4 from the 420 UNUSED VCog RAVEN items (never the 140 test items).
Writes benches/vcog/raven_devA.jsonl (120 items, seed 0) in CogSense format; ids 300001 + index in the
420-item manifest, so ids are stable and later splits can exclude these."""
import json, random
from pathlib import Path
C = Path(__import__("os").environ["CS598_ROOT"]); P = C / "cs598_cvh/data/processed"
key = {r["id"]: r for r in map(json.loads, open(P / "key.jsonl"))}
test = {json.loads(l)["id"] for l in open(P / "manifest_raven140.jsonl")}
items = [json.loads(l) for l in open(P / "manifest_raven_heldout.jsonl")]
assert not test & {it["id"] for it in items}
pick = sorted(random.Random(0).sample(range(len(items)), 120))
out = C / "version2/benches/vcog/raven_devA.jsonl"
with open(out, "w") as f:
    for i in pick:
        it = items[i]; gold = key[it["id"]]["gold"]
        f.write(json.dumps({"problem_id": 300001 + i, "vcog_id": it["id"],
                            "problem": "Based on the pattern shown in the question image, which choice completes the pattern?",
                            "data_type": "image", "problem_type": "multiple choice",
                            "options": [o["image"] for o in it["options"]], "solution": f"<answer>{gold}</answer>",
                            "path": [it["grid"]], "data_source": "VCog-Bench/RAVEN/dev420",
                            "reasoning_category": "Fluid Intelligence"}) + "\n")
print(out, len(pick))
