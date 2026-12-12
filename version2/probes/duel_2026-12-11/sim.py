import json, sys, random, collections, itertools
V=__import__("os").environ["CS598_ROOT"] + '/version2'
def load(fn): return [json.loads(l) for l in open(fn)]
def W(r):
    p=r['p']; return lambda i,j:(p[f"{i},{j}"]+1-p[f"{j},{i}"])/2
def rr(r, pool):
    w=W(r); return max(pool,key=lambda i:sum(w(i,j) for j in pool if j!=i))
def knock(r, order):
    w=W(r); cur=list(order); duels=0
    while len(cur)>1:
        nxt=[]
        for a,b in zip(cur[::2],cur[1::2]):
            nxt.append(a if w(a,b)>=0.5 else b); duels+=1
        if len(cur)%2: nxt.append(cur[-1])
        cur=nxt
    return cur[0], duels
def shortlist(r, thr):
    """options that no v1 theory clearly rejects (P(yes) < thr under a valid theory)."""
    t=json.load(open(f"{V}/runs/full_v1/traces/{r['pid']}.json")); n=len(r['letters'])
    th=[x for x in t['theories'] if x.get('option_p')]
    if not th: return list(range(n))
    keep=[i for i,L in enumerate(r['letters']) if all(x['option_p'][L]>=thr for x in th)]
    return keep if keep else list(range(n))
for fn in sys.argv[1:]:
    rows=load(fn); n=len(rows); out=collections.Counter(); duels=collections.Counter()
    for r in rows:
        m=len(r['letters']); g=r['letters'].index(r['gt'])
        out['round-robin all (56 calls)']+= rr(r,range(m))==g
        acc=0;T=200
        for s in range(T):
            o=list(range(m)); random.Random(s*1000+r['pid']).shuffle(o); a,d=knock(r,o); acc+= a==g
        out['knockout, random bracket (14 calls)']+=acc/T
        for thr in (0.5,0.1,0.01):
            sl=shortlist(r,thr); out[f'v1 theories eliminate (P<{thr}) -> round-robin']+= rr(r,sl)==g
            duels[f'v1 theories eliminate (P<{thr}) -> round-robin']+= len(sl)*(len(sl)-1)
            out[f'  gold kept in shortlist (P<{thr})']+= g in sl
    print('\n==',fn,'n',n)
    for k,v in out.items(): print(f"  {k:55s} {100*v/n:5.1f}" + (f"   duel calls/q {duels[k]/n:4.1f}" if k in duels else ''))
