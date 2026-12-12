"""Probe (dev Bongard-HOI): reverse verification. A Describer captions each OPTION (single image);
then every EXAMPLE (single image) picks which caption fits it best. Answer = option with most support."""
import json, math, os, sys, collections, random
from concurrent.futures import ThreadPoolExecutor
V=__import__("os").environ["CS598_ROOT"] + '/version2'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client, letter_dist
from agentic.protocol import answer_letters, gt_letter
B=__import__("os").environ["CS598_ROOT"] + '/Cognition-MLLM/cogsense/Code/data/CogSense-Bench'
HERE=os.path.dirname(os.path.abspath(__file__))
ep=open(__import__("os").environ["CS598_ROOT"] + '/server/endpoint_v2h100').read().strip()
key=open(__import__("os").environ["CS598_ROOT"] + '/server/api_key').read().strip()
c=Client(f"http://{ep}/v1", key, "Qwen/Qwen3-VL-8B-Instruct", HERE+'/cache', tag='revote')
dev=set(json.load(open(V+'/dev100_ids.json')))
es=[e for e in D.load_bench(B+'/CogSense-Bench.jsonl') if str(e['problem_id']) in dev and D.source_group(e['data_source'])=='Bongard-HOI']
recs={r['problem_id']:r for r in map(json.loads, open(f'{V}/runs/full_v1/records.jsonl'))}
pool=ThreadPoolExecutor(32)
DESC=("Describe the main human-object interaction in this image in one short phrase: what the person is doing "
      "(the action verb) with which object, e.g. 'a person riding a bicycle', 'a person washing a car', "
      "'a person standing next to a horse'. If no person interacts with an object, say what is shown. Output only the phrase.")
def one(e):
    L=answer_letters(e); n=len(L); g=gt_letter(e)
    opts=[os.path.join(B,o) for o in e['options']]; q=[os.path.join(B,p) for p in D.path_list(e)]
    caps=[f.result()['text'].strip().split('\n')[0].strip(' ."\'') for f in [pool.submit(c.chat,[("image",o),("text","\n"+DESC)],60,0.0) for o in opts]]
    orders=[list(range(n)), list(range(n))[::-1], random.Random(e['problem_id']).sample(range(n),n)]
    futs=[]
    for qi in q:
        for od in orders:
            txt="\nWhich description best matches what the person is doing in this image?\n"+"\n".join(f"{L[k]}. {caps[o]}" for k,o in enumerate(od))+"\nAnswer with ONLY the letter of the best-matching description."
            futs.append((od,pool.submit(c.chat,[("image",qi),("text",txt)],1,0.0,20)))
    score=[0.0]*n; votes=[0]*n
    for od,f in futs:
        d=letter_dist(f.result()['logprobs'],L)
        if not d: continue
        for k,o in enumerate(od): score[o]+=math.log(max(d[L[k]],1e-4))
        votes[od[max(range(n),key=lambda k:d[L[k]])]]+=1
    ans=max(range(n),key=lambda i:score[i]); rk=sorted(range(n),key=lambda i:-score[i]).index(L.index(g))
    return {"pid":e['problem_id'],"gt":g,"ans":L[ans],"rank":rk,"caps":dict(zip(L,caps)),"votes":dict(zip(L,votes)),
            "direct":recs[e['problem_id']]['direct']['answer'],"pure":json.load(open(f"{V}/runs/full_v1/traces/{e['problem_id']}.json"))['loop_answer']}
rows=[one(e) for e in es]
json.dump(rows,open(HERE+'/revote_hoi.json','w'),indent=1)
n=len(rows)
print("n",n,"direct",sum(r['direct']==r['gt'] for r in rows),"pure v1",sum(r['pure']==r['gt'] for r in rows),
      "revote",sum(r['ans']==r['gt'] for r in rows),"top2",sum(r['rank']<2 for r in rows),"calls",c.stats)
for r in rows[:6]: print(r['pid'],r['gt'],r['ans'],r['votes'],'\n   ',r['caps'])
