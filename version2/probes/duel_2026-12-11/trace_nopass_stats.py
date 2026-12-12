import json, collections
V=__import__("os").environ["CS598_ROOT"] + '/version2'
recs=[json.loads(l) for l in open(f'{V}/runs/full_v1/records.jsonl')]
def grp(ds):
    for p in ("ARC-AGI-2","ARC-AGI","CVR","STARE","KiVA","MarsVQA","PGM","Bongard-HOI","Bongard-RWR+","Bongard-LOGO"):
        if ds.startswith(p): return p
    if "RAVEN" in ds: return "RAVEN"
    return ds
# 1. no-theory analysis: best theory's number of failing examples
H=collections.defaultdict(collections.Counter)
G=collections.defaultdict(collections.Counter)
ex=collections.defaultdict(list)
for r in recs:
    g=grp(r['data_source']); gt=r['gt']
    t=json.load(open(f"{V}/runs/full_v1/traces/{r['problem_id']}.json"))
    G[g]['gt_'+gt]+=1; G[g]['d_'+str(r['direct']['answer'])]+=1
    if t['P_loop'] is None:
        best=min((sum(p<0.5 for _,p in x['checks']) for x in t['theories']), default=-1)
        H[g][f'nopass_bestfail={best}']+=1
        H[g]['direct_ok_on_noP']+= r['direct']['answer']==gt
        if len(ex[g])<4: ex[g].append((r['problem_id'],gt,[(x['theory'],[round(p,2) for _,p in x['checks']]) for x in t['theories'][:5]]))
    else:
        th=[x for x in t['theories'] if x.get('option_p')]
        inv=t['family']=='odd'
        ok=lambda p:(p<0.5) if inv else (p>=0.5)
        passall=[L for L in th[0]['option_p'] if all(ok(x['option_p'][L]) for x in th)]
        H[g]['q_th']+=1; H[g]['gold_passall']+= gt in passall; H[g]['sum_passall']+=len(passall)
        H[g]['rand_among_passall']+= (1/len(passall) if gt in passall else 0)
        H[g]['loop_ok']+= t['loop_answer']==gt
        H[g]['loop_ok_given_goldpass']+= (t['loop_answer']==gt and gt in passall)
        H[g]['npassall=%d'%min(len(passall),4)]+=1
        if len(passall)==1: H[g]['single_ok']+= passall[0]==gt
        if len(passall)==2: H[g]['pair_has_gold']+= gt in passall
for g in sorted(H):
    print(g, dict(sorted(H[g].items())))
print()
for g in sorted(G): print(g, dict(sorted(G[g].items())))
print()
for g in ('Bongard-HOI','Bongard-RWR+','CVR','ARC-AGI-2'):
    for e in ex[g]: print(g, e)
