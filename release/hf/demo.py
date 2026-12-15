"""AgentRule-Auditor-4B demo: run the three bundled examples (policy conflict, stale fact, compliant change).
Needs a GPU with ~10 GB free. Usage: python demo.py"""
import json

import torch

import prompts
from guard import guard
from load_adapter import RECOMMENDED_BASE_REVISION, load

# fails loudly if any adapter tensor is dropped; see load_adapter.py on the revision
model, tok = load("Qwen/Qwen3.5-4B", ".", revision=RECOMMENDED_BASE_REVISION)
for ex in json.load(open("demo_examples.json")):
    text = prompts.OPTIMISED_SYSTEM + "\n\n" + ex["input"]
    # same path as the verified evaluation script: render to text, then tokenize
    chat = tok.apply_chat_template([{"role": "user", "content": text}], add_generation_prompt=True,
                                   tokenize=False, enable_thinking=False)
    enc = tok(chat, return_tensors="pt").to(model.device)
    with torch.no_grad():
        out = model.generate(**enc, max_new_tokens=320, do_sample=False)
    pred = prompts.parse_output(tok.decode(out[0, enc["input_ids"].shape[1]:], skip_special_tokens=True))
    entry = ex["input"].split("Entry:\n", 1)[1].split("\n\nNeighbouring", 1)[0]
    print(f"expected {ex['gold']:16s} got {json.dumps(guard(entry, pred))}")
