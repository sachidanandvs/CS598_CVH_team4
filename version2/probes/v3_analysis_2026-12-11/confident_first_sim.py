import json, collections, sys
D=__import__("os").environ["CS598_ROOT"] + "/version2"
sys.path.insert(0,D)
from agentic.data import source_group
dev=set(json.load(open(f"{D}/dev100_ids.json")))
R=[json.loads(l) for l in open(f"{D}/runs/full_v3/records.jsonl")]
for r in R:
    r["src"]=source_group(r["data_source"]); r["isdev"]=str(r["problem_id"]) in dev
    r["t"]=json.load(open(f"{D}/runs/full_v3/traces/{r['problem_id']}.json"))
def pct(x,n): return f"{100*x/n:.1f}" if n else "-"
def rule(r):
    s=r["t"].get("stage1")
    if s and s.get("confident") and s.get("loop_answer"): return s["loop_answer"]
    return r["v3"]["answer"]
for split in ("dev","held"):
    print(split)
    T=collections.Counter()
    for src in sorted({r["src"] for r in R}):
        rs=[r for r in R if r["src"]==src and r["isdev"]==(split=="dev")]
        conf=[r for r in rs if r["t"].get("stage1") and r["t"]["stage1"].get("confident") and r["t"]["stage1"].get("loop_answer")]
        v3=sum(r["v3"]["answer"]==r["gt"] for r in rs); cf=sum(rule(r)==r["gt"] for r in rs)
        T["n"]+=len(rs); T["v3"]+=v3; T["cf"]+=cf; T["d"]+=sum(r["direct"]["answer"]==r["gt"] for r in rs)
        print(f"  {src:24s} n={len(rs):3d} v3 {pct(v3,len(rs)):>5} confident-first {pct(cf,len(rs)):>5} | confident n={len(conf)}: theory acc {pct(sum(r['t']['stage1']['loop_answer']==r['gt'] for r in conf),len(conf))}, duel acc on same {pct(sum(r['v3']['answer']==r['gt'] for r in conf),len(conf))}")
    print(f"  TOTAL n={T['n']} direct {pct(T['d'],T['n'])} v3 {pct(T['v3'],T['n'])} confident-first {pct(T['cf'],T['n'])}")
