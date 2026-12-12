"""Score a run: python score.py runs/<name> [--out report.md]

Decision rules compared (all from the same records, no extra model calls):
  direct    B0: paper protocol, greedy (vLLM)
  loop      argmax of the loop's option probabilities (direct answer only if no theory survived)
  gated     loop answer when the controller stopped confident, otherwise the direct answer
  fusion    argmax P_loop(o) * P_direct(o)  (P_direct from the direct call's letter logprobs)
  filter    [defined AFTER looking at dev-100] the loop only eliminates: candidates are the
            options that pass every final surviving theory (odd-one-out: the option a
            surviving rule singles out); the direct answer's probabilities pick among them.
            No candidates / no survivors -> direct answer.
Also writes result_lvip-format JSON per rule (same fields as eval_lvip) so
session_logs/analyze_cogsense.py works on them.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agentic.data import source_group  # noqa: E402

HERE = Path(__file__).resolve().parent
DIMS = ["Fluid Intelligence", "Crystallized Intelligence", "Visuospatial Cognition",
        "Mental Simulation", "Visual Routines"]
PAPER = {"Fluid Intelligence": 31.2, "Crystallized Intelligence": 34.8, "Visuospatial Cognition": 31.0,
         "Mental Simulation": 45.3, "Visual Routines": 40.9, "Overall": 35.5}


def filter_answer(r, trace) -> str | None:
    d = r["direct"]
    final = set(trace["rounds"][-1]["survivors"]) if trace["rounds"] else set()
    alive = [t for t in trace["theories"] if t["theory"] in final and t["option_p"]]
    if not alive or not d.get("dist"):
        return d["answer"]
    letters = list(alive[0]["option_p"])
    if r["family"] == "odd":
        cand = {min(t["option_p"], key=t["option_p"].get) for t in alive}
    else:
        cand = {L for L in letters if all(t["option_p"][L] >= 0.5 for t in alive)}
    if not cand:
        return d["answer"]
    return max(sorted(cand), key=lambda L: d["dist"].get(L, 0.0))  # sorted: deterministic ties


def rules(r, trace=None) -> dict[str, str | None]:
    d = r["direct"]
    out = {"direct": d["answer"]}
    if r.get("v3"):
        out["v3"] = r["v3"]["answer"]                       # agents only, never direct
        out["v3_no_round2"] = r["v3"]["answer_before_round2"]
        if r["v3"]["stage1_answer"]:
            out["stage1_theories"] = r["v3"]["stage1_answer"]
    lp = r.get("loop")
    if lp is None:
        return out
    out["loop"] = lp["answer"] or d["answer"]
    out["gated"] = lp["answer"] if (lp["confident"] and lp["answer"]) else d["answer"]
    if lp["P"] and d.get("dist"):
        f = {L: lp["P"][L] * d["dist"].get(L, 1e-6) for L in lp["P"]}
        out["fusion"] = max(f, key=f.get)
    elif lp["P"]:
        out["fusion"] = lp["answer"]
    else:
        out["fusion"] = d["answer"]
    if trace is not None:
        out["filter"] = filter_answer(r, trace)
    return out


def acc(rows, rule):
    rows = [r for r in rows if rule in r["_ans"]]
    if not rows:
        return float("nan"), 0
    return 100 * sum(r["_ans"][rule] == r["gt"] for r in rows) / len(rows), len(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    args = ap.parse_args()
    run = Path(args.run)
    recs = {}
    for line in open(run / "records.jsonl"):
        r = json.loads(line)
        recs[str(r["problem_id"])] = r  # last write wins
    rows = list(recs.values())
    cfg_path = run / "config.json"
    bench = (json.loads(cfg_path.read_text()).get("bench") if cfg_path.exists() else None) or "CogSense-Bench.jsonl"
    cogsense = bench == "CogSense-Bench.jsonl"   # paper numbers and the dev-100 split apply only to CogSense-Bench
    dev = set(json.loads((HERE / "dev100_ids.json").read_text()))
    for r in rows:
        tp = run / "traces" / f"{r['problem_id']}.json"
        r["_ans"] = rules(r, json.loads(tp.read_text()) if (r.get("loop") and tp.exists()) else None)
        r["_dev"] = cogsense and str(r["problem_id"]) in dev
    names = [n for n in ("direct", "v3", "v3_no_round2", "loop", "gated", "fusion", "filter") if any(n in r["_ans"] for r in rows)]
    L = []
    L.append(f"# {run.name}: {len(rows)} items\n")
    L.append("## Overall (accuracy %)\n")
    L.append("| Rule | All | dev-100 part | held-out part |")
    L.append("|---|---|---|---|")
    for n in names:
        a, k = acc(rows, n)
        ad, kd = acc([r for r in rows if r["_dev"]], n)
        ah, kh = acc([r for r in rows if not r["_dev"]], n)
        L.append(f"| {n} | {a:.1f} (n={k}) | {ad:.1f} (n={kd}) | {ah:.1f} (n={kh}) |")

    L.append("\n## By dimension\n")
    L.append("| Dimension | N | paper greedy | " + " | ".join(names) + " |")
    L.append("|---|---|---|" + "---|" * len(names))
    for dim in DIMS + ["Overall"]:
        rs = rows if dim == "Overall" else [r for r in rows if r["reasoning_category"] == dim]
        if rs:
            L.append(f"| {dim} | {len(rs)} | {PAPER[dim] if cogsense else '-'} | " + " | ".join(f"{acc(rs, n)[0]:.1f}" for n in names) + " |")

    L.append("\n## By source\n")
    L.append("| Source | Family | N | " + " | ".join(names) + " |")
    L.append("|---|---|---|" + "---|" * len(names))
    by = defaultdict(list)
    for r in rows:
        by[(r["family"], source_group(r["data_source"]))].append(r)
    for (fam, src), rs in sorted(by.items()):
        L.append(f"| {src} | {fam} | {len(rs)} | " + " | ".join(f"{acc(rs, n)[0]:.1f}" for n in names) + " |")

    v3 = [r for r in rows if r.get("v3")]
    if v3:
        L.append("\n## v3 behaviour (agents only)\n")
        for n in ("v3", "v3_no_round2"):
            w = sum(r["_ans"][n] == r["gt"] and r["_ans"]["direct"] != r["gt"] for r in v3)
            l_ = sum(r["_ans"][n] != r["gt"] and r["_ans"]["direct"] == r["gt"] for r in v3)
            k = min(w, l_)
            pv = min(1.0, 2 * sum(math.comb(w + l_, i) for i in range(k + 1)) / 2 ** (w + l_)) if w + l_ else 1.0
            L.append(f"- {n} vs direct: fixes {w}, breaks {l_}, exact McNemar p = {pv:.3f}")
        L.append("\n| Family | N | direct | v3 | v3 no round 2 | theories alone (stage 1) | shortlist size | gold in shortlist % | resolved % | round 2 ran / decided / changed answer | calls/q | prompt tok/q | sec/q |")
        L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        byf = defaultdict(list)
        for r in v3:
            byf[r["family"]].append(r)
        for fam, rs in sorted(byf.items()) + [("ALL", v3)]:
            n = len(rs)
            m = lambda key: sum(r["v3"][key] for r in rs) / n  # noqa: E731
            s1 = [r for r in rs if "stage1_theories" in r["_ans"]]
            s1acc = f"{100*sum(r['_ans']['stage1_theories'] == r['gt'] for r in s1)/n:.1f}" if s1 else "-"
            r2 = [r for r in rs if r["v3"]["round2_ran"]]
            L.append(f"| {fam} | {n} | {acc(rs, 'direct')[0]:.1f} | {acc(rs, 'v3')[0]:.1f} | {acc(rs, 'v3_no_round2')[0]:.1f} | {s1acc} | "
                     f"{m('n_shortlist'):.1f} | {100*m('gold_in_shortlist'):.0f} | {100*m('resolved'):.0f} | "
                     f"{len(r2)} / {sum(bool(r['v3']['round2']) for r in r2)} / {sum(r['v3']['answer'] != r['v3']['answer_before_round2'] for r in r2)} | "
                     f"{m('calls'):.0f} | {m('pt')/1000:.1f}k | {sum(r['sec'] for r in rs)/n:.0f} |")
    loops = [r for r in rows if r.get("loop")]
    if loops:
        L.append("\n## Loop behaviour\n")
        conf = [r for r in loops if r["loop"]["confident"]]
        nans = [r for r in loops if not r["loop"]["answer"]]
        L.append(f"- confident stop: {len(conf)}/{len(loops)} ({100*len(conf)/len(loops):.0f}%); "
                 f"loop accuracy when confident {acc(conf, 'loop')[0]:.1f}, direct accuracy on the same items {acc(conf, 'direct')[0]:.1f}")
        rest = [r for r in loops if not r["loop"]["confident"]]
        L.append(f"- not confident: {len(rest)}; loop accuracy {acc(rest, 'loop')[0]:.1f}, direct {acc(rest, 'direct')[0]:.1f}")
        L.append(f"- no surviving theory (fell back to direct): {len(nans)}")
        sr = defaultdict(int)
        for r in loops:
            sr[r["loop"]["stop_round"] or "budget"] += 1
        L.append(f"- stop round histogram: {dict(sr)}")
        L.append("\n| Family | N | confident % | conf. loop acc | theories/q | valid/q | calls/q | prompt tok/q | gen tok/q | sec/q |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        byf = defaultdict(list)
        for r in loops:
            byf[r["family"]].append(r)
        for fam, rs in sorted(byf.items()) + [("ALL", loops)]:
            n = len(rs)
            c = [r for r in rs if r["loop"]["confident"]]
            m = lambda key: sum(r["loop"][key] for r in rs) / n  # noqa: E731
            L.append(f"| {fam} | {n} | {100*len(c)/n:.0f} | {acc(c, 'loop')[0]:.1f} | {m('n_theories'):.1f} | "
                     f"{m('n_valid'):.1f} | {m('calls'):.0f} | {m('pt')/1000:.1f}k | {m('ct'):.0f} | "
                     f"{sum(r['sec'] for r in rs)/n:.0f} |")
        # McNemar-style counts vs direct
        for n in names[1:]:
            w = sum(r["_ans"][n] == r["gt"] and r["_ans"]["direct"] != r["gt"] for r in loops)
            l_ = sum(r["_ans"][n] != r["gt"] and r["_ans"]["direct"] == r["gt"] for r in loops)
            L.append(f"- {n} vs direct: fixes {w}, breaks {l_}")

    text = "\n".join(L) + "\n"
    (run / "report.md").write_text(text)
    print(text)
    for n in names:
        out = [{"problem_id": r["problem_id"], "data_source": r["data_source"],
                "reasoning_category": r["reasoning_category"], "ground_truth": f"<answer>{r['gt']}</answer>",
                "model_response": r["direct"]["response"] if n == "direct" else str(r["_ans"].get(n)),
                "extracted_answer": r["_ans"].get(n), "extraction_success": r["_ans"].get(n) is not None,
                "is_correct": r["_ans"].get(n) == r["gt"]} for r in rows if n in r["_ans"]]
        (run / f"result_lvip_{n}.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
