"""Reproduce the AgentRule-Auditor-4B headline number on Kaggle (2xT4, internet on).
Inputs (Kaggle datasets): the model folder (adapter_config.json, adapter_model.safetensors, load_adapter.py, prompts.py)
and agentrule_auditor_bench_v1.jsonl. Settings match the reported run: fp16, greedy, batch 4, 4,608 input tokens,
320 new tokens, 9,000-char diffs, transformers 5.26.0. Prints balanced accuracy and per-class recall on the items whose excerpts are published.

Before scoring it prints the SHA-256 of the adapter weights, the benchmark file and prompts.py, and the runtime
versions, so a run log shows which artefacts it used. Installation is kept identical to the verified release-check
run (only transformers is pinned; peft and accelerate were unpinned there and their versions were not recorded)."""
import glob, hashlib, json, os, platform, subprocess, sys
from importlib import metadata
from collections import Counter
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "transformers==5.26.0", "peft", "accelerate"], check=True)
subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "-q", "torchao"], check=True)  # peft rejects Kaggle's torchao 0.10
import torch  # noqa: E402

MODEL_DIR = os.path.dirname(glob.glob("/kaggle/input/**/adapter_model.safetensors", recursive=True)[0])
BENCH = glob.glob("/kaggle/input/**/agentrule_auditor_bench_v1.jsonl", recursive=True)[0]
sys.path.insert(0, MODEL_DIR)
EXPECTED = {"adapter_model.safetensors": "adac0ecc3831302d32aaf4ace95b42132784294f81852f3f18637a9f4c3bb83c",
            "agentrule_auditor_bench_v1.jsonl": "9548347771afeee44ef0f8409b7eb6f965c5959d995ca89d6ce05cd233787091",
            "prompts.py": "d14654391d1537ce8b477cc7e2c5a5fffcbbf8d1d89f94919ffe9c7f42211def"}
for path in (os.path.join(MODEL_DIR, "adapter_model.safetensors"), BENCH, os.path.join(MODEL_DIR, "prompts.py")):
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    name = os.path.basename(path)
    print(f"sha256 {name} {digest} {'OK' if digest == EXPECTED[name] else 'DIFFERS FROM THE RELEASED V1 ARTEFACT'}")
print("python", platform.python_version(), "torch", torch.__version__,
      *(f"{p} {metadata.version(p)}" for p in ("transformers", "peft", "accelerate", "huggingface_hub", "safetensors")))
print("cuda", torch.version.cuda, "gpus", torch.cuda.device_count(), [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())])
import prompts  # noqa: E402
from load_adapter import load  # noqa: E402

prompts.CODE_DIFF_CHARS = 9000
rows = [json.loads(l) for l in open(BENCH)]
# 33 rows ship without source excerpts (licence unverified at the excerpted commit), so they cannot be re-run here.
bench = [b for b in rows if not b.get("excerpt_withheld")]
LIMIT = int(os.environ.get("AGENTRULE_EVAL_LIMIT", "0"))  # smoke tests only; 0 = all scorable items
if LIMIT:
    bench = bench[:LIMIT]
print(f"scoring {len(bench)} of {len(rows)} items ({sum(1 for b in rows if b.get('excerpt_withheld'))} withheld)")
model, tok = load("Qwen/Qwen3.5-4B", MODEL_DIR)  # raises if any adapter tensor is silently dropped
tok.padding_side, tok.pad_token = "left", tok.pad_token or tok.eos_token
pred = {}
with torch.no_grad():
    for i in range(0, len(bench), 4):
        chunk = bench[i:i + 4]
        texts = [tok.apply_chat_template([{"role": "user", "content": prompts.OPTIMISED_SYSTEM + "\n\n" + prompts.render_input(b["input"])}],
                                         add_generation_prompt=True, tokenize=False, enable_thinking=False) for b in chunk]
        enc = tok(texts, return_tensors="pt", padding=True, truncation=True, max_length=4608).to(model.device)
        gen = model.generate(**enc, max_new_tokens=320, do_sample=False, pad_token_id=tok.pad_token_id)
        for b, seq in zip(chunk, gen[:, enc["input_ids"].shape[1]:]):
            pred[b["id"]] = prompts.parse_output(tok.decode(seq, skip_special_tokens=True))["label"]
tot = Counter(b["gold_label"] for b in bench)
hit = Counter(b["gold_label"] for b in bench if pred[b["id"]] == b["gold_label"])
print("balanced accuracy", round(sum(hit[c] / tot[c] for c in tot) / len(tot), 4), {c: f"{hit[c]}/{tot[c]}" for c in tot})
print("recorded predictions on the same 199 public items: 0.4747 (VALID 113/136, POLICY_CONFLICT 35/59, INSUFFICIENT_EVIDENCE 0/4)")
print("headline on all 232 items (recorded predictions; recompute with src/verify_metrics.py): 0.4625")
print("note: batches of 4 now group different items than the original 232-item run; left padding can change greedy output slightly")
