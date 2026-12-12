"""Score full_v2img (team proposer + version2 image checks + fusion) on one run dir.

  python eval/score_v2img.py runs/cogsense_fluid_t1536 --key data/processed_cogsense/key_cogsense.jsonl

Decision rules, all from the same preds_full_v2img.jsonl (no extra calls):
  direct   the DIRECT prompt re-asked with logprobs (greedy; should equal preds_direct)
  loop     argmax of the loop's option distribution (direct if no rule survived)
  gated    loop answer only when the loop stopped confident, else direct
  fusion   argmax P_loop * P_direct            <- pre-registered primary (version2's best rule)
  filter   [post-hoc, version2 definition] options passing every surviving rule
           (P(Yes) >= 0.5); P_direct picks among them; none -> direct
Also: the old cached direct run (preds_direct.jsonl) and the team pipeline runs, for reference.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from math import comb
from pathlib import Path


def jsonl(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def mcnemar(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(comb(n, i) for i in range(k + 1)) / 2 ** n)


def filter_answer(t: dict) -> str | None:
    d = t["direct"]
    surv = [c for c in t["checks"] if c["valid"] and c["option_p"]]
    if not surv or not d["dist"]:
        return d["answer"]
    letters = list(surv[0]["option_p"])
    cand = [L for L in letters if all(c["option_p"][L] >= 0.5 for c in surv)]
    if not cand:
        return d["answer"]
    return max(sorted(cand), key=lambda L: d["dist"].get(L, 0.0))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--key", type=Path, required=True)
    a = ap.parse_args()
    key = {r["id"]: r for r in jsonl(a.key)}
    rows = {r["id"]: r for r in jsonl(a.run / "preds_full_v2img.jsonl")}
    ans = {}
    for i, r in rows.items():
        t = r["trace"]
        ans[i] = dict(t["answers"], filter=filter_answer(t))
    for m in ("direct", "full", "full_no_history", "control"):
        p = a.run / f"preds_{m}.jsonl"
        if p.exists():
            old = {r["id"]: r["pred"] for r in jsonl(p)}
            for i in ans:
                ans[i][f"team_{m}"] = old.get(i)
    rules = ["direct", "loop", "gated", "fusion", "filter",
             "team_direct", "team_full_no_history", "team_full", "team_control"]
    rules = [n for n in rules if all(n in v for v in ans.values())]
    ids = sorted(ans)
    gold = {i: key[i]["gold"] for i in ids}
    src = {i: key[i]["source"] for i in ids}

    def acc(n, sub):
        return 100 * sum(ans[i][n] == gold[i] for i in sub) / max(1, len(sub))

    L = [f"# full_v2img on {a.run.name}: {len(ids)} items\n",
         "| rule | all | " + " | ".join(sorted(set(src.values()))) + " |",
         "|---|---|" + "---|" * len(set(src.values()))]
    by = defaultdict(list)
    for i in ids:
        by[src[i]].append(i)
    L.append("| n | " + str(len(ids)) + " | " + " | ".join(str(len(by[s])) for s in sorted(by)) + " |")
    for n in rules:
        L.append(f"| {n} | {acc(n, ids):.1f} | " + " | ".join(f"{acc(n, by[s]):.1f}" for s in sorted(by)) + " |")
    L.append("\n## Paired vs direct (same run)\n")
    for n in rules[1:]:
        w = sum(ans[i][n] == gold[i] and ans[i]["direct"] != gold[i] for i in ids)
        l_ = sum(ans[i][n] != gold[i] and ans[i]["direct"] == gold[i] for i in ids)
        L.append(f"- {n}: fixes {w}, breaks {l_}, net {w - l_:+d}, McNemar p = {mcnemar(w, l_):.3f}")
    tr = [rows[i]["trace"] for i in ids]
    surv = sum(1 for t in tr if t["P_loop"])
    conf = [i for i in ids if rows[i]["trace"]["confident"]]
    L.append("\n## Loop behaviour\n")
    L.append(f"- items with >= 1 surviving rule: {surv}/{len(ids)}")
    L.append(f"- confident stops: {len(conf)}; loop acc there {acc('loop', conf):.1f}, direct acc there {acc('direct', conf):.1f}")
    nr = defaultdict(int)
    for t in tr:
        nr[t["n_rounds"]] += 1
    L.append(f"- rounds used: {dict(sorted(nr.items()))}")
    L.append(f"- mean calls/item: {sum(rows[i]['n_calls'] for i in ids) / len(ids):.1f}")
    nchk = [c for t in tr for c in t["checks"]]
    L.append(f"- rules checked: {len(nchk)}, valid {sum(c['valid'] for c in nchk)} "
             f"({100 * sum(c['valid'] for c in nchk) / max(1, len(nchk)):.0f}%)")
    # how sharp is the predictor: options passing (P >= 0.5) per surviving rule, and gold among them
    pr = [(i, c) for i in ids for c in rows[i]["trace"]["checks"] if c["option_p"]]
    if pr:
        npass = sum(sum(p >= 0.5 for p in c["option_p"].values()) for _, c in pr) / len(pr)
        gpass = sum(c["option_p"].get(gold[i], 0) >= 0.5 for i, c in pr) / len(pr)
        nopt = sum(len(c["option_p"]) for _, c in pr) / len(pr)
        L.append(f"- per predicted rule: {npass:.1f} of {nopt:.1f} options pass; gold passes in {100 * gpass:.0f}%")
    dsame = sum(ans[i]["direct"] == ans[i].get("team_direct") for i in ids)
    L.append(f"- direct (logprob call) agrees with cached direct run on {dsame}/{len(ids)} items")
    text = "\n".join(L) + "\n"
    (a.run / "report_v2img.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
