# version2: propose / verify / predict multi-agent harness for CogSense-Bench

Plan: `../session_logs/2026-12-10_multiagent_theory_verifier_plan.md`.
All roles use **Qwen3-VL-8B-Instruct** served by vLLM (dedicated server job, `../server/endpoint_v2h100`).

| File | Role |
|---|---|
| `agentic/protocol.py` | Exact copy of the paper's eval prompt and answer extraction (`eval_lvip.py`). `tests/check_protocol.py` verifies it matches on all 1000 items (0 mismatches). |
| `agentic/llm.py` | vLLM client: one user message per call, as the paper's `call_model` does; on-disk call cache (`cache/`); P(Yes) and option-letter probabilities read from logprobs. |
| `agentic/data.py` | Loading, family routing, fixed stratified dev-100 split (`dev100_ids.json`), image tools (3×3 grid cropping, row strips, before/after pairs). |
| `agentic/agents.py` | Proposer / Verifier / Predictor per family: concept (Bongard), odd (CVR), matrix (RAVEN/PGM/MaRs), kiva, arc, generic (STARE). |
| `agentic/controller.py` | Direct baseline B0 and the loop: up to R rounds × K theories, top-M survivors, stop when P(top) ≥ τ and margin ≥ m. Each new round sees feedback on the theories already tested. |
| `run.py` | CLI; writes `runs/<name>/records.jsonl` (resumable) and `traces/<id>.json`. |
| `score.py` | Tables plus result_lvip-format JSON for the rules direct / loop / gated / fusion. |
| `client.sbatch` | CPU Slurm client: `RUN=runs/x SUBSET=dev100 sbatch --export=ALL client.sbatch`. |

Scoring follows the paper protocol: same images, ground truth used only for scoring, no training.
