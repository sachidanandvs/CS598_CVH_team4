"""Recompute the direct answer's letter distribution for every record from the call
cache (no server traffic: every direct call is a cache hit). Used after the
letter_dist fix for ARC's '>B' tokens. python refresh_direct.py runs/<name>"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agentic.llm import Client, letter_dist
from agentic.protocol import answer_letters, protocol_parts
from agentic.data import load_bench
from run import BENCH, HERE
run = sys.argv[1]
E = {str(e["problem_id"]): e for e in load_bench(f"{BENCH}/CogSense-Bench.jsonl")}
c = Client("http://unused.invalid/v1", "", "Qwen/Qwen3-VL-8B-Instruct", HERE / "cache", tag="refresh", retries=1)
rows = [json.loads(l) for l in open(f"{run}/records.jsonl")]
n = 0
for r in rows:
    e = E[str(r["problem_id"])]
    out = c.chat(protocol_parts(e, BENCH), max_tokens=4096, temperature=0.0, top_logprobs=20)
    assert out["cached"] and out["text"] == r["direct"]["response"]
    d = letter_dist(out["logprobs"], answer_letters(e))
    n += (d is not None) and (r["direct"]["dist"] is None)
    r["direct"]["dist"] = d
with open(f"{run}/records.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")
print(f"{len(rows)} records, {n} distributions newly filled, missing now: {sum(r['direct']['dist'] is None for r in rows)}")
