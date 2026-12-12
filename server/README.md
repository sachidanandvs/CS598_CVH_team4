# server/

Scripts find the model server through two small files in this folder. Neither is committed.

| File | Content |
|---|---|
| `endpoint_<NAME>` | one line, `host:port` of an OpenAI-compatible vLLM server. `<NAME>` is the last argument of the probe scripts (`h100a`, `v2h100` in our runs; any name works). |
| `api_key` | one line, the key the server was started with (`--api-key`). Keep it private (mode 600). |

`version2/vllm_server.sbatch` and `cs598_cvh/scripts_slurm/vllm_server.sbatch` start a server as a Slurm job and write both files. Without Slurm:

```
vllm serve Qwen/Qwen3-VL-8B-Instruct --host 0.0.0.0 --port 8000 --api-key "$(cat server/api_key)" \
  --max-model-len 131072 --limit-mm-per-prompt '{"image": 256, "video": 0}' --enable-prefix-caching \
  --generation-config vllm --gpu-memory-utilization 0.90 --max-num-seqs 64 --seed 0 --mm-processor-cache-gb 0
echo "localhost:8000" > server/endpoint_local
```

We used vLLM 0.11.2 on one H100. `--mm-processor-cache-gb 0` avoids an engine crash ("Expected a cached item for mm_hash") under heavy concurrent multi-image load.
