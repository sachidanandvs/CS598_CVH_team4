"""Run the direct baseline (B0) and the multi-agent loop on CogSense-Bench.

    python run.py --run runs/dev100 --subset dev100 --base-url http://IP:PORT/v1
    python run.py --run runs/full   --subset all    ...

Per question it writes one line to <run>/records.jsonl (resumable: finished ids
are skipped) and the full trace to <run>/traces/<id>.json. score.py turns the
records into tables and result_lvip-format JSON files.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from agentic.controller import direct, solve  # noqa: E402
from agentic.v3 import solve_v3  # noqa: E402
from agentic.data import dev_split, family, load_bench  # noqa: E402
from agentic.llm import Client  # noqa: E402
from agentic.protocol import gt_letter  # noqa: E402

HERE = Path(__file__).resolve().parent
BENCH = __import__("os").environ["CS598_ROOT"] + "/Cognition-MLLM/cogsense/Code/data/CogSense-Bench"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--bench", default=f"{BENCH}/CogSense-Bench.jsonl")
    ap.add_argument("--subset", default="dev100", help="dev100 | heldout | all")
    ap.add_argument("--ids", default=None, help="comma-separated problem ids (overrides --subset)")
    ap.add_argument("--families", default=None, help="comma-separated family filter")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--api-key", default=os.environ.get("VLLM_API_KEY", ""))
    ap.add_argument("--model", default="Qwen/Qwen3-VL-8B-Instruct")
    ap.add_argument("--cache", default=str(HERE / "cache"))
    ap.add_argument("--qworkers", type=int, default=24, help="questions in flight")
    ap.add_argument("--cworkers", type=int, default=96, help="model calls in flight")
    ap.add_argument("--no-loop", action="store_true", help="direct baseline only")
    ap.add_argument("--rounds", type=int, default=3)
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--m", type=int, default=3)
    ap.add_argument("--tau", type=float, default=0.7)
    ap.add_argument("--margin", type=float, default=0.3)
    ap.add_argument("--beta", type=float, default=5.0)
    ap.add_argument("--method", default="v1", help="v1 (theory loop) | v3 (eliminate + duels, plan v3)")
    ap.add_argument("--elim", type=float, default=0.1, help="v3: a verified theory removes options with P(yes) below this")
    ap.add_argument("--resolve", type=float, default=0.6, help="v3: top-two head-to-head below this = unresolved")
    ap.add_argument("--tol", type=int, default=1, help="v3: failing examples the Verifier tolerates (>=5 examples)")
    ap.add_argument("--round2", action="store_true", help="v3: contrast-driven second round for unresolved top-two")
    args = ap.parse_args()

    root = os.path.dirname(args.bench)
    entries = load_bench(args.bench)
    cogsense = os.path.abspath(args.bench) == os.path.abspath(f"{BENCH}/CogSense-Bench.jsonl")
    dev = set(dev_split(entries)) if cogsense else set()   # the dev-100 split exists only for CogSense-Bench
    if cogsense:
        (HERE / "dev100_ids.json").write_text(json.dumps(sorted(dev, key=int)))
    elif args.subset != "all" and not args.ids:
        sys.exit("--subset dev100/heldout is defined only for CogSense-Bench; use --subset all with --bench")
    if args.ids:
        want = set(args.ids.split(","))
        entries = [e for e in entries if str(e["problem_id"]) in want]
    elif args.subset == "dev100":
        entries = [e for e in entries if str(e["problem_id"]) in dev]
    elif args.subset == "heldout":
        entries = [e for e in entries if str(e["problem_id"]) not in dev]
    if args.families:
        fams = set(args.families.split(","))
        entries = [e for e in entries if family(e) in fams]
    if args.limit:
        entries = entries[:args.limit]

    run = Path(args.run)
    (run / "traces").mkdir(parents=True, exist_ok=True)
    cfg = {k: getattr(args, k) for k in ("rounds", "k", "m", "tau", "margin", "beta")}
    cfg["loop"] = not args.no_loop
    cfg["method"] = args.method
    if args.method == "v3":
        cfg.update(elim=args.elim, resolve=args.resolve, tol=args.tol, round2=args.round2)
    (run / "config.json").write_text(json.dumps(dict(cfg, model=args.model, subset=args.subset, bench=os.path.basename(args.bench),
                                                     n=len(entries)), indent=1))
    rec_path = run / "records.jsonl"
    done = set()
    if rec_path.exists():
        for line in open(rec_path):
            try:
                r = json.loads(line)
                if cfg["loop"] and r.get("v3" if cfg["method"] == "v3" else "loop") is None:
                    continue
                done.add(str(r["problem_id"]))
            except Exception:
                pass
    todo = [e for e in entries if str(e["problem_id"]) not in done]
    print(f"{len(entries)} items, {len(done)} done, {len(todo)} to run; cfg={cfg}", flush=True)

    client = Client(args.base_url, args.api_key, args.model, args.cache, tag=run.name)
    cpool = ThreadPoolExecutor(args.cworkers)
    lock = threading.Lock()
    fh = open(rec_path, "a")
    t0 = time.time()
    n_ok = [0, 0, 0]

    def work(e):
        pid = str(e["problem_id"])
        ts = time.time()
        d = direct(e, root, client)
        rec = {"problem_id": e["problem_id"], "data_source": e["data_source"],
               "reasoning_category": e["reasoning_category"], "family": family(e),
               "n_options": len(e["options"]), "gt": gt_letter(e), "direct": d, "loop": None}
        if cfg["loop"] and cfg["method"] == "v3":
            s = solve_v3(e, root, client, cpool, cfg)
            (run / "traces" / f"{pid}.json").write_text(json.dumps(s, indent=1))
            calls = s["calls"]
            by_role = {}
            for c in calls:
                by_role[c["role"]] = by_role.get(c["role"], 0) + 1
            rec["v3"] = {"answer": s["answer"], "answer_before_round2": s["answer_before_round2"], "mode": s["mode"],
                         "n_shortlist": len(s["shortlist"]), "gold_in_shortlist": rec["gt"] in s["shortlist"],
                         "resolved": s["resolved"], "top_margin": s["top_margin"],
                         "round2": (s["round2"] or {}).get("winner") if s["round2"] else None,
                         "round2_ran": s["round2"] is not None,
                         "stage1_answer": s["stage1"]["loop_answer"] if s["stage1"] else None,
                         "calls": len(calls), "calls_by_role": by_role,
                         "calls_uncached": sum(not c["cached"] for c in calls),
                         "pt": sum(c["pt"] for c in calls), "ct": sum(c["ct"] for c in calls)}
        elif cfg["loop"]:
            s = solve(e, root, client, cpool, cfg)
            (run / "traces" / f"{pid}.json").write_text(json.dumps(s, indent=1))
            calls = s["calls"]
            rec["loop"] = {"answer": s["loop_answer"], "P": s["P_loop"], "confident": s["confident"],
                           "stop_round": s["stop_round"], "rounds_run": len(s["rounds"]),
                           "n_theories": len(s["theories"]),
                           "n_valid": sum(t["valid"] for t in s["theories"]),
                           "calls": len(calls), "calls_uncached": sum(not c["cached"] for c in calls),
                           "pt": sum(c["pt"] for c in calls), "ct": sum(c["ct"] for c in calls)}
        rec["sec"] = round(time.time() - ts, 1)
        return rec

    with ThreadPoolExecutor(args.qworkers) as qpool:
        futs = {qpool.submit(work, e): e for e in todo}
        for i, f in enumerate(as_completed(futs), 1):
            e = futs[f]
            try:
                rec = f.result()
            except Exception as ex:  # keep going; the item is retried on resume
                print(f"ERROR {e['problem_id']}: {ex!r}\n{traceback.format_exc()[-800:]}", flush=True)
                continue
            with lock:
                fh.write(json.dumps(rec) + "\n")
                fh.flush()
            n_ok[0] += 1
            n_ok[1] += rec["direct"]["answer"] == rec["gt"]
            if rec["loop"]:
                n_ok[2] += rec["loop"]["answer"] == rec["gt"]
            if rec.get("v3"):
                n_ok[2] += rec["v3"]["answer"] == rec["gt"]
            if i % 10 == 0 or i == len(todo):
                el = time.time() - t0
                print(f"[{i}/{len(todo)}] {el/60:.1f} min  direct {100*n_ok[1]/n_ok[0]:.1f}  "
                      f"agents {100*n_ok[2]/n_ok[0]:.1f}  stats {client.stats}", flush=True)
    cpool.shutdown()
    print("done", client.stats, flush=True)


if __name__ == "__main__":
    main()
