"""Control (dev-100): the paper's direct prompt asked n times with the options cyclically rotated
(each option sits in each letter slot once); letter probabilities summed per option."""
import json, os, sys, collections, math
from concurrent.futures import ThreadPoolExecutor
V=__import__("os").environ["CS598_ROOT"] + '/version2'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client, letter_dist
from agentic.protocol import protocol_parts, answer_letters, gt_letter
B=__import__("os").environ["CS598_ROOT"] + '/Cognition-MLLM/cogsense/Code/data/CogSense-Bench'
HERE=os.path.dirname(os.path.abspath(__file__))
ep=open(__import__("os").environ["CS598_ROOT"] + '/server/endpoint_v2h100').read().strip()
key=open(__import__("os").environ["CS598_ROOT"] + '/server/api_key').read().strip()
c=Client(f"http://{ep}/v1", key, "Qwen/Qwen3-VL-8B-Instruct", HERE+'/cache', tag='perm')
dev=set(json.load(open(V+'/dev100_ids.json')))
fams=sys.argv[1].split(',')
es=[e for e in D.load_bench(B+'/CogSense-Bench.jsonl') if str(e['problem_id']) in dev and D.family(e) in fams]
recs={r['problem_id']:r for r in map(json.loads, open(f'{V}/runs/full_v1/records.jsonl'))}
pool=ThreadPoolExecutor(24)
def one(e):
    L=answer_letters(e); n=len(L); g=L.index(gt_letter(e))
    futs=[]
    for r in range(n):
        e2=dict(e); e2['options']=[e['options'][(k+r)%n] for k in range(n)]   # slot k shows option (k+r)%n
        futs.append((r,pool.submit(c.chat,protocol_parts(e2,B),16,0.0,20)))
    sc=[0.0]*n; votes=[0]*n
    for r,f in futs:
        d=letter_dist(f.result()['logprobs'],L)
        if not d: continue
        for k in range(n): sc[(k+r)%n]+=d[L[k]]
        votes[(max(range(n),key=lambda k:d[L[k]])+r)%n]+=1
    return e, max(range(n),key=lambda i:sc[i])==g, max(range(n),key=lambda i:(votes[i],sc[i]))==g
S=collections.defaultdict(collections.Counter)
for e,ok,okv in map(one,es):
    for k in (D.source_group(e['data_source']), D.family(e).upper()+'-ALL'):
        s=S[k]; s['n']+=1; s['perm']+=ok; s['permvote']+=okv; s['direct']+= recs[e['problem_id']]['direct']['answer']==gt_letter(e)
print(f"{'group':22s}   n direct  rotated-direct(prob sum)  (majority vote)")
for k,s in sorted(S.items()):
    n=s['n']; print(f"{k:22s} {n:3d} {100*s['direct']/n:5.1f} {100*s['perm']/n:5.1f} {100*s['permvote']/n:5.1f}")
