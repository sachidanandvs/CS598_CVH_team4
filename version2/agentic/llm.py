"""Thin client for the vLLM OpenAI-compatible server.

* Messages are a list of parts: ("text", str) or ("image", path | PIL.Image).
  They are sent as ONE user message, exactly as eval_lvip.call_model does
  (no system role; any system text is the first text part).
* Every call is cached on disk (append-only JSONL, one file per process tag),
  keyed by the text, the image bytes and the sampling settings, so re-runs and
  resumed jobs cost nothing.
* yes_prob() reads P(Yes) from the first-token logprobs, not from the text.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import math
import os
import threading
import time
from pathlib import Path

import requests
from PIL import Image

Part = tuple  # ("text", str) | ("image", str | Path | Image.Image)


def _png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


_SAVE_LOCK = threading.Lock()


class _ImageStore:
    """Caches file bytes / base64 / digests so a 19-image prompt is not re-read each call."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._files: dict[str, tuple[str, str]] = {}

    def encode(self, img) -> tuple[str, str]:
        """Returns (sha1 digest, base64)."""
        if isinstance(img, Image.Image):
            with _SAVE_LOCK:   # PIL's save() is not thread-safe on one Image shared by concurrent calls
                raw = _png_bytes(img)
            return hashlib.sha1(raw).hexdigest(), base64.b64encode(raw).decode()
        key = str(img)
        with self._lock:
            hit = self._files.get(key)
        if hit:
            return hit
        raw = Path(key).read_bytes()
        val = (hashlib.sha1(raw).hexdigest(), base64.b64encode(raw).decode())
        with self._lock:
            if len(self._files) > 4000:
                self._files.clear()
            self._files[key] = val
        return val


class LLMError(RuntimeError):
    pass


class Client:
    def __init__(self, base_url: str, api_key: str, model: str, cache_dir: Path | str,
                 tag: str = "main", timeout: float = 300, retries: int = 4) -> None:
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        self.model = model
        self.timeout = timeout
        self.retries = retries
        self.images = _ImageStore()
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._cache: dict[str, dict] = {}
        for f in sorted(self.cache_dir.glob("cache_*.jsonl")):
            with open(f) as fh:
                for line in fh:
                    try:
                        rec = json.loads(line)
                        self._cache[rec["k"]] = rec["v"]
                    except Exception:  # torn last line of a killed job
                        continue
        self._fh = open(self.cache_dir / f"cache_{tag}_{os.getpid()}.jsonl", "a")
        self._lock = threading.Lock()
        self._local = threading.local()
        self.stats = {"calls": 0, "cached": 0, "prompt_tokens": 0, "completion_tokens": 0}

    # ------------------------------------------------------------------
    def _session(self) -> requests.Session:
        s = getattr(self._local, "s", None)
        if s is None:
            s = self._local.s = requests.Session()
        return s

    def chat(self, parts: list[Part], max_tokens: int, temperature: float = 0.0,
             top_logprobs: int = 0, seed: int | None = None) -> dict:
        content, digest_parts = [], []
        for kind, val in parts:
            if kind == "text":
                content.append({"type": "text", "text": val})
                digest_parts.append(["t", val])
            elif kind == "image":
                dig, b64 = self.images.encode(val)
                content.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}})
                digest_parts.append(["i", dig])
            else:
                raise ValueError(kind)
        body = {"model": self.model, "messages": [{"role": "user", "content": content}],
                "max_tokens": max_tokens, "temperature": temperature}
        if temperature > 0 and seed is not None:
            body["seed"] = seed
        if top_logprobs:
            body["logprobs"] = True
            body["top_logprobs"] = top_logprobs
        key = hashlib.sha256(json.dumps(
            [digest_parts, max_tokens, temperature, top_logprobs, seed], ensure_ascii=False
        ).encode()).hexdigest()
        with self._lock:
            hit = self._cache.get(key)
        if hit is not None:
            with self._lock:
                self.stats["cached"] += 1
            return dict(hit, cached=True)

        last = None
        for attempt in range(self.retries):
            try:
                r = self._session().post(self.url, headers=self.headers, json=body, timeout=self.timeout)
                if r.status_code == 200:
                    data = r.json()
                    break
                last = f"HTTP {r.status_code}: {r.text[:300]}"
                if r.status_code == 400:  # bad request will not fix itself
                    raise LLMError(last)
            except requests.RequestException as e:
                last = repr(e)
            time.sleep(min(60, 5 * 2 ** attempt))
        else:
            raise LLMError(last)

        ch = data["choices"][0]
        lp = []
        if top_logprobs and ch.get("logprobs") and ch["logprobs"].get("content"):
            for tok in ch["logprobs"]["content"]:
                lp.append({"t": tok["token"], "lp": tok["logprob"],
                           "top": [[c["token"], c["logprob"]] for c in tok.get("top_logprobs", [])]})
        u = data.get("usage") or {}
        val = {"text": ch["message"]["content"] or "", "logprobs": lp,
               "finish": ch.get("finish_reason"),
               "pt": u.get("prompt_tokens", 0), "ct": u.get("completion_tokens", 0)}
        with self._lock:
            self._cache[key] = val
            self._fh.write(json.dumps({"k": key, "v": val}, ensure_ascii=False) + "\n")
            self._fh.flush()
            self.stats["calls"] += 1
            self.stats["prompt_tokens"] += val["pt"]
            self.stats["completion_tokens"] += val["ct"]
        return dict(val, cached=False)

    # ------------------------------------------------------------------
    def yes_prob(self, parts: list[Part]) -> tuple[float, dict]:
        """P(Yes) / (P(Yes)+P(No)) from the first generated token."""
        out = self.chat(parts, max_tokens=1, temperature=0.0, top_logprobs=20)
        return yes_from_logprobs(out["logprobs"]), out


def yes_from_logprobs(lp: list[dict]) -> float:
    if not lp:
        return 0.5
    y = n = 0.0
    for tok, l in lp[0]["top"]:
        w = tok.strip().strip("*").lower()
        if w in ("yes", "true"):
            y += math.exp(l)
        elif w in ("no", "false"):
            n += math.exp(l)
    if y + n < 1e-6:
        return 0.5
    return y / (y + n)


def letter_dist(lp: list[dict], letters: list[str]) -> dict[str, float] | None:
    """Distribution over option letters at the first generated position whose
    chosen token is an option letter (position 0 for a bare letter answer,
    after '<answer>' for the ARC template)."""
    def norm(tok: str) -> str:  # ARC answers tokenise as '<' 'answer' '>B' '</' ...
        return tok.strip().lstrip(">(").strip()

    for pos in lp:
        if norm(pos["t"]) in letters:
            mass = {L: 0.0 for L in letters}
            for tok, l in pos["top"]:
                t = norm(tok)
                if t in mass:
                    mass[t] += math.exp(l)
            z = sum(mass.values())
            if z <= 0:
                return None
            return {L: v / z for L, v in mass.items()}
    return None
