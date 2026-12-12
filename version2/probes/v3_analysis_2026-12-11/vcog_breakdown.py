import json, math, collections, sys
C=__import__("os").environ["CS598_ROOT"]
V=C+"/version2"; T=C+"/cs598_cvh"
key={r["id"]:r for r in map(json.loads,open(T+"/data/processed/key.jsonl"))}
def mcn(a,b):
    f=sum(1 for x,y in zip(a,b) if x and not y); k=sum(1 for x,y in zip(a,b) if y and not x)
    n=f+k; m=min(f,k); p=min(1.0,2*sum(math.comb(n,i) for i in range(m+1))/2**n) if n else 1.0
    return f,k,round(p,4)
def pct(x,n): return f"{100*x/n:.1f}" if n else "-"
for name,bench,run,trun in (("MaRs-VQA","mars480","vcog_mars480_v3","vcog_mars480_direct"),("RAVEN-140","raven140","vcog_raven140_v3","vcog_raven140_direct")):
    ent={e["problem_id"]:e for e in map(json.loads,open(f"{V}/benches/vcog/{bench}.jsonl"))}
    R=[json.loads(l) for l in open(f"{V}/runs/{run}/records.jsonl")]
    td={r["id"]:r["pred"] for r in map(json.loads,open(f"{T}/runs/{trun}/preds_direct.jsonl"))}
    n=len(R); v3=[r["v3"]["answer"]==r["gt"] for r in R]; d=[r["direct"]["answer"]==r["gt"] for r in R]
    t=[td[ent[r["problem_id"]]["vcog_id"]]==r["gt"] for r in R]
    print(f"\n#### {name} n={n}: paper-prompt direct {pct(sum(d),n)}  team direct {pct(sum(t),n)}  v3 {pct(sum(v3),n)}")
    print("  v3 vs paper direct (fix,break,p):",mcn(v3,d),"  v3 vs team direct:",mcn(v3,t),"  team vs paper direct:",mcn(t,d))
    print("  answer letter dist  gold:",dict(sorted(collections.Counter(r['gt'] for r in R).items())))
    print("                     direct:",dict(sorted(collections.Counter(str(r['direct']['answer']) for r in R).items())))
    print("                     team direct:",dict(sorted(collections.Counter(str(td[ent[r['problem_id']]['vcog_id']]) for r in R).items())))
    print("                     v3:",dict(sorted(collections.Counter(r['v3']['answer'] for r in R).items())))
    g2n=g2ok=gf=gs=pn=fw=cons=np_=top2=0; rank=collections.Counter()
    bytype=collections.defaultdict(lambda:[0,0,0,0])
    for r in R:
        tr=json.load(open(f"{V}/runs/{run}/traces/{r['problem_id']}.json")); dp=tr["duel_p"]; gt=r["gt"]
        rk=tr["ranking"]; rank[rk.index(gt)+1]+=1; top2+= gt in rk[:2]
        k=key[ent[r["problem_id"]]["vcog_id"]]; ty=k.get("distractor_type") or "-"
        b=bytype[ty]; b[0]+=1; b[1]+=r["direct"]["answer"]==gt; b[2]+=td[k["id"]]==gt; b[3]+=r["v3"]["answer"]==gt
        seen=set()
        for kk,p in dp.items():
            a,bb=kk.split(">"); pn+=1; fw+=p>0.5
            if (bb,a) in seen: continue
            seen.add((a,bb)); q=dp[f"{bb}>{a}"]; np_+=1; cons+=(p>0.5)!=(q>0.5)
            if gt in (a,bb):
                pg=p if a==gt else q; ps=(1-q) if a==gt else (1-p)
                g2n+=1; g2ok+=(pg+ps)/2>0.5; gf+=pg>0.5; gs+=ps>0.5
    print(f"  Judge: gold wins pair {pct(g2ok,g2n)} (gold first {pct(gf,g2n)}, gold second {pct(gs,g2n)}); first-shown wins {pct(fw,pn)}; orders agree {pct(cons,np_)}; gold top-2 {pct(top2,n)}; gold rank dist {dict(sorted(rank.items()))}")
    for ty,b in sorted(bytype.items()): print(f"  type {ty}: n={b[0]} direct {pct(b[1],b[0])} team direct {pct(b[2],b[0])} v3 {pct(b[3],b[0])}")
