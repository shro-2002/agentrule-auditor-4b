"""Upload the final training file raw and launch one AutoScientist SFT run on Qwen3.5-4B (owner-approved only).

Usage: python3 src/launch_autoscientist.py --approved-ceiling N
Checks the credit balance (free estimate call) before upload, after upload and after launch; stops if the upload cost
anything, and records every step in manifests/credit_ledger.jsonl. The API key comes from the environment only.
"""
import json
import sys
import time
from pathlib import Path

from adaption import Adaption

LEDGER, RESERVE = Path("manifests/credit_ledger.jsonl"), 250
TRAIN = "data/train/final_train.csv"
CONFIG = {"model": "Qwen/Qwen3.5-4B", "training_method": "instruction", "max_iterations": 2}


def balance(c):
    return c.datasets.invent(dataset_prompt="balance check", rows=100, estimate=True).available_credits


def log(entry):
    with LEDGER.open("a") as f:
        f.write(json.dumps({"ts": time.time(), **entry}) + "\n")


def main(ceiling):
    c = Adaption()
    start = balance(c)
    if start - ceiling < RESERVE:
        raise SystemExit(f"ceiling {ceiling} would breach the {RESERVE} reserve (balance {start})")
    ds = c.datasets.upload_file(TRAIN, name="policy-audit-train-v1", processing_mode="raw",
                                column_mapping={"prompt": "prompt", "completion": "completion"})
    while (status := c.datasets.get(dataset_id=ds.dataset_id).status) not in ("succeeded", "failed", "ready"):
        time.sleep(15)
    after_upload = balance(c)
    log({"item": "dataset_upload_raw", "dataset_id": ds.dataset_id, "status": status, "balance_before": start,
         "balance_after": after_upload})
    if status == "failed" or after_upload != start:
        raise SystemExit(f"stopped: upload status {status}, balance {start} -> {after_upload}")
    run = c.autoscientist.create(dataset_id=ds.dataset_id, idempotency_key="policy-audit-sft-v1", **CONFIG)
    log({"item": "autoscientist_launch", "run_id": run.id, "config": CONFIG, "ceiling": ceiling, "balance_before": after_upload})
    print(json.dumps({"dataset_id": ds.dataset_id, "run_id": run.id, "status": run.status, "model": run.model,
                      "max_iterations": run.max_iterations}, indent=1))


if __name__ == "__main__":
    main(float(sys.argv[sys.argv.index("--approved-ceiling") + 1]))
