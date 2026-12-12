#!/bin/bash
# CPU job that runs one probe script against a vLLM server.
#   CMD="step1_facts_duel.py benches/vcog/raven_devA.jsonl out/step1_devA.jsonl v2h100" sbatch --export=ALL probe.sbatch
#SBATCH --job-name=v4-probe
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
cd ${CS598_ROOT}/version2/probes/matrix_2026-12-11
: "${CMD:?set CMD}"
echo "Node $(hostname) cmd: ${CMD}  $(date)"
"${PYTHON:-python3}" -u ${CMD}
echo "finished $(date)"
