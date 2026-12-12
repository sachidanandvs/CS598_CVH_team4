import json, math, collections, sys
sys.path.insert(0,__import__("os").environ["CS598_ROOT"] + "/version2")
from agentic.data import source_group
D=__import__("os").environ["CS598_ROOT"] + "/version2"
dev=set(json.load(open(f"{D}/dev100_ids.json")))
R=[json.loads(l) for l in open(f"{D}/runs/full_v3/records.jsonl")]
for r in R:
    r["data_source"]=source_group(r["data_source"]); r["isdev"]=str(r["problem_id"]) in dev
V1={}
for l in open(f"{D}/runs/full_v1/records.jsonl"):
    r=json.loads(l); V1[r["problem_id"]]=(r.get("loop") or {}).get("answer")
T={r["problem_id"]:json.load(open(f"{D}/runs/full_v3/traces/{r['problem_id']}.json")) for r in R}
def mcn(a,b):
    f=sum(1 for x,y in zip(a,b) if x and not y); k=sum(1 for x,y in zip(a,b) if y and not x)
    n=f+k; m=min(f,k)
    p=min(1.0,2*sum(math.comb(n,i) for i in range(m+1))/2**n) if n else 1.0
    return f,k,p
def pct(x,n): return f"{100*x/n:.1f}" if n else "-"
for name,sel in (("ALL",lambda r:True),("HELD",lambda r:not r["isdev"]),("DEV",lambda r:r["isdev"])):
    rs=[r for r in R if sel(r)]
    v3=[r["v3"]["answer"]==r["gt"] for r in rs]; d=[r["direct"]["answer"]==r["gt"] for r in rs]; v1=[V1.get(r["problem_id"])==r["gt"] for r in rs]
    print(name,len(rs),"direct",pct(sum(d),len(rs)),"v1",pct(sum(v1),len(rs)),"v3",pct(sum(v3),len(rs)),"v3-vs-direct fix/break/p",mcn(v3,d),"v3-vs-v1",mcn(v3,v1))
print("\n== held-out by source: n direct v1 v3 | fix break p | dev n direct v3")
srcs=sorted({(r["family"],r["data_source"]) for r in R})
def block(key):
    groups=collections.defaultdict(list)
    for r in R: groups[key(r)].append(r)
    for g in sorted(groups):
        h=[r for r in groups[g] if not r["isdev"]]; dv=[r for r in groups[g] if r["isdev"]]
        v3=[r["v3"]["answer"]==r["gt"] for r in h]; d=[r["direct"]["answer"]==r["gt"] for r in h]; v1=[V1.get(r["problem_id"])==r["gt"] for r in h]
        print(f"{str(g):38s} n={len(h):3d} direct {pct(sum(d),len(h)):>5} v1 {pct(sum(v1),len(h)):>5} v3 {pct(sum(v3),len(h)):>5} | {mcn(v3,d)[0]:3d}/{mcn(v3,d)[1]:3d} p={mcn(v3,d)[2]:.3f} | dev n={len(dv)} direct {pct(sum(r['direct']['answer']==r['gt'] for r in dv),len(dv))} v3 {pct(sum(r['v3']['answer']==r['gt'] for r in dv),len(dv))}")
block(lambda r:(r["family"],r["data_source"]))
print(); block(lambda r:r["family"])
print("\n== duel diagnostics (held-out only) per source")
for fam,src in srcs:
    rs=[r for r in R if r["data_source"]==src and not r["isdev"]]
    n=len(rs); goldin=0; top1=0; top2=0; s1=0; s1ok=0; elim_tot=0; elim_gold=0
    pair_n=0; pair_cons=0; first_win=0; g2n=0; g2ok=0; g2first=0; g2second=0; n_first=0;n_second=0
    size=collections.Counter(); size_ok=collections.Counter()
    res_n=res_ok=unres_n=unres_ok=0; modes=collections.Counter(); nodl=0
    for r in rs:
        t=T[r["problem_id"]]; gt=r["gt"]; modes[t["mode"]]+=1
        sl=t.get("shortlist") or []; rk=t.get("ranking") or []
        size[min(len(sl),8)]+=1; size_ok[min(len(sl),8)]+= t["answer"]==gt
        if gt in sl: goldin+=1
        if rk[:1]==[gt]: top1+=1
        if gt in rk[:2]: top2+=1
        el=t.get("eliminated") or {}
        elim_tot+=len(el); elim_gold+= gt in el
        if t.get("resolved"): res_n+=1; res_ok+= t["answer"]==gt
        else: unres_n+=1; unres_ok+= t["answer"]==gt
        dp=t.get("duel_p") or {}
        if not dp: nodl+=1
        seen=set()
        for k,p in dp.items():
            a,b=k.split(">")
            first_win+= p>0.5; pair_n+=1
            if (b,a) not in seen and f"{b}>{a}" in dp:
                seen.add((a,b)); q=dp[f"{b}>{a}"]
                pair_cons+= (p>0.5)!=(q>0.5)
                if gt in (a,b):
                    pg = p if a==gt else q   # gold shown first
                    ps = (1-q) if a==gt else (1-p)  # gold shown second, prob gold wins
                    g2n+=1; g2ok+= (pg+ps)/2>0.5; g2first+= pg>0.5; g2second+= ps>0.5
    npair=pair_n/2 if pair_n else 0
    print(f"{src:24s} n={n:3d} gold_in_SL {pct(goldin,n):>5} top1 {pct(top1,n):>5} top2 {pct(top2,n):>5} | elim/q {elim_tot/n:.1f} gold_elim {pct(elim_gold,n):>5} | first-pos-wins {pct(first_win,pair_n):>5} order-consistent {pct(pair_cons,npair):>5} | gold 2AFC {pct(g2ok,g2n):>5} (gold-first {pct(g2first,g2n)}, gold-second {pct(g2second,g2n)}) | resolved acc {pct(res_ok,res_n)} (n={res_n}) unresolved {pct(unres_ok,unres_n)} (n={unres_n}) | no-duel {nodl}")
    print("      modes",dict(modes)," acc by shortlist size:"," ".join(f"{k}:{size_ok[k]}/{size[k]}" for k in sorted(size)))
