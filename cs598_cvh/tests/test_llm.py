"""Wrapper tests against a local stub of the chat-completions endpoint."""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from llm import LLM, summarize_costs, system, user  # noqa: E402


class Stub(BaseHTTPRequestHandler):
    requests: list = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        Stub.requests.append(body)
        out = json.dumps({
            "choices": [{"message": {"content": f"reply {len(Stub.requests)}"},
                         "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 7},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


@pytest.fixture()
def llm(tmp_path):
    Stub.requests = []
    srv = HTTPServer(("127.0.0.1", 0), Stub)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield LLM(f"http://127.0.0.1:{srv.server_port}/v1", "stub-model",
              tmp_path / "cache", tmp_path / "calls.jsonl")
    srv.shutdown()


def test_images_cache_and_cost_log(llm, tmp_path):
    img = tmp_path / "a.png"
    Image.new("RGB", (8, 8), "red").save(img)
    msgs = [system("be brief"), user("what is this?", img)]
    kw = dict(item_id="x1", method="direct", step="answer", max_tokens=16)

    first = llm.chat(msgs, **kw)
    assert first == "reply 1"
    sent = Stub.requests[0]
    assert sent["model"] == "stub-model" and sent["temperature"] == 0.0
    assert sent["messages"][0] == {"role": "system", "content": "be brief"}
    kinds = [p["type"] for p in sent["messages"][1]["content"]]
    assert kinds == ["text", "image_url"]
    assert sent["messages"][1]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")

    # identical call -> cache, no new request
    assert llm.chat(msgs, **kw) == "reply 1"
    assert len(Stub.requests) == 1

    # a different sample index, or different image bytes, is a new call
    assert llm.chat(msgs, **kw, sample_idx=1) == "reply 2"
    Image.new("RGB", (8, 8), "blue").save(img)
    assert llm.chat(msgs, **kw) == "reply 3"
    assert len(Stub.requests) == 3

    rows = [json.loads(x) for x in llm.log_path.read_text().splitlines()]
    assert [r["cached"] for r in rows] == [False, True, False, False]
    assert all(r["prompt_tokens"] == 100 and r["completion_tokens"] == 7 for r in rows)

    # the cached repeat is not double counted
    cost = summarize_costs(llm.log_path)[("direct", "x1")]
    assert cost == {"calls": 3, "prompt_tokens": 300, "completion_tokens": 21}
