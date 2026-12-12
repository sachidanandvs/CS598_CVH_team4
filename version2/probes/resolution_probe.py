"""Does enlarging the image help Qwen3-VL tell near-identical panels apart?

Label-free perception probe on the matrix puzzles (RAVEN / PGM / MaRs). Their
wrong options are near-copies of the right one (usually one attribute changed),
so "is the right option identical to wrong option X?" has a known answer: No.
Each item also gets one truly identical pair (answer: Yes) as a control.

Each pair is shown as two panels side by side (same layout the agents use),
upscaled by 1x / 2x / 3x before sending. We read P(Yes) from the first token.

    python probes/resolution_probe.py --base-url http://HOST:PORT/v1
Writes probes/out/resolution_probe.jsonl and prints a table.
"""
from __future__ import annotations

import argparse
import ast
import json
import os
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import run  # noqa: E402  (for BENCH)
from agentic.data import _open, load_bench, source_group, strip  # noqa: E402
from agentic.llm import Client  # noqa: E402
from agentic.protocol import gt_letter  # noqa: E402

PROMPT = ("The image shows two panels side by side, separated by a black bar. "
          "Are the two panels exactly identical in every detail (number of shapes, shape type, "
          "size, colour or shade, position, rotation, lines)? Answer Yes or No.")
SOURCES = ("RAVEN", "PGM", "MarsVQA")


def pair_image(a: str, b: str, scale: int) -> Image.Image:
    im = strip([_open(a), _open(b)])
    if scale != 1:
        im = im.resize((im.width * scale, im.height * scale), Image.BICUBIC)
    return im


def auc(pos: list[float], neg: list[float]) -> float:
    """P(score of an identical pair > score of a different pair)."""
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--api-key", default=os.environ.get("VLLM_API_KEY", "EMPTY"))
    ap.add_argument("--model", default="Qwen/Qwen3-VL-8B-Instruct")
    ap.add_argument("--scales", default="1,2,3")
    ap.add_argument("--workers", type=int, default=48)
    args = ap.parse_args()

    bench = run.BENCH + "/CogSense-Bench.jsonl"
    root = os.path.dirname(bench)
    jobs = []
    for e in load_bench(bench):
        src = source_group(e["data_source"])
        if not src.startswith(SOURCES):
            continue
        opts = e["options"]
        opts = ast.literal_eval(opts) if isinstance(opts, str) else opts
        opts = [os.path.join(root, o) for o in opts]
        g = "ABCDEFGH".index(gt_letter(e))
        for s in map(int, args.scales.split(",")):
            jobs.append((e["problem_id"], src, s, "same", opts[g], opts[g]))
            for j, o in enumerate(opts):
                if j != g:
                    jobs.append((e["problem_id"], src, s, "diff", opts[g], o))

    client = Client(args.base_url, args.api_key, args.model, HERE.parent / "cache", tag="probe")

    def one(job):
        pid, src, s, kind, a, b = job
        p, _ = client.yes_prob([("text", PROMPT), ("image", pair_image(a, b, s))])
        return dict(pid=pid, source=src, scale=s, kind=kind, p_yes=p)

    with ThreadPoolExecutor(args.workers) as ex:
        rows = list(ex.map(one, jobs))
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    with open(out / "resolution_probe.jsonl", "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")

    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        fam = r["source"].split("/")[0] if not r["source"].startswith("RAVEN") else r["source"]
        for key in (fam, "ALL"):
            groups[(key, r["scale"])][r["kind"]].append(r["p_yes"])
    print(f"{'source':24s} {'scale':>5s} {'diff caught':>11s} {'same=Yes':>9s} {'AUC':>6s}  n_diff")
    for (key, s), d in sorted(groups.items()):
        caught = sum(p < 0.5 for p in d["diff"]) / len(d["diff"])
        same = sum(p >= 0.5 for p in d["same"]) / len(d["same"])
        print(f"{key:24s} {s:5d} {100*caught:10.1f}% {100*same:8.1f}% {auc(d['same'], d['diff']):6.3f}  {len(d['diff'])}")
    print("calls", client.stats)


if __name__ == "__main__":
    main()
