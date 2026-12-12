"""Same-budget control for the MaRs-VQA pipeline (2026-12-12): a majority vote over N sampled direct answers.

For every item the Direct-T prompt (cs598_cvh `direct`: prompts.DIRECT + grid image + option images, max 16 tokens) is
sampled N times at temperature T in one request (vLLM `n`), each sample is parsed with the team's parse_choice, and the
most frequent valid letter is the answer (unparseable samples do not vote; a tie goes to the earlier letter).
N = 42 = the number of calls the v5m pipeline makes per puzzle (about 42; the pipeline does not log a per-item count).
No decomposition, no agents: this isolates "more samples of the same single call".

    python vote_control_2026-12-12.py test|dev|all <out.jsonl> [server] [N] [T]
"""
import json, os, random, sys, collections, threading, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

C = Path(__import__("os").environ["CS598_ROOT"]); T_ = C / 'cs598_cvh'
sys.path.insert(0, str(T_ / 'src'))
import prompts                                            # noqa: E402
from data import load_manifest, grid_parts, option_parts  # noqa: E402
from llm import LLM, user                                 # noqa: E402
from parsing import parse_choice                          # noqa: E402

subset, outp = sys.argv[1], sys.argv[2]
server = sys.argv[3] if len(sys.argv) > 3 else 'h100a'
N = int(sys.argv[4]) if len(sys.argv) > 4 else 42
TEMP = float(sys.argv[5]) if len(sys.argv) > 5 else 0.7
URL = f"http://{open(C / 'server' / f'endpoint_{server}').read().strip()}/v1/chat/completions"
KEY = open(C / 'server' / 'api_key').read().strip()
MODEL = 'Qwen/Qwen3-VL-8B-Instruct'

key = {r['id']: r for r in map(json.loads, open(T_ / 'data/processed/key.jsonl'))}
items = load_manifest(T_ / 'data/processed/manifest_mars.jsonl')
clusters = sorted({key[it.id]['cluster'] for it in items})
dev = set(random.Random(0).sample(clusters, 16))          # the same development split as mars_v5m (seed 0)
items = [it for it in items if subset == 'all' or (key[it.id]['cluster'] in dev) == (subset == 'dev')]


def solve(it):
    wire, _ = LLM._wire([user(prompts.DIRECT, *grid_parts(it, with_cells=False), *option_parts(it))])
    body = {'model': MODEL, 'messages': wire, 'max_tokens': 16, 'temperature': TEMP, 'top_p': 1.0, 'n': N}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                 headers={'Content-Type': 'application/json', 'Authorization': f'Bearer {KEY}'})
    for attempt in range(4):
        try:
            resp = json.loads(urllib.request.urlopen(req, timeout=600).read())
            break
        except Exception as e:                            # noqa: BLE001
            if attempt == 3:
                raise
    outs = [c['message']['content'] or '' for c in resp['choices']]
    votes = collections.Counter(p for p in (parse_choice(o, it.labels) for o in outs) if p)
    pred = max(it.labels, key=lambda L: (votes[L], -it.labels.index(L))) if votes else None
    return {'id': it.id, 'gold': key[it.id]['gold'], 'pred': pred, 'votes': dict(votes), 'n': N, 'temperature': TEMP,
            'invalid': N - sum(votes.values())}


done = {json.loads(l)['id'] for l in open(outp)} if os.path.exists(outp) else set()
todo = [it for it in items if it.id not in done]
print(len(items), 'items,', len(todo), 'to run; N =', N, 'T =', TEMP, flush=True)
lock = threading.Lock(); fh = open(outp, 'a')
with ThreadPoolExecutor(int(os.environ.get('WORKERS', '6'))) as pool:
    for i, r in enumerate(pool.map(solve, todo), 1):
        with lock:
            fh.write(json.dumps(r) + '\n'); fh.flush()
        if i % 40 == 0 or i == len(todo):
            print(f'[{i}/{len(todo)}]', flush=True)
fh.close()
res = [json.loads(l) for l in open(outp)]
print(f"vote N={N} T={TEMP}: {100 * sum(r['pred'] == r['gold'] for r in res) / len(res):.1f}% on {len(res)} items; "
      f"invalid samples {sum(r['invalid'] for r in res)}")
