"""Score a run directory against the answer key.

  python eval/score.py runs/qwen25_mars [--key data/processed/key.jsonl]
                       [--a full --b control] [--audit 30]

Prints (and saves to <run>/scores.json):
  * accuracy per method, per dataset, with invalid answers counted as wrong
  * accuracy by MaRs distractor type, by difficulty and by source (when the key has them)
  * with --manifest / --ids-file: items that have no prediction (a call failed)
    are added as invalid answers, so they count as wrong instead of vanishing
  * for the pipeline methods: accuracy of the first round's choice vs the final
    answer on the same items (what the later rounds corrected or overturned)
  * mean calls and tokens per item, from calls.jsonl
  * paired comparison of method a vs b on the items both answered:
    corrected / overturned counts, accuracy difference, 95% cluster-bootstrap
    interval (clusters = MaRs source puzzles) and an exact McNemar p-value
  * process statistics for the pipeline methods (rounds, verdicts, fallbacks)
--audit N writes <run>/audit_sample.json: up to N a-vs-b disagreements,
balanced between corrected and overturned, for the two-reviewer check.

This is the only code that reads key.jsonl.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from llm import summarize_costs  # noqa: E402


def jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def load_preds(run: Path) -> dict[str, dict[str, dict]]:
    return {p.stem[len("preds_"):]: {r["id"]: r for r in jsonl(p)}
            for p in sorted(run.glob("preds_*.jsonl"))}


def correct(row: dict, key: dict) -> int:
    return int(row["pred"] is not None and row["pred"] == key[row["id"]]["gold"])


def add_missing(preds, expected: list[str]) -> dict[str, int]:
    """Add every expected item without a prediction as an invalid answer."""
    missing = {}
    for method, by_id in preds.items():
        absent = [i for i in expected if i not in by_id]
        for i in absent:
            by_id[i] = {"id": i, "method": method, "pred": None, "n_calls": 0, "trace": {"missing": True}}
        missing[method] = len(absent)
    return missing


def accuracy_table(preds, key) -> list[dict]:
    rows = []
    for method, by_id in preds.items():
        by_ds = defaultdict(list)
        for r in by_id.values():
            by_ds[key[r["id"]]["dataset"]].append(r)
        for ds, rs in sorted(by_ds.items()):
            rows.append({
                "method": method, "dataset": ds, "n": len(rs),
                "accuracy": sum(correct(r, key) for r in rs) / len(rs),
                "invalid": sum(r["pred"] is None for r in rs),
                "missing": sum(bool(r.get("trace", {}).get("missing")) for r in rs),
            })
    return rows


def first_round_table(preds, key) -> list[dict]:
    """Pipeline methods: the first round's choice vs the final answer, same items."""
    rows = []
    for method, by_id in preds.items():
        pairs = []
        for r in by_id.values():
            rounds = r.get("trace", {}).get("rounds", [])
            first = next((x for x in rounds if x.get("round") == 1 and "choice" in x), None)
            if first is not None:
                pairs.append((int(first["choice"] == key[r["id"]]["gold"]), correct(r, key)))
        if not pairs:
            continue
        n = len(pairs)
        rows.append({
            "method": method, "items_with_round1_choice": n,
            "round1_accuracy": sum(a for a, _ in pairs) / n,
            "final_accuracy": sum(b for _, b in pairs) / n,
            "later_rounds_corrected": sum(a == 0 and b == 1 for a, b in pairs),
            "later_rounds_overturned": sum(a == 1 and b == 0 for a, b in pairs),
        })
    return rows


def breakdown(preds, key, field: str) -> list[dict]:
    rows = []
    for method, by_id in preds.items():
        groups = defaultdict(list)
        for r in by_id.values():
            v = key[r["id"]].get(field)
            if v is not None:
                groups[(key[r["id"]]["dataset"], v)].append(correct(r, key))
        for (ds, v), xs in sorted(groups.items(), key=lambda kv: (kv[0][0], str(kv[0][1]))):
            rows.append({"method": method, "dataset": ds, field: v, "n": len(xs),
                         "accuracy": sum(xs) / len(xs)})
    return rows


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact binomial test on the discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(comb(n, k) for k in range(0, min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def cluster_bootstrap(diffs: list[int], clusters: list[str], n_boot: int, seed: int):
    """Percentile interval for mean(diffs), resampling whole clusters."""
    groups = defaultdict(list)
    for d, c in zip(diffs, clusters):
        groups[c].append(d)
    sums = [(sum(v), len(v)) for v in groups.values()]
    rng = random.Random(seed)
    stats = []
    for _ in range(n_boot):
        draw = rng.choices(sums, k=len(sums))
        stats.append(sum(s for s, _ in draw) / sum(n for _, n in draw))
    stats.sort()
    return stats[int(0.025 * n_boot)], stats[min(n_boot - 1, int(0.975 * n_boot))]


def paired(preds, key, a: str, b: str, n_boot: int, seed: int) -> list[dict]:
    out = []
    shared = sorted(set(preds[a]) & set(preds[b]))
    for ds in sorted({key[i]["dataset"] for i in shared}):
        ids = [i for i in shared if key[i]["dataset"] == ds]
        ca = [correct(preds[a][i], key) for i in ids]
        cb = [correct(preds[b][i], key) for i in ids]
        corrected = sum(x == 1 and y == 0 for x, y in zip(ca, cb))   # b wrong, a right
        overturned = sum(x == 0 and y == 1 for x, y in zip(ca, cb))  # b right, a wrong
        diffs = [x - y for x, y in zip(ca, cb)]
        clusters = [key[i]["cluster"] for i in ids]
        lo, hi = cluster_bootstrap(diffs, clusters, n_boot, seed)
        out.append({
            "a": a, "b": b, "dataset": ds, "n": len(ids), "clusters": len(set(clusters)),
            "acc_a": sum(ca) / len(ids), "acc_b": sum(cb) / len(ids),
            "diff": sum(diffs) / len(ids), "ci95": [lo, hi],
            "corrected": corrected, "overturned": overturned,
            "both_right": sum(x and y for x, y in zip(ca, cb)),
            "both_wrong": sum(not x and not y for x, y in zip(ca, cb)),
            "mcnemar_p": mcnemar_exact(corrected, overturned),
        })
    return out


def cost_table(run: Path, preds) -> list[dict]:
    log = run / "calls.jsonl"
    if not log.exists():
        return []
    per = defaultdict(list)
    for (method, item_id), c in summarize_costs(log).items():
        if item_id in preds.get(method, {}):
            per[method].append(c)
    return [{"method": m, "items": len(cs),
             "calls_per_item": sum(c["calls"] for c in cs) / len(cs),
             "input_tokens_per_item": sum(c["prompt_tokens"] for c in cs) / len(cs),
             "output_tokens_per_item": sum(c["completion_tokens"] for c in cs) / len(cs)}
            for m, cs in sorted(per.items())]


def process_table(preds) -> list[dict]:
    rows = []
    for method, by_id in preds.items():
        traces = [r["trace"] for r in by_id.values() if "rules" in r.get("trace", {})]
        if not traces:
            continue
        verdicts = Counter(rule["verdict"] for t in traces for rule in t["rules"])
        n = len(traces)
        rows.append({
            "method": method, "items": n,
            "mean_rounds": sum(t["n_rounds"] for t in traces) / n,
            "mean_rules": sum(len(t["rules"]) for t in traces) / n,
            "verdicts": dict(verdicts),
            "stop": dict(Counter(t["stop"] for t in traces)),
            "fallback_tie": sum("tie" in t["fallbacks"] for t in traces),
            "fallback_no_rule": sum("no_rule" in t["fallbacks"] for t in traces),
            "items_with_reappearing_rule": sum(
                any(rule["verdict"] == "duplicate" for rule in t["rules"]) for t in traces),
            "verifier_parse_errors": sum(rule["parse_error"] for t in traces for rule in t["rules"]),
        })
    return rows


def audit_sample(preds, key, a: str, b: str, n: int, seed: int) -> list[dict]:
    shared = sorted(set(preds[a]) & set(preds[b]))
    groups = {"corrected": [], "overturned": []}
    for i in shared:
        x, y = correct(preds[a][i], key), correct(preds[b][i], key)
        if x != y:
            groups["corrected" if x else "overturned"].append(i)
    rng = random.Random(seed)
    for g in groups.values():
        rng.shuffle(g)
    half = n // 2
    take = {k: v[:half] for k, v in groups.items()}
    spare = n - sum(len(v) for v in take.values())
    for k, v in groups.items():      # fill from the larger side if one is short
        extra = v[half: half + spare]
        take[k] += extra
        spare -= len(extra)
    return [{"id": i, "kind": kind, "gold": key[i]["gold"],
             f"pred_{a}": preds[a][i]["pred"], f"pred_{b}": preds[b][i]["pred"],
             "reviewer_1": None, "reviewer_2": None, "reconciled": None}
            for kind, ids in take.items() for i in ids]


def show(title: str, rows: list[dict]) -> None:
    if not rows:
        return
    print(f"\n{title}")
    cols = list(rows[0])
    fmt = lambda v: (f"{v:.3f}" if isinstance(v, float)
                     else "[" + ", ".join(f"{x:+.3f}" for x in v) + "]" if isinstance(v, list)
                     else str(v))
    table = [[fmt(r[c]) for c in cols] for r in rows]
    widths = [max(len(c), *(len(t[i]) for t in table)) for i, c in enumerate(cols)]
    print("  ".join(c.ljust(w) for c, w in zip(cols, widths)))
    for t in table:
        print("  ".join(v.ljust(w) for v, w in zip(t, widths)))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--key", type=Path, default=Path("data/processed/key.jsonl"))
    ap.add_argument("--a", default="full")
    ap.add_argument("--b", default="control")
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=598)
    ap.add_argument("--audit", type=int, default=0)
    ap.add_argument("--manifest", type=Path, action="append", default=[],
                    help="items expected in the run; missing predictions count as invalid")
    ap.add_argument("--ids-file", type=Path, help="restrict the expected items to these ids")
    args = ap.parse_args()

    key = {k["id"]: k for k in jsonl(args.key)}
    preds = load_preds(args.run)
    if not preds:
        raise SystemExit(f"no preds_*.jsonl in {args.run}")
    if args.manifest:
        expected = [r["id"] for m in args.manifest for r in jsonl(m)]
        if args.ids_file:
            keep = set(json.loads(args.ids_file.read_text()))
            expected = [i for i in expected if i in keep]
        missing = add_missing(preds, expected)
        if any(missing.values()):
            print(f"items without a prediction (scored as invalid): {missing}")

    result = {
        "accuracy": accuracy_table(preds, key),
        "by_distractor_type": breakdown(preds, key, "distractor_type"),
        "by_difficulty": breakdown(preds, key, "difficulty"),
        "by_source": breakdown(preds, key, "source"),
        "first_round_vs_final": first_round_table(preds, key),
        "cost": cost_table(args.run, preds),
        "process": process_table(preds),
        "paired": (paired(preds, key, args.a, args.b, args.n_boot, args.seed)
                   if args.a in preds and args.b in preds else []),
    }
    show("Accuracy (invalid answers count as wrong)", result["accuracy"])
    show("Accuracy by MaRs distractor type", result["by_distractor_type"])
    show("Accuracy by difficulty", result["by_difficulty"])
    show("Accuracy by source", result["by_source"])
    show("Pipeline: first round's choice vs final answer (same items)", result["first_round_vs_final"])
    show("Cost per item", result["cost"])
    show("Pipeline process statistics", result["process"])
    show(f"Paired comparison: {args.a} (a) vs {args.b} (b); corrected = b wrong -> a right",
         result["paired"])
    (args.run / "scores.json").write_text(json.dumps(result, indent=2) + "\n")

    if args.audit and args.a in preds and args.b in preds:
        sample = audit_sample(preds, key, args.a, args.b, args.audit, args.seed)
        (args.run / "audit_sample.json").write_text(json.dumps(sample, indent=2) + "\n")
        print(f"\nwrote {len(sample)} disagreements to {args.run / 'audit_sample.json'}")


if __name__ == "__main__":
    main()
