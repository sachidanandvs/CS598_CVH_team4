"""Run in the cogsense env: checks protocol_parts() == what eval_lvip feeds the model,
for every benchmark item (text pieces and image files, in order)."""
import base64, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = __import__("os").environ["CS598_ROOT"] + "/Cognition-MLLM/cogsense/Code"
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(CODE, "evaluation"))
import eval_lvip as E
from agentic.protocol import protocol_parts, extract_answer
E.encode_image_to_base64 = lambda p: base64.b64encode(("PATH:" + p).encode()).decode()
root = os.path.join(CODE, "data/CogSense-Bench")
bad = 0
for line in open(os.path.join(root, "CogSense-Bench.jsonl")):
    e = json.loads(line)
    msgs = E.make_chat_input(e, root)
    sys_txt = msgs[0]["content"]
    ref = [("text", f"{sys_txt}\n\n")]
    for it in msgs[1]["content"]:
        if it["type"] == "text":
            ref.append(("text", it["text"]))
        else:
            ref.append(("image", base64.b64decode(it["image_url"]["url"].split(",")[1]).decode()[5:]))
    mine = protocol_parts(e, root)
    if ref != mine:
        bad += 1
        if bad < 3: print("MISMATCH", e["problem_id"], ref[:3], mine[:3])
for t, n in [("<answer>B</answer>", 4), ("C", 8), ("The answer is D.", 4), ("", 4), ("Option E maybe", 4)]:
    assert E.extract_answer(t, n) == extract_answer(t, n), t
print("items mismatching:", bad)
