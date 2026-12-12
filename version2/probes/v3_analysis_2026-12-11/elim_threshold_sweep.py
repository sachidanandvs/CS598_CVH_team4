import json, collections, sys
D=__import__("os").environ["CS598_ROOT"] + "/version2"
sys.path.insert(0,D)
from agentic.data import source_group
dev=set(json.load(open(f"{D}/dev100_ids.json")))
R=[json.loads(l) for l in open(f"{D}/runs/full_v3/records.jsonl")]
for r in R:
    r["src"]=source_group(r["data_source"]); r["isdev"]=str(r["problem_id"]) in dev
    r["t"]=json.load(open(f"{D}/runs/full_v3/traces/{r['problem_id']}.json"))
r0=next(r for r in R if r["src"]=="Bongard-HOI")
print(json.dumps(r0["t"]["stage1"]["theories"][0])[:600])
for src in ("Bongard-HOI","Bongard-LOGO","Bongard-RWR+","ARC-AGI","ARC-AGI-2"):
    rs=[r for r in R if r["src"]==src and not r["isdev"]]
    out=[]
    nth=collections.Counter()
    for thr,need in ((0.1,1),(0.01,1),(0.001,1),(0.1,2),(0.5,1)):
        kept=0; size=0; n=0
        for r in rs:
            th=[x for x in r["t"]["stage1"]["theories"] if x.get("valid") and x.get("option_p")]
            if (thr,need)==(0.1,1): nth[min(len(th),4)]+=1
            opts=sorted({o for x in th for o in x["option_p"]}) or None
            n+=1
            if not opts: kept+=1; size+=r["n_options"]; continue
            sl=[o for o in opts if sum(x["option_p"][o]<thr for x in th)<need]
            if not sl: sl=opts
            kept+= r["gt"] in sl; size+=len(sl)
        out.append(f"thr {thr}/need {need}: gold kept {100*kept/n:.1f}, size {size/n:.1f}")
    print(f"{src:14s} n={len(rs)} #valid theories {dict(sorted(nth.items()))} | "+" | ".join(out))
