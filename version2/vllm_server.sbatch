#!/bin/bash
# version2 copy: H100, and --mm-processor-cache-gb 0 to avoid the vLLM 0.11.2 "Expected a cached item for mm_hash" engine crash seen 2026-12-10.
# Long-lived vLLM server for Qwen3-VL-8B-Instruct on one H200.
# Writes the endpoint (internal-network IP:port) to $STATE/endpoint_$NAME once
# healthy, so CPU client jobs can find it. NAME defaults to the job id; run several
# servers by giving each a NAME (sbatch --export=ALL,NAME=h100a ...). The API key lives in $STATE/api_key (mode 600).
#
#   sbatch scripts_slurm/vllm_server.sbatch
#
#SBATCH --job-name=v2-vllm
#SBATCH --account=YOUR_ACCOUNT
#SBATCH --partition=YOUR_PARTITION
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --gres=gpu:1
#SBATCH --mem=32G
#SBATCH --time=2-00:00:00
#SBATCH --output=slurm-%x-%j.log

set -eo pipefail
: "${CS598_ROOT:?set CS598_ROOT to the repository root (see docs/03_reproduce.md)}"

STATE=${CS598_ROOT}/server
ENV="${VLLM_ENV:?set VLLM_ENV to the Python environment that has vllm installed}"
MODEL=Qwen/Qwen3-VL-8B-Instruct

export HF_HOME="${HF_HOME:-$HOME/.cache/huggingface}"
export HF_HUB_OFFLINE="${HF_HUB_OFFLINE:-1}"   # set HF_HUB_OFFLINE=0 for the first run so the model can download
export PATH="${ENV}/bin:${PATH}"
export PYTHONUNBUFFERED=1

mkdir -p "${STATE}"
umask 077
[ -s "${STATE}/api_key" ] || python -c "import secrets; print(secrets.token_hex(24))" > "${STATE}/api_key"
umask 007
NAME="${NAME:-${SLURM_JOB_ID}}"
EPFILE="${STATE}/endpoint_${NAME}"
rm -f "${EPFILE}"

# The public interface  is firewalled between nodes; use the
# cluster-internal one.
HOST=$(getent hosts "$(hostname -s)" | awk '{print $1}' | head -1)
PORT=$(python -c "import socket; s=socket.socket(); s.bind(('', 0)); print(s.getsockname()[1]); s.close()")
echo "Node: ${HOST}  port: ${PORT}  job: ${SLURM_JOB_ID}"
nvidia-smi --query-gpu=name,memory.total --format=csv

# Settings fixed for the whole study (recorded in $STATE/server_settings.txt):
#   default Qwen3-VL image-pixel limits (224 px cells are upscaled to 256 px by the processor)
#   --generation-config vllm: only the request's sampling parameters apply
ARGS=(
  serve "${MODEL}"
  --host 0.0.0.0 --port "${PORT}"
  --api-key "$(cat "${STATE}/api_key")"
  --max-model-len 131072
  --limit-mm-per-prompt '{"image": 256, "video": 0}'
  --enable-prefix-caching
  --generation-config vllm
  --gpu-memory-utilization 0.90
  --max-num-seqs 64
  --seed 0
  --mm-processor-cache-gb 0
)
printf '%s\n' "vllm $(vllm --version 2>/dev/null | tail -1)" "${ARGS[@]}" | grep -v -- "$(cat "${STATE}/api_key")" > "${STATE}/server_settings_${NAME}.txt"

vllm "${ARGS[@]}" &
PID=$!

# Publish the endpoint once the server answers /health.
for _ in $(seq 1 180); do
  if curl -sf "http://localhost:${PORT}/health" > /dev/null; then
    echo "${HOST}:${PORT}" > "${EPFILE}"
    echo "Server healthy at ${HOST}:${PORT} ($(date))"
    break
  fi
  kill -0 "${PID}" 2>/dev/null || { echo "vLLM exited during startup"; exit 1; }
  sleep 10
done

wait "${PID}"
rm -f "${EPFILE}"
