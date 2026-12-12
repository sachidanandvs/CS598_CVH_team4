#!/bin/bash
# CPU client for version2 against the dedicated vLLM server (endpoint_${SERVER}).
#   RUN=runs/dev100 SUBSET=dev100 EXTRA="--limit 12" sbatch --export=ALL client.sbatch
#SBATCH --job-name=v2-client
#SBATCH --account=YOUR_ACCOUNT
#SBATCH --partition=YOUR_PARTITION
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=24G
#SBATCH --time=04:00:00
#SBATCH --output=slurm-%x-%j.log
set -eo pipefail
: "${CS598_ROOT:?set CS598_ROOT to the repository root (see docs/03_reproduce.md)}"
HERE=${CS598_ROOT}/version2
STATE=${CS598_ROOT}/server
PY="${PYTHON:-python3}"
cd "${HERE}"
: "${RUN:?set RUN}"
SUBSET="${SUBSET:-dev100}"
SERVER="${SERVER:-v2h100}"
EPFILE="${STATE}/endpoint_${SERVER}"
for _ in $(seq 1 180); do [ -s "${EPFILE}" ] && break; sleep 20; done
[ -s "${EPFILE}" ] || { echo "no endpoint ${EPFILE}"; exit 1; }
EP=$(cat "${EPFILE}")
export VLLM_API_KEY="$(cat "${STATE}/api_key")"
echo "Node $(hostname) server ${EP} run ${RUN} subset ${SUBSET} extra: ${EXTRA}  $(date)"
"${PY}" -u run.py --run "${RUN}" --subset "${SUBSET}" --base-url "http://${EP}/v1" ${EXTRA}
"${PY}" -u score.py "${RUN}"
echo "finished $(date)"
