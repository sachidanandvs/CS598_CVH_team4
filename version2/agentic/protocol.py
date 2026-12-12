"""Exact copy of the paper's evaluation protocol (Cognition-MLLM eval_lvip.py).

We cannot import eval_lvip in the client environment (it pulls torch and
transformers), so the prompt builders and the answer extraction are copied
here. tests/check_protocol.py verifies, in the cogsense env, that
protocol_parts() renders exactly what eval_lvip.make_chat_input + call_model
feed the model (same text, same images, same order) for all 1000 items.
"""
from __future__ import annotations

import os
import re

SYSTEM_PROMPT = ("You are a visual reasoning assistant. Analyze the pattern in the given examples "
                 "and select the correct answer from the provided options. You MUST output the final answer first.")


def option_letters(entry) -> list[str]:
    labels = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
    n = len(entry['options'])
    return [labels[i] if i < len(labels) else str(i) for i in range(n)]


def _arc(entry, root):
    p = [("text", f"{entry['problem']}\n\n")]
    num_patterns = len(entry.get("pattern", []))
    if num_patterns > 0:
        p.append(("text", f"Pattern examples ({num_patterns} before-after pairs):\n"))
        for k, it in enumerate(entry["pattern"]):
            p.append(("text", f"\nExample {k+1} - Before:"))
            p.append(("image", os.path.join(root, it['before_image_path'])))
            p.append(("text", "After:"))
            p.append(("image", os.path.join(root, it['after_image_path'])))
    letters = [chr(ord('A') + i) for i in range(len(entry.get("options", [])))]
    p.append(("text", "\n\nAnswer choices:"))
    for i, op in enumerate(entry['options']):
        p.append(("text", f"\n{letters[i]}:"))
        p.append(("image", os.path.join(root, op)))
    p.append(("text", f"\n\nPlease select the correct answer from options {'/'.join(letters)}.\n"
                      "Provide your answer in the format: <answer>X</answer> where X is the option letter."))
    return p


def _mc(entry, root):
    p = [("text", f"{entry['problem']}\n\nQuestion image(s):\n")]
    path = entry['path']
    if isinstance(path, str):
        path = [path]
    for i, ip in enumerate(path):
        if len(path) > 1:
            p.append(("text", f"\nQuestion image {i+1}:"))
        p.append(("image", os.path.join(root, ip)))
    letters = option_letters(entry)
    p.append(("text", "\n\nChoices:"))
    for i, op in enumerate(entry['options']):
        p.append(("text", f"\n{letters[i]}:"))
        p.append(("image", os.path.join(root, op)))
    p.append(("text", "\n\nPlease respond with ONLY the letter of your answer (e.g., 'A', 'B', 'C', etc.)."))
    return p


def protocol_parts(entry, root) -> list:
    """The single user message eval_lvip.call_model builds: system prompt text first."""
    body = _arc(entry, root) if "pattern" in entry else _mc(entry, root)
    return [("text", f"{SYSTEM_PROMPT}\n\n")] + body


def answer_letters(entry) -> list[str]:
    if "pattern" in entry:
        return [chr(ord('A') + i) for i in range(len(entry['options']))]
    return option_letters(entry)


# ---------------------------------------------------------------- scoring (verbatim)
def extract_answer(response_text, num_options):
    if not response_text:
        return None, False
    matches = re.findall(r'<answer>\s*([A-Z])\s*</answer>', response_text, re.IGNORECASE)
    for m in reversed(matches):
        answer = m.upper()
        if ord(answer) < ord('A') + num_options:
            return answer, True
    matches = re.findall(
        r'(?:final\s+answer(?:\s+is)?|答案是|answer\s+is|answer)\s*[:：]?\s*\(?([A-Z])\)?\b|\\boxed\{\s*([A-Z])\s*\}',
        response_text,
        re.IGNORECASE,
    )
    for m in reversed(matches):
        answer = (m[0] or m[1]).upper()
        if ord(answer) < ord('A') + num_options:
            return answer, True
    leading = re.match(r'^\s*\(?([A-Z])\)?(?:\s*$|[\s.:,)])', response_text)
    if leading:
        answer = leading.group(1)
        if ord(answer) < ord('A') + num_options:
            return answer, True
    letters = re.findall(r'\b([A-Z])\b', response_text)
    valid_letters = [l for l in letters if ord(l) < ord('A') + num_options]
    if valid_letters:
        return valid_letters[-1], True
    return None, False


def gt_letter(entry) -> str:
    return extract_answer(entry['solution'], 26)[0]
