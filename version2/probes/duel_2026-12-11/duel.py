"""Diagnostic probe (dev-100 only): pairwise duels between answer options.
Reads nothing but the benchmark + full_v1 traces; writes only to this scratch folder."""
import argparse, itertools, json, math, os, sys, collections
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
V=__import__("os").environ["CS598_ROOT"] + '/version2'
sys.path.insert(0, V)
from agentic import data as D
from agentic.llm import Client
from agentic.agents import Concept
from agentic.protocol import answer_letters, gt_letter
B=__import__("os").environ["CS598_ROOT"] + '/Cognition-MLLM/cogsense/Code/data/CogSense-Bench'
HERE=os.path.dirname(os.path.abspath(__file__))

def up(im, s=2):
    if isinstance(im, str): im = D._open(im)
    return im.resize((im.width*s, im.height*s), Image.BICUBIC)

def p12(lp):
    if not lp: return 0.5
    a=b=0.0
    for tok,l in lp[0]['top']:
        w=tok.strip().strip('*').strip('.')
        if w=='1': a+=math.exp(l)
        elif w=='2': b+=math.exp(l)
    return a/(a+b) if a+b>1e-9 else 0.5

ASK="\nAnswer with a single digit: 1 or 2."
def best_theory(pid):
    t=json.load(open(f"{V}/runs/full_v1/traces/{pid}.json"))
    th=sorted(t['theories'], key=lambda x:-x['support'])
    return th[0]['theory'] if th else None

def build(e, variant):
    fam=D.family(e); root=B
    q=[D.abspath(root,p) for p in D.path_list(e)]
    opts=[D.abspath(root,o) for o in e['options']]
    if fam=='concept':
        hint=Concept.HINT.get(D.source_group(e['data_source']),'')
        pre=[("text","Here are 6 example images that all share one specific concept.\n")]
        for i,p in enumerate(q): pre+=[("text",f"\nExample {i+1}:"),("image",p)]
        pre.append(("text",f"\n\n{hint}"))
        if variant=='theory':
            th=best_theory(e['problem_id'])
            if th: pre.append(("text",f"\nA first guess at the shared concept (it may be imprecise): \"{th}\"."))
        def f(a,b):
            return pre+[("text","\n\nTwo candidate images follow. Exactly one of them shows the same concept as the examples.\nCandidate 1:"),("image",opts[a]),
                        ("text","\nCandidate 2:"),("image",opts[b]),
                        ("text","\nWhich candidate shows the same concept as the 6 examples?"+ASK)]
        return f
    if fam=='matrix':
        cells=D.grid_cells(q[0]); cell=max(cells[0].size)
        if variant=='contrast':
            r1=up(D.strip(cells[0:3],cell)); r2=up(D.strip(cells[3:6],cell))
            def f(a,b):
                pair=up(D.strip([D._open(opts[a]),D._open(opts[b])],cell))
                d=CL.chat([("text","Two panels side by side: panel 1 (left) and panel 2 (right).\n"),("image",pair),
                           ("text","\nIn ONE short sentence, state the visible difference between panel 1 and panel 2 "
                                   "(shape type, size, shade/colour, number of shapes, position, lines). "
                                   "Example: 'The shape in panel 2 is darker than in panel 1.'")],max_tokens=60,temperature=0.0)['text'].strip().split('\n')[0]
                v1=up(D.strip(cells[6:8]+[D._open(opts[a])],cell)); v2=up(D.strip(cells[6:8]+[D._open(opts[b])],cell))
                return [("text","A 3x3 visual puzzle. Rows 1 and 2 follow the same rules from left to right.\nRow 1:"),("image",r1),
                        ("text","\nRow 2:"),("image",r2),
                        ("text","\n\nTwo versions of row 3 follow; they differ only in the last panel. Exactly one version follows the same rules as rows 1 and 2.\nVersion 1:"),("image",v1),
                        ("text","\nVersion 2:"),("image",v2),
                        ("text",f"\nDifference between the two last panels (panel 1 = version 1, panel 2 = version 2): {d}\n"
                                "Look at how that attribute behaves across rows 1 and 2, then decide.\n"
                                "Which version of row 3 follows the same rules as rows 1 and 2?"+ASK)]
            return f
        if variant=='rows':
            r1=up(D.strip(cells[0:3],cell)); r2=up(D.strip(cells[3:6],cell))
            def f(a,b):
                v1=up(D.strip(cells[6:8]+[D._open(opts[a])],cell)); v2=up(D.strip(cells[6:8]+[D._open(opts[b])],cell))
                return [("text","A 3x3 visual puzzle. Rows 1 and 2 follow the same rules from left to right.\nRow 1:"),("image",r1),
                        ("text","\nRow 2:"),("image",r2),
                        ("text","\n\nTwo versions of row 3 follow; they differ only in the last panel. Exactly one version follows the same rules as rows 1 and 2.\nVersion 1:"),("image",v1),
                        ("text","\nVersion 2:"),("image",v2),
                        ("text","\nWhich version of row 3 follows the same rules as rows 1 and 2?"+ASK)]
            return f
        g=up(q[0])
        def f(a,b):
            return [("text","This is a 3x3 visual puzzle; the bottom-right panel is missing (shown blank or black).\n"),("image",g),
                    ("text","\n\nTwo candidates for the missing panel follow. Exactly one of them completes the puzzle so that row 3 follows the same rules as rows 1 and 2.\nCandidate 1:"),("image",up(opts[a])),
                    ("text","\nCandidate 2:"),("image",up(opts[b])),
                    ("text","\nWhich candidate correctly completes the puzzle?"+ASK)]
        return f
    if fam=='arc':
        pre=[("text","These input -> output grid pairs all follow one transformation rule.\n")]
        for i,p in enumerate(e['pattern']):
            pre+=[("text",f"\nExample {i+1} input:"),("image",D.abspath(root,p['before_image_path'])),("text","Output:"),("image",D.abspath(root,p['after_image_path']))]
        def f(a,b):
            return pre+[("text","\n\nTwo candidate outputs for a NEW input (not shown) follow. Exactly one is a correct output of the rule.\nCandidate 1:"),("image",opts[a]),
                        ("text","\nCandidate 2:"),("image",opts[b]),("text","\nWhich candidate is the correct output?"+ASK)]
        return f
    return None

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--fams',default='concept,matrix,arc'); ap.add_argument('--variant',default='plain')
    ap.add_argument('--workers',type=int,default=48); ap.add_argument('--limit',type=int,default=None)
    a=ap.parse_args()
    ep=open(__import__("os").environ["CS598_ROOT"] + '/server/endpoint_v2h100').read().strip()
    key=open(__import__("os").environ["CS598_ROOT"] + '/server/api_key').read().strip()
    global CL
    c=CL=Client(f"http://{ep}/v1", key, "Qwen/Qwen3-VL-8B-Instruct", HERE+'/cache', tag='duel'+a.variant+a.fams[:3])
    dev=set(json.load(open(V+'/dev100_ids.json')))
    es=[e for e in D.load_bench(B+'/CogSense-Bench.jsonl') if str(e['problem_id']) in dev and D.family(e) in a.fams.split(',')]
    if a.limit: es=es[:a.limit]
    out=open(f"{HERE}/duel_{a.variant}_{a.fams.replace(',','-')}.jsonl",'w')
    pool=ThreadPoolExecutor(a.workers)
    def one(e):
        f=build(e,a.variant); L=answer_letters(e); n=len(L)
        jobs=[(i,j) for i in range(n) for j in range(n) if i!=j]
        res={}
        futs={(i,j):pool.submit(lambda ij=(i,j): c.chat(f(*ij),max_tokens=1,temperature=0.0,top_logprobs=20)) for i,j in jobs}
        for ij,fu in futs.items(): res[ij]=p12(fu.result()['logprobs'])
        return {"pid":e['problem_id'],"src":D.source_group(e['data_source']),"fam":D.family(e),"gt":gt_letter(e),"letters":L,
                "p":{f"{i},{j}":res[(i,j)] for i,j in jobs}}
    with ThreadPoolExecutor(6) as qp:
        for k,r in enumerate(qp.map(one, es)):
            out.write(json.dumps(r)+"\n"); out.flush()
            print(k+1,len(es),r['pid'],r['src'],c.stats,flush=True)
if __name__=='__main__': main()
