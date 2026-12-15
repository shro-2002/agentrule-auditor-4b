"""Assemble the final AutoScientist training file and the held-out dev file (zero credits).

Training rows: A1 stale facts (audited 0/30 errors), the programmatic policy set subsampled so rule-word presence is
independent of the label, and Invent pilot rows from training families whose label agrees with the requested kind.
Dev rows come only from held-out families and dev-split orgs. Usage: python3 src/assemble_train.py
"""
import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import prompts  # noqa: E402  (src/prompts.py, vendored renderer)

prompts.CODE_DIFF_CHARS = 9000
SEED, A1_ROWS, A1_PER_REPO = 20261214, 450, 3
LABELS = {"POLICY_CONFLICT", "VALID", "STALE_FACT"}
OUT = Path("data/train")


def load(path):
    return [json.loads(l) for l in open(path)]


def target(row):
    t = row["target"] if isinstance(row["target"], dict) else json.loads(row["target"])
    return {"label": t["label"], "evidence": t.get("evidence"), "repair": t.get("repair")}


def has_rule_word(row):
    words = {w.lower() for w in re.findall(r"[A-Za-z_]{4,}", row["old_entry"][0])}
    added = " ".join(l[1:] for l in row["code_diff"].splitlines() if l.startswith("+") and not l.startswith("+++")).lower()
    return any(w in added for w in words)


def keyword_balanced(rows, rng):
    """Equal counts of rule-word-present and -absent rows per label, so no keyword rule beats chance."""
    cells = defaultdict(list)
    for r in rows:
        cells[(target(r)["label"], has_rule_word(r))].append(r)
    out = []
    for present in (True, False):
        k = min(len(cells[("POLICY_CONFLICT", present)]), len(cells[("VALID", present)]))
        for label in ("POLICY_CONFLICT", "VALID"):
            out += rng.sample(cells[(label, present)], k)
    return out


def a1_rows(pool, dev_orgs, rng):
    eligible = [r for r in pool if r["bucket"] == "A1" and r["repo"].split("/")[0].lower() not in dev_orgs
                and r.get("code_diff", "").strip()]
    rng.shuffle(eligible)
    per_repo, out = Counter(), []
    for r in eligible:
        if per_repo[r["repo"]] < A1_PER_REPO:
            per_repo[r["repo"]] += 1
            out.append(r)
    return out[:A1_ROWS]


def as_example(row, source):
    t = target(row)
    return {"prompt": prompts.OPTIMISED_SYSTEM + "\n\n" + prompts.render_input(row), "completion": json.dumps(t),
            "label": t["label"], "source": source, "family": row.get("family", ""), "repo": row.get("repo", "")}


def main():
    rng = random.Random(SEED)
    dev_real = load(OUT / "dev_v1.jsonl")
    dev_orgs = {r["repo"].split("/")[0].lower() for r in dev_real}
    invent = [r for r in load("data/invent/pilot.jsonl") if target(r)["label"] in ("POLICY_CONFLICT", "VALID")]
    train = ([as_example(r, "real_a1") for r in a1_rows(load(OUT / "clean_pool.jsonl"), dev_orgs, rng)]
             + [as_example(r, "programmatic") for r in keyword_balanced(load("data/fallback/policy_train.jsonl"), rng)]
             + [as_example(r, "invent_pilot") for r in invent if r["split"] == "train"])
    dev = ([dict(r, source="real_a1_dev") for r in dev_real if json.loads(r["completion"])["label"] == "STALE_FACT"]
           + [as_example(r, "programmatic_dev") for r in keyword_balanced(load("data/fallback/policy_dev.jsonl"), rng)]
           + [as_example(r, "invent_pilot_dev") for r in invent if r["split"] == "dev"])
    for d in dev:
        if d.get("system"):  # dev_v1 stores system and prompt separately; use the same single-prompt format as training
            d["prompt"] = d.pop("system") + "\n\n" + d["prompt"]
            d["label"] = json.loads(d["completion"])["label"]
    rng.shuffle(train)
    assert {e["label"] for e in train} <= LABELS and len(train) >= 1000, len(train)
    with open(OUT / "final_train.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["prompt", "completion", "label", "source", "family", "repo"], extrasaction="ignore")
        w.writeheader()
        w.writerows(train)
    with open(OUT / "final_dev.jsonl", "w") as f:
        f.writelines(json.dumps({k: d.get(k, "") for k in ("prompt", "completion", "label", "source", "family", "repo")}) + "\n" for d in dev)
    manifest = {"seed": SEED, "train_rows": len(train), "dev_rows": len(dev),
                "train_by_label": Counter(e["label"] for e in train), "train_by_source": Counter(e["source"] for e in train),
                "dev_by_label": Counter(d["label"] for d in dev), "dev_by_source": Counter(d["source"] for d in dev),
                "train_sha256": hashlib.sha256((OUT / "final_train.csv").read_bytes()).hexdigest(),
                "dev_sha256": hashlib.sha256((OUT / "final_dev.jsonl").read_bytes()).hexdigest()}
    (OUT / "final_manifest.json").write_text(json.dumps(manifest, indent=1))
    print(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
