"""Baseline diagnostic: the paper's direct prompt with the context images removed (options only).
Tells how much of direct's score needs no pattern at all (answer-set bias)."""
import json, os, sys, collections
from concurrent.futures import ThreadPoolExecutor
V=__import__("os").environ["CS598_ROOT"] + '/version2'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client, letter_dist
from agentic.protocol import SYSTEM_PROMPT, answer_letters, gt_letter, extract_answer, option_letters
B=__import__("os").environ["CS598_ROOT"] + '/Cognition-MLLM/cogsense/Code/data/CogSense-Bench'
HERE=os.path.dirname(os.path.abspath(__file__))
def parts(e):
    L=answer_letters(e)
    p=[("text",f"{SYSTEM_PROMPT}\n\n{e['problem']}\n\n(The question images are not shown.)\n\nChoices:")]
    for l,o in zip(L,e['options']): p+=[("text",f"\n{l}:"),("image",os.path.join(B,o))]
    p.append(("text","\n\nPlease respond with ONLY the letter of your answer (e.g., 'A', 'B', 'C', etc.)."))
    return p
ep=open(__import__("os").environ["CS598_ROOT"] + '/server/endpoint_v2h100').read().strip()
key=open(__import__("os").environ["CS598_ROOT"] + '/server/api_key').read().strip()
c=Client(f"http://{ep}/v1", key, "Qwen/Qwen3-VL-8B-Instruct", HERE+'/cache', tag='blind')
fams=sys.argv[1].split(',')
es=[e for e in D.load_bench(B+'/CogSense-Bench.jsonl') if D.family(e) in fams]
recs={r['problem_id']:r for r in map(json.loads, open(f'{V}/runs/full_v1/records.jsonl'))}
def one(e):
    o=c.chat(parts(e),max_tokens=8,temperature=0.0,top_logprobs=20)
    return e, extract_answer(o['text'],len(e['options']))[0]
S=collections.defaultdict(collections.Counter)
with ThreadPoolExecutor(16) as ex:
    for e,a in ex.map(one,es):
        g=gt_letter(e); d=recs[e['problem_id']]['direct']['answer']
        for k in (D.source_group(e['data_source']),'ALL'):
            s=S[k]; s['n']+=1; s['blind']+=a==g; s['direct']+=d==g; s['same']+=a==d; s['chance']+=1/len(e['options'])
print(f"{'group':22s}   n chance direct blind  blind==direct")
for k,s in sorted(S.items()):
    n=s['n']; print(f"{k:22s} {n:4d} {100*s['chance']/n:5.1f} {100*s['direct']/n:5.1f} {100*s['blind']/n:5.1f} {100*s['same']/n:5.1f}")
