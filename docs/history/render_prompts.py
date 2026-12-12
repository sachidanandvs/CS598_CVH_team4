"""Render the exact user turn eval_lvip.py sends, with <image: path> placeholders."""
import json, sys
code = sys.argv[1]
sys.path.insert(0, code + "/evaluation")
import eval_lvip as E
E.encode_image_to_base64 = lambda p: "PATH::" + p
rows = {r["problem_id"]: r for r in map(json.loads, open(code + "/data/CogSense-Bench/CogSense-Bench.jsonl"))}
root = code + "/data/CogSense-Bench"
for pid in map(int, sys.argv[2:]):
    e = rows[pid]
    msgs = E.make_chat_input(e, root)
    sysp = msgs[0]["content"]
    out = [sysp + "\n\n"]
    for it in msgs[1]["content"]:
        if it["type"] == "text":
            out.append(it["text"])
        else:
            out.append("<image: " + it["image_url"]["url"].split("PATH::")[1].replace(root + "/", "") + ">")
    print(f"===== problem {pid} | {e['reasoning_category']} | {e['data_source']} | gt {e['solution']}")
    print("".join(out))
    print()
