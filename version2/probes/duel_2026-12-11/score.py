import json, sys, collections, glob
V=__import__("os").environ["CS598_ROOT"] + '/version2'
recs={r['problem_id']:r for r in map(json.loads, open(f'{V}/runs/full_v1/records.jsonl'))}
def pure(pid):
    t=json.load(open(f"{V}/runs/full_v1/traces/{pid}.json")); return t['loop_answer']
for fn in sys.argv[1:]:
    rows=[json.loads(l) for l in open(fn)]
    S=collections.defaultdict(collections.Counter)
    for r in rows:
        L=r['letters']; n=len(L); g=L.index(r['gt']); p=r['p']
        # soft score: for pair (i,j) shown in both orders, prob i wins = (p[i,j] + 1-p[j,i])/2
        w=lambda i,j:(p[f"{i},{j}"]+1-p[f"{j},{i}"])/2
        soft=[sum(w(i,j) for j in range(n) if j!=i) for i in range(n)]
        hard=[sum(w(i,j)>0.5 for j in range(n) if j!=i) for i in range(n)]
        ans=max(range(n),key=lambda i:(soft[i]))
        rank=sorted(range(n),key=lambda i:-soft[i]).index(g)
        for key in (r['src'], r['fam'].upper()+'-ALL'):
            s=S[key]; s['n']+=1; s['duel']+= ans==g; s['top2']+= rank<2
            s['direct']+= recs[r['pid']]['direct']['answer']==r['gt']; s['pure']+= pure(r['pid'])==r['gt']
            for j in range(n):
                if j!=g:
                    s['pairs']+=1; s['afc']+= w(g,j)>0.5; s['afc_1order']+= (p[f"{g},{j}"]>0.5)+(p[f"{j},{g}"]<0.5); 
            s['first']+=sum(v>0.5 for v in p.values()); s['tot']+=len(p)
            s['gold_wins_all']+= hard[g]==n-1
            s['someone_wins_all']+= max(hard)==n-1
            s['sweeper_is_gold']+= (max(hard)==n-1 and hard[g]==n-1)
    print('\n==',fn.split('/')[-1])
    print(f"{'group':22s}   n direct pure | duel top2 | 2AFC(gold vs distr, both orders) single-order | P(pick first) | sweeps: any / gold")
    for k,s in sorted(S.items()):
        n=s['n']
        print(f"{k:22s} {n:3d} {100*s['direct']/n:5.1f} {100*s['pure']/n:5.1f} | {100*s['duel']/n:5.1f} {100*s['top2']/n:5.1f} | {100*s['afc']/s['pairs']:5.1f}  {100*s['afc_1order']/(2*s['pairs']):5.1f} | {100*s['first']/s['tot']:5.1f} | {s['someone_wins_all']:3d} / {s['sweeper_is_gold']:3d}")
