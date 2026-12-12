import json, collections, math
V=__import__("os").environ["CS598_ROOT"] + '/version2'
recs=[json.loads(l) for l in open(f'{V}/runs/full_v1/records.jsonl')]
def grp(ds):
    for p in ("ARC-AGI-2","ARC-AGI","CVR","STARE","KiVA","MarsVQA","PGM","Bongard-HOI","Bongard-RWR+","Bongard-LOGO"):
        if ds.startswith(p): return p
    if "RAVEN" in ds: return "RAVEN/"+ds.split("/")[-1]
    return ds
S=collections.defaultdict(lambda: collections.Counter())
for r in recs:
    g=grp(r['data_source']); gt=r['gt']; n=r['n_options']
    t=json.load(open(f"{V}/runs/full_v1/traces/{r['problem_id']}.json"))
    s=S[g]; s['n']+=1; s['chance']+=1/n
    s['direct']+= r['direct']['answer']==gt
    # direct rank of gold
    dd=r['direct'].get('dist')
    if dd:
        rk=sorted(dd,key=lambda k:-dd[k]).index(gt); s['d_top2']+= rk<2; s['d_top3']+=rk<3; s['d_has']+=1
    P=t['P_loop']
    if P is None: s['noP']+=1
    else:
        s['pure']+= t['loop_answer']==gt
        rk=sorted(P,key=lambda k:-P[k]).index(gt); s['l_top2']+=rk<2; s['l_top3']+=rk<3
    th=[x for x in t['theories'] if x.get('option_p')]
    inv = (t['family']=='odd')
    # selective theories: exactly one option passes
    one=[x for x in th if sum((p<0.5) if inv else (p>=0.5) for p in x['option_p'].values())==1]
    s['n_theories']+=len(t['theories']); s['n_valid']+=sum(x['valid'] for x in t['theories']); s['n_pred']+=len(th)
    s['n_one']+=len(one)
    for x in one:
        pick=[L for L,p in x['option_p'].items() if ((p<0.5) if inv else (p>=0.5))][0]
        s['one_correct']+= pick==gt
    if one: 
        s['q_has_one']+=1
        # majority vote among selective theories
        c=collections.Counter([[L for L,p in x['option_p'].items() if ((p<0.5) if inv else (p>=0.5))][0] for x in one])
        s['q_one_vote_correct']+= c.most_common(1)[0][0]==gt
        s['q_one_direct_correct']+= r['direct']['answer']==gt
    # gold passes all predicted theories? number of options passing all
    if th:
        s['q_th']+=1
        passall=[L for L in th[0]['option_p'] if all(((x['option_p'][L]<0.5) if inv else (x['option_p'][L]>=0.5)) for x in th)]
        s['gold_passall']+= gt in passall; s['n_passall']+=len(passall)
        # per theory: gold passes
        for x in th:
            s['th_gold_pass']+= ((x['option_p'][gt]<0.5) if inv else (x['option_p'][gt]>=0.5))
            s['th_npass']+= sum((p<0.5) if inv else (p>=0.5) for p in x['option_p'].values())
print(f"{'group':22s} {'n':>4s} chance direct pure  noP | d_top2 l_top2 | th/q valid/q pred/q | goldpass/th npass/th | Q w/ selective: n, acc(vote), direct-on-same | selective theory acc")
tot=collections.Counter()
for g,s in sorted(S.items()):
    tot.update(s)
for g,s in list(sorted(S.items()))+[('ALL',tot)]:
    n=s['n']
    print(f"{g:22s} {n:4d} {100*s['chance']/n:5.1f} {100*s['direct']/n:5.1f} {100*s['pure']/n:5.1f} {s['noP']:4d} | {100*s['d_top2']/max(1,s['d_has']):5.1f} {100*s['l_top2']/n:5.1f} | {s['n_theories']/n:4.1f} {s['n_valid']/n:4.1f} {s['n_pred']/n:4.1f} | {100*s['th_gold_pass']/max(1,s['n_pred']):5.1f} {s['th_npass']/max(1,s['n_pred']):4.1f} | {s['q_has_one']:4d} {100*s['q_one_vote_correct']/max(1,s['q_has_one']):5.1f} {100*s['q_one_direct_correct']/max(1,s['q_has_one']):5.1f} | {100*s['one_correct']/max(1,s['n_one']):5.1f} (n={s['n_one']})")
