#!/bin/bash
# CPU client: runs methods against the long-lived vLLM server, then scores the run.
# Runs resume from <run>/preds_*.jsonl and the call cache, so a job that hits the
# 4 h limit can simply be resubmitted.
#
#   METHODS="full_no_history full direct" RUN=runs/cogsense_fluid \
#   MANIFEST=data/processed_cogsense/manifest_cogsense_fluid.jsonl \
#   KEY=data/processed_cogsense/key_cogsense.jsonl \
#   IDS_FILE=data/processed_cogsense/pilot30_ids.json   # optional
#   SERVER=h200                                         # endpoint_<SERVER> to use
#   sbatch --export=ALL scripts_slurm/client.sbatch
#
#SBATCH --job-name=cs598-client
#SBATCH --account=YOUR_ACCOUNT
#SBATCH --partition=YOUR_PARTITION
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=04:00:00
#SBATCH --output=slurm-%x-%j.log

set -eo pipefail
: "${CS598_ROOT:?set CS598_ROOT to the repository root (see docs/03_reproduce.md)}"

REPO=${CS598_ROOT}/cs598_cvh
STATE=${CS598_ROOT}/server
PY="${PYTHON:-python3}"
MODEL=Qwen/Qwen3-VL-8B-Instruct
cd "${REPO}"

: "${METHODS:?set METHODS}" "${RUN:?set RUN}" "${MANIFEST:?set MANIFEST}" "${KEY:?set KEY}"
WORKERS="${WORKERS:-32}"
MAX_TOKENS="${MAX_TOKENS:-768}"
SERVER="${SERVER:-h100a}"          # which server: reads $STATE/endpoint_$SERVER
EPFILE="${STATE}/endpoint_${SERVER}"
IDS_ARGS=()
[ -n "${IDS_FILE}" ] && IDS_ARGS=(--ids-file "${IDS_FILE}")

for _ in $(seq 1 180); do [ -s "${EPFILE}" ] && break; sleep 20; done
[ -s "${EPFILE}" ] || { echo "no vLLM endpoint in ${EPFILE}"; exit 1; }
EP=$(cat "${EPFILE}")
export VLLM_API_KEY="$(cat "${STATE}/api_key")"
echo "Node $(hostname)  server ${EP}  run ${RUN}  methods: ${METHODS}  ids: ${IDS_FILE:-all}"

for M in ${METHODS}; do
  echo "=== ${M}  $(date)"
  "${PY}" -u src/run.py --method "${M}" --manifest "${MANIFEST}" --run "${RUN}" \
      --base-url "http://${EP}/v1" --model "${MODEL}" --workers "${WORKERS}" \
      --max-tokens "${MAX_TOKENS}" "${IDS_ARGS[@]}"
done
echo "=== score  $(date)"
"${PY}" -u eval/score.py "${RUN}" --key "${KEY}" --manifest "${MANIFEST}" "${IDS_ARGS[@]}" \
    --a full --b full_no_history
