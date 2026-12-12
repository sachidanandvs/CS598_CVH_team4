"""Baseline diagnostic on VCog MaRs-480 / RAVEN-140: the direct prompt with the puzzle grid removed
(options only). Shows how much of direct's score needs no pattern at all.
    python blind_vcog.py mars480|raven140"""
import json, os, sys, collections
from concurrent.futures import ThreadPoolExecutor
C = __import__("os").environ["CS598_ROOT"]; V = C + '/version2'
sys.path.insert(0, V)
from agentic.llm import Client
from agentic.protocol import SYSTEM_PROMPT, answer_letters, gt_letter, extract_answer
HERE = os.path.dirname(os.path.abspath(__file__)); B = V + '/benches/vcog'
name = sys.argv[1]
def parts(e):
    p = [("text", f"{SYSTEM_PROMPT}\n\n{e['problem']}\n\n(The question images are not shown.)\n\nChoices:")]
    for l, o in zip(answer_letters(e), e['options']): p += [("text", f"\n{l}:"), ("image", os.path.join(B, o))]
    p.append(("text", "\n\nPlease respond with ONLY the letter of your answer (e.g., 'A', 'B', 'C', etc.)."))
    return p
c = Client(f"http://{open(C+'/server/endpoint_v2h100').read().strip()}/v1", open(C + '/server/api_key').read().strip(),
           "Qwen/Qwen3-VL-8B-Instruct", V + '/cache', tag='blind_vcog')
es = [json.loads(l) for l in open(f"{B}/{name}.jsonl")]
recs = {r['problem_id']: r for r in map(json.loads, open(f"{V}/runs/vcog_{name}_v3/records.jsonl"))}
def one(e):
    o = c.chat(parts(e), max_tokens=8, temperature=0.0, top_logprobs=20)
    return e, extract_answer(o['text'], len(e['options']))[0]
s = collections.Counter(); out = {}
with ThreadPoolExecutor(16) as ex:
    for e, a in ex.map(one, es):
        g = gt_letter(e); d = recs[e['problem_id']]['direct']['answer']; out[e['vcog_id']] = a
        s['n'] += 1; s['blind'] += a == g; s['direct'] += d == g; s['same'] += a == d; s['both'] += a == g == d
json.dump(out, open(f"{HERE}/out/blind_{name}.json", "w"))
n = s['n']; print(f"{name}: n={n} direct {100*s['direct']/n:.1f}  options-only {100*s['blind']/n:.1f}  same answer {100*s['same']/n:.1f}%  both right {100*s['both']/n:.1f}%")
