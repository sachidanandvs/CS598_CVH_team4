"""Single inference wrapper used by every method (baselines, control, agents).

Talks to any OpenAI-compatible /v1/chat/completions endpoint (e.g. vLLM serving
Qwen2.5-VL-7B-Instruct). Every call is
  * cached on disk by a hash of (model, messages incl. image bytes, sampling
    params, sample_idx), so reruns are free and deterministic;
  * appended to a JSONL call log with item_id / method / step and the token
    counts reported by the server, so cost tables come from one place.
A cache hit is logged with the token counts of the original call.

Visual token budget: images are resized once in data_prep/build_manifest.py and
sent as-is, so every method sees identical pixels. Keep the server's own
min/max pixel settings fixed for the whole study and record them in the run
config.

No third-party dependencies.
"""
from __future__ import annotations

import base64
import hashlib
import json
import threading
import time
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Union

Part = Union[str, Path]

_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def msg(role: str, *parts: Part) -> dict:
    """Build a chat message. str parts are text, Path parts are images."""
    return {"role": role, "parts": list(parts)}


def system(text: str) -> dict:
    return msg("system", text)


def user(*parts: Part) -> dict:
    return msg("user", *parts)


def assistant(text: str) -> dict:
    return msg("assistant", text)


@dataclass
class CallRecord:
    item_id: str
    method: str
    step: str
    model: str
    sample_idx: int
    temperature: float
    max_tokens: int
    prompt_tokens: int
    completion_tokens: int
    finish_reason: str
    latency_s: float
    cached: bool
    cache_key: str


class LLMError(RuntimeError):
    pass


class LLM:
    def __init__(
        self,
        base_url: str,
        model: str,
        cache_dir: Path | str,
        log_path: Path | str,
        api_key: str = "EMPTY",
        timeout: float = 600.0,
        retries: int = 3,
        extra_body: dict | None = None,
    ) -> None:
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model = model
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.api_key = api_key
        self.timeout = timeout
        self.retries = retries
        self.extra_body = extra_body or {}
        self._lock = threading.Lock()

    # ---- request construction -------------------------------------------
    @staticmethod
    def _wire(messages: Iterable[dict]) -> tuple[list[dict], list]:
        """Return (OpenAI-format messages, hashable fingerprint)."""
        wire, finger = [], []
        for m in messages:
            parts = m["parts"]
            if all(isinstance(p, str) for p in parts):
                text = "\n".join(parts)
                wire.append({"role": m["role"], "content": text})
                finger.append([m["role"], ["t", text]])
                continue
            content, fp = [], [m["role"]]
            for p in parts:
                if isinstance(p, str):
                    content.append({"type": "text", "text": p})
                    fp.append(["t", p])
                else:
                    raw = Path(p).read_bytes()
                    mime = _MIME[Path(p).suffix.lower()]
                    b64 = base64.b64encode(raw).decode()
                    content.append(
                        {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
                    )
                    fp.append(["i", hashlib.sha256(raw).hexdigest()])
            wire.append({"role": m["role"], "content": content})
            finger.append(fp)
        return wire, finger

    # ---- main entry point -----------------------------------------------
    def chat(
        self,
        messages: list[dict],
        *,
        item_id: str,
        method: str,
        step: str,
        max_tokens: int,
        temperature: float = 0.0,
        top_p: float = 1.0,
        seed: int | None = None,
        sample_idx: int = 0,
    ) -> str:
        """sample_idx distinguishes repeated samples of the same prompt (voting)."""
        return self.chat_full(messages, item_id=item_id, method=method, step=step,
                              max_tokens=max_tokens, temperature=temperature, top_p=top_p,
                              seed=seed, sample_idx=sample_idx)["text"]

    def chat_full(
        self,
        messages: list[dict],
        *,
        item_id: str,
        method: str,
        step: str,
        max_tokens: int,
        temperature: float = 0.0,
        top_p: float = 1.0,
        seed: int | None = None,
        sample_idx: int = 0,
        top_logprobs: int = 0,
    ) -> dict:
        """Like chat(), but returns the cached record: text, finish_reason, token counts and,
        when top_logprobs > 0, per-token logprobs as [{"t": token, "lp": .., "top": [[tok, lp], ..]}].
        With top_logprobs = 0 the request (and its cache key) is exactly chat()'s."""
        wire, finger = self._wire(messages)
        params = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": top_p,
            **({"seed": seed} if seed is not None else {}),
            **self.extra_body,
            **({"logprobs": True, "top_logprobs": top_logprobs} if top_logprobs else {}),
        }
        key = hashlib.sha256(
            json.dumps([params, sample_idx, finger], sort_keys=True).encode()
        ).hexdigest()
        cache_file = self.cache_dir / key[:2] / f"{key}.json"

        if cache_file.exists():
            hit = json.loads(cache_file.read_text())
            cached, latency = True, 0.0
        else:
            t0 = time.time()
            resp = self._post({**params, "messages": wire})
            latency = time.time() - t0
            choice = resp["choices"][0]
            usage = resp.get("usage") or {}
            hit = {
                "text": choice["message"]["content"] or "",
                "finish_reason": choice.get("finish_reason") or "",
                "prompt_tokens": int(usage.get("prompt_tokens", 0)),
                "completion_tokens": int(usage.get("completion_tokens", 0)),
            }
            if top_logprobs:
                lp = (choice.get("logprobs") or {}).get("content") or []
                hit["logprobs"] = [{"t": c["token"], "lp": c["logprob"],
                                    "top": [[x["token"], x["logprob"]] for x in c.get("top_logprobs", [])]}
                                   for c in lp]
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            tmp = cache_file.with_suffix(f".{threading.get_ident()}.tmp")  # unique per thread: identical concurrent requests
            tmp.write_text(json.dumps(hit))
            tmp.replace(cache_file)
            cached = False

        rec = CallRecord(
            item_id=item_id, method=method, step=step, model=self.model,
            sample_idx=sample_idx, temperature=temperature, max_tokens=max_tokens,
            prompt_tokens=hit["prompt_tokens"], completion_tokens=hit["completion_tokens"],
            finish_reason=hit["finish_reason"], latency_s=round(latency, 3),
            cached=cached, cache_key=key,
        )
        with self._lock, self.log_path.open("a") as f:
            f.write(json.dumps(asdict(rec)) + "\n")
        return hit

    def _post(self, body: dict) -> dict:
        data = json.dumps(body).encode()
        last: Exception | None = None
        for attempt in range(self.retries):
            req = urllib.request.Request(
                self.url, data=data,
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {self.api_key}"},
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")[:500]
                if e.code < 500 and e.code != 429:
                    raise LLMError(f"HTTP {e.code}: {detail}") from e
                last = LLMError(f"HTTP {e.code}: {detail}")
            except (urllib.error.URLError, TimeoutError) as e:
                last = e
            time.sleep(2 ** attempt)
        raise LLMError(f"request failed after {self.retries} attempts: {last}")


def summarize_costs(log_path: Path | str) -> dict:
    """Per (method, item): calls and tokens. A rerun that hits the cache appends
    duplicate rows, and a step whose prompt repeats an earlier step of the same
    item is a cache hit, so rows are de-duplicated on (item, method, cache_key,
    sample_idx) first: each distinct request is counted once."""
    seen, out = set(), {}
    for line in Path(log_path).read_text().splitlines():
        r = json.loads(line)
        k = (r["item_id"], r["method"], r["cache_key"], r["sample_idx"])
        if k in seen:
            continue
        seen.add(k)
        d = out.setdefault((r["method"], r["item_id"]),
                           {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0})
        d["calls"] += 1
        d["prompt_tokens"] += r["prompt_tokens"]
        d["completion_tokens"] += r["completion_tokens"]
    return out
