import json, math, collections, sys
D=__import__("os").environ["CS598_ROOT"] + "/version2"
sys.path.insert(0,D)
from agentic.data import source_group
dev=set(json.load(open(f"{D}/dev100_ids.json")))
R=[json.loads(l) for l in open(f"{D}/runs/full_v3/records.jsonl")]
for r in R:
    r["src"]=source_group(r["data_source"]); r["isdev"]=str(r["problem_id"]) in dev
    r["t"]=json.load(open(f"{D}/runs/full_v3/traces/{r['problem_id']}.json"))
def pct(x,n): return f"{100*x/n:.1f}" if n else "-"
def lg(p,eps=1e-9):
    p=min(max(p,eps),1-eps); return math.log(p/(1-p))
def tourn(t, mode):
    sl=t["shortlist"]; dp=t["duel_p"]
    if len(sl)<2 or not dp: return t["answer"]
    sc={o:0.0 for o in sl}
    for i,a in enumerate(sl):
        for b in sl[i+1:]:
            if f"{a}>{b}" not in dp or f"{b}>{a}" not in dp: return t["answer"]
            p,q=dp[f"{a}>{b}"],dp[f"{b}>{a}"]
            if mode=="prob": w=(p+1-q)/2
            elif mode=="logit": w=1/(1+math.exp(-(lg(p)-lg(q))/2))
            elif mode=="hard": w=0.5+0.5*((p>0.5)-(q>0.5))
            elif mode=="logit_sum": w=(lg(p)-lg(q))/2; 
            sc[a]+=w; sc[b]+=(-w if mode=="logit_sum" else 1-w)
    best=max(sc.values()); c=[o for o in sl if sc[o]==best]
    return c[0] if len(c)==1 else t["answer"]
print("== aggregator re-score (offline, same duel calls): source | split | v3 | prob | logit-avg | hard-votes | logit-sum")
for split in ("dev","held"):
    tot=collections.Counter(); N=0
    by=collections.defaultdict(lambda: collections.Counter())
    for r in R:
        if r["isdev"]!=(split=="dev"): continue
        N+=1; by[r["src"]]["n"]+=1
        for m in ("prob","logit","hard","logit_sum"):
            ok=tourn(r["t"],m)==r["gt"]; tot[m]+=ok; by[r["src"]][m]+=ok
        ok=r["v3"]["answer"]==r["gt"]; tot["v3"]+=ok; by[r["src"]]["v3"]+=ok
    for s in sorted(by):
        c=by[s]; print(f"  {s:24s} {split:5s} n={c['n']:3d} v3 {pct(c['v3'],c['n']):>5} prob {pct(c['prob'],c['n']):>5} logit {pct(c['logit'],c['n']):>5} hard {pct(c['hard'],c['n']):>5} lsum {pct(c['logit_sum'],c['n']):>5}")
    print(f"  TOTAL {split} n={N} v3 {pct(tot['v3'],N)} prob {pct(tot['prob'],N)} logit {pct(tot['logit'],N)} hard {pct(tot['hard'],N)} lsum {pct(tot['logit_sum'],N)}")
print("\n== stage-1 answer vs duel winner (families with theories), held-out")
for src in ("Bongard-HOI","Bongard-LOGO","Bongard-RWR+","ARC-AGI","ARC-AGI-2","STARE","KiVA"):
    c=collections.Counter()
    for r in R:
        if r["src"]!=src or r["isdev"]: continue
        s1=r["v3"]["stage1_answer"]; a=r["v3"]["answer"]; gt=r["gt"]
        c["n"]+=1
        if s1 is None: c["s1none"]+=1; c["s1none_v3ok"]+= a==gt; continue
        if s1==a: c["agree"]+=1; c["agree_ok"]+= a==gt
        else: c["dis"]+=1; c["dis_s1ok"]+= s1==gt; c["dis_v3ok"]+= a==gt
        c["s1ok"]+= s1==gt
    print(f"  {src:14s} n={c['n']:3d} s1 acc {pct(c['s1ok'],c['n'])} | agree {c['agree']} (acc {pct(c['agree_ok'],c['agree'])}) | disagree {c['dis']}: s1 right {c['dis_s1ok']}, duel right {c['dis_v3ok']} | no s1 answer {c['s1none']} (v3 right {c['s1none_v3ok']})")
print("\n== elimination threshold sweep (concept+arc): gold kept %, mean shortlist; ALL 1000 (stats only)")
def sweep(r, thr, need=1):
    th=[x for x in r["t"]["stage1"]["theories"] if x.get("valid") and x.get("pred")] if r["t"].get("stage1") else []
    return th
r0=next(r for r in R if r["src"]=="Bongard-HOI"); 
print("  theory keys:", list(r0["t"]["stage1"].keys()), [list(x.keys()) for x in r0["t"]["stage1"]["theories"][:1]])
