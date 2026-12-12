import json, collections, math
V=__import__("os").environ["CS598_ROOT"] + '/version2'
recs=[json.loads(l) for l in open(f'{V}/runs/full_v1/records.jsonl')]
dev=set(json.load(open(V+'/dev100_ids.json')))
S=collections.defaultdict(collections.Counter)
for r in recs:
    gt=r['gt']; t=json.load(open(f"{V}/runs/full_v1/traces/{r['problem_id']}.json")); fam=t['family']
    inv=fam=='odd'
    th=[x for x in t['theories'] if x.get('option_p')]
    for key in (fam,'ALL',('dev' if str(r['problem_id']) in dev else 'held')):
        s=S[key]; s['n']+=1; s['direct']+=r['direct']['answer']==gt; s['pure']+= t['loop_answer']==gt
        if not th: continue
        L=list(th[0]['option_p'])
        ok=lambda p:(p<0.5) if inv else (p>=0.5)
        # S1: most selective theory first
        def npass(x): 
            k=sum(ok(p) for p in x['option_p'].values()); return k if k>=1 else 99
        best=min(th,key=lambda x:(npass(x),-x['support']))
        sc=lambda x,l:(1-x['option_p'][l]) if inv else x['option_p'][l]
        a1=max(L,key=lambda l:sc(best,l)); s['S1']+= a1==gt
        # S2: selectivity-weighted vote: each theory gives 1/npass to each passing option
        v=collections.Counter()
        for x in th:
            k=sum(ok(p) for p in x['option_p'].values())
            if k==0: continue
            for l in L:
                if ok(x['option_p'][l]): v[l]+= x['support']/k**2
        if v:
            a2=max(L,key=lambda l:(v[l], t['P_loop'][l])); s['S2']+= a2==gt
        else: s['S2']+= t['loop_answer']==gt
print(f"{'grp':8s}    n direct pure  S1(most selective theory)  S2(selectivity-weighted vote)")
for k,s in sorted(S.items()):
    n=s['n']; print(f"{k:8s} {n:4d} {100*s['direct']/n:5.1f} {100*s['pure']/n:5.1f} {100*s['S1']/n:5.1f} {100*s['S2']/n:5.1f}")
