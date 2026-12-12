"""Run one method over a manifest.

  python src/run.py --method direct --manifest data/processed/manifest_mars.jsonl \
      --run runs/qwen25_mars --base-url http://localhost:8000/v1 \
      --model Qwen/Qwen2.5-VL-7B-Instruct

Writes <run>/preds_<method>.jsonl (one row per item; resumable), appends every
model call to <run>/calls.jsonl and records settings in <run>/config_<method>.json.

Methods: direct, cot, vote, control, full, full_verifier_rationale, full_no_history.
`vote` needs the full system's predictions (for per-item call counts): by
default it reads <run>/preds_full.jsonl, or pass --calls-from.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import baselines  # noqa: E402
import imgcheck  # noqa: E402
import pipeline  # noqa: E402
import prompts  # noqa: E402
from data import load_manifest  # noqa: E402
from llm import LLM  # noqa: E402

METHODS = {
    "direct": baselines.direct,
    "cot": baselines.cot,
    "vote": baselines.vote,
    "control": pipeline.control,
    "full": pipeline.full,
    "full_verifier_rationale": pipeline.full_verifier_rationale,
    "full_no_history": pipeline.full_no_history,
    "full_v2img": imgcheck.solve,
}


def run_method(llm, method: str, items: list, run_dir: Path, cfg: dict, workers: int = 1) -> Path:
    run_dir.mkdir(parents=True, exist_ok=True)
    out_path = run_dir / f"preds_{method}.jsonl"
    cfg_path = run_dir / f"config_{method}.json"
    settings = {"method": method, "model": llm.model, "prompt_hash": prompts.PROMPT_HASH,
                **{k: v for k, v in cfg.items() if k != "vote_calls"}}
    if cfg_path.exists():
        old = json.loads(cfg_path.read_text())
        if old != settings:
            diff = {k: (old.get(k), settings.get(k)) for k in set(old) | set(settings)
                    if old.get(k) != settings.get(k)}
            raise SystemExit(f"{cfg_path} was written with different settings: {diff}. "
                             "Use a new --run directory.")
    cfg_path.write_text(json.dumps(settings, indent=2) + "\n")

    done = set()
    if out_path.exists():
        done = {json.loads(line)["id"] for line in out_path.read_text().splitlines()}
    todo = [it for it in items if it.id not in done]
    print(f"{method}: {len(done)} done, {len(todo)} to run", flush=True)

    fn = METHODS[method]
    failures = 0
    with out_path.open("a") as f, ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(fn, llm, it, cfg): it for it in todo}
        for n, fut in enumerate(as_completed(futures), 1):
            item = futures[fut]
            try:
                row = fut.result()
            except Exception as e:  # leave the item out so a rerun retries it
                failures += 1
                print(f"  !! {item.id}: {type(e).__name__}: {e}", flush=True)
                continue
            f.write(json.dumps(row) + "\n")
            f.flush()
            if n % 20 == 0:
                print(f"  {n}/{len(todo)}", flush=True)
    if failures:
        print(f"{failures} items failed and were not written; rerun to retry them.")
    return out_path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--method", required=True, choices=sorted(METHODS))
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--run", type=Path, required=True, help="run directory")
    ap.add_argument("--base-url", default="http://localhost:8000/v1")
    ap.add_argument("--model", default="Qwen/Qwen2.5-VL-7B-Instruct")
    ap.add_argument("--api-key", default=os.environ.get("VLLM_API_KEY", "EMPTY"),
                    help="default: $VLLM_API_KEY (keeps the key out of the process list)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--ids-file", type=Path, help="JSON list of item ids to run (e.g. the ablation subset)")
    ap.add_argument("--max-tokens", type=int, default=pipeline.DEFAULTS["max_tokens"],
                    help="per-call output cap shared by cot, vote, control and full")
    ap.add_argument("--max-rounds", type=int, default=pipeline.DEFAULTS["max_rounds"])
    ap.add_argument("--max-rules", type=int, default=pipeline.DEFAULTS["max_rules"])
    ap.add_argument("--calls-from", type=Path, help="preds file whose n_calls sets the vote size")
    args = ap.parse_args()

    ids = set(json.loads(args.ids_file.read_text())) if args.ids_file else None
    items = load_manifest(args.manifest, ids=ids, limit=args.limit)
    cfg = {"max_tokens": args.max_tokens, "max_rounds": args.max_rounds, "max_rules": args.max_rules}
    if args.method == "vote":
        src = args.calls_from or args.run / "preds_full.jsonl"
        if not src.exists():
            raise SystemExit(f"vote needs the full system's call counts; {src} not found")
        calls = {r["id"]: r["n_calls"] for r in map(json.loads, src.read_text().splitlines())}
        missing = [it.id for it in items if it.id not in calls]
        if missing:
            raise SystemExit(f"{len(missing)} items have no full-system result in {src}")
        cfg["vote_calls"] = calls

    imgcheck.STRIP_DIR = args.run / "strips"
    llm = LLM(args.base_url, args.model, args.run / "cache", args.run / "calls.jsonl", api_key=args.api_key)
    run_method(llm, args.method, items, args.run, cfg, workers=args.workers)


if __name__ == "__main__":
    main()
