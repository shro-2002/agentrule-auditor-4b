"""Repo-disjoint dev split and balanced real-only SFT file from the audited pool.

Input: data/train/clean_pool.jsonl and data/train/audit_summary.json (from src/audit_train.py).
Output: data/train/train_real_v1.jsonl, data/train/dev_v1.jsonl, data/train/split_manifest.json.

Split unit is the GitHub org (so dev is repo- and org-disjoint from train); about 10% of repos go to dev,
drawn separately from orgs with policy rows and orgs with STALE_FACT rows only. Per split: every
POLICY_CONFLICT and VALID row is kept; STALE_FACT is capped at the policy row count (so at most 50% of
rows) and at 3 rows per repo, drawn from A1 first when A1's audit error rate is lower than A2's.

Run from model-repo/ with PYTHONPATH=src: python3 src/split_train.py
"""
import hashlib
import json
import math
import random
from collections import Counter, defaultdict

from audit_train import CLEAN, SEED, SUMMARY, TRAIN, load, prompts, render_user, write_jsonl

TRAIN_OUT = TRAIN / "train_real_v1.jsonl"
DEV_OUT = TRAIN / "dev_v1.jsonl"
MANIFEST = TRAIN / "split_manifest.json"
DEV_FRACTION = 0.10
MAX_STALE_PER_REPO = 3
META = ("repo", "sha", "license", "provenance", "bucket", "pair_id")


def org(repo):
    return repo.lower().split("/")[0]


def label(row):
    return json.loads(row["target"])["label"]


def dev_orgs(rows, rng):
    """Orgs for dev: ~DEV_FRACTION of repos, drawn separately from orgs with and without policy rows."""
    repos_by_org = defaultdict(set)
    for r in rows:
        repos_by_org[org(r["repo"])].add(r["repo"].lower())
    policy_orgs = {org(r["repo"]) for r in rows if r["provenance"] == "real_policy_heuristic"}
    chosen = set()
    for stratum in (sorted(policy_orgs), sorted(set(repos_by_org) - policy_orgs)):
        target = math.ceil(DEV_FRACTION * sum(len(repos_by_org[o]) for o in stratum))
        taken = 0
        for o in rng.sample(stratum, len(stratum)):
            if taken >= target:
                break
            chosen.add(o)
            taken += len(repos_by_org[o])
    return chosen


def stale_order(rows, a1_first, rng):
    a1 = [r for r in rows if r["bucket"] == "A1"]
    a2 = [r for r in rows if r["bucket"] == "A2"]
    if a1_first:
        return rng.sample(a1, len(a1)) + rng.sample(a2, len(a2))
    both = a1 + a2
    return rng.sample(both, len(both))  # proportional in expectation


def assemble(rows, a1_first, rng):
    policy = [r for r in rows if r["provenance"] == "real_policy_heuristic"]
    per_repo, stale = Counter(), []
    for r in stale_order([r for r in rows if label(r) == "STALE_FACT"], a1_first, rng):
        if len(stale) >= len(policy):
            break
        if per_repo[r["repo"].lower()] < MAX_STALE_PER_REPO:
            per_repo[r["repo"].lower()] += 1
            stale.append(r)
    picked = sorted(policy + stale, key=lambda r: r["id"])
    return rng.sample(picked, len(picked))


def to_sft(row):
    out = {"id": row["id"], "system": prompts.OPTIMISED_SYSTEM, "prompt": render_user(row),
           "completion": row["target"], "label": label(row)}
    out.update({k: row[k] for k in META if k in row})
    return out


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def describe(rows):
    return {"rows": len(rows), "by_label": dict(Counter(r["label"] for r in rows)),
            "by_provenance": dict(Counter(r["provenance"] for r in rows)),
            "by_bucket": dict(Counter(r["bucket"] for r in rows)),
            "repos": sorted({r["repo"].lower() for r in rows})}


def main():
    rows = load(CLEAN)
    summary = json.loads(SUMMARY.read_text())
    rate = {b: summary[b]["after_deterministic_filters"]["any_error_rate"] for b in ("A1", "A2")}
    a1_first = rate["A1"] < rate["A2"]
    rng = random.Random(SEED)
    dev = dev_orgs(rows, rng)
    splits = {"train": [r for r in rows if org(r["repo"]) not in dev],
              "dev": [r for r in rows if org(r["repo"]) in dev]}
    for name, path in (("train", TRAIN_OUT), ("dev", DEV_OUT)):
        write_jsonl(path, [to_sft(r) for r in assemble(splits[name], a1_first, rng)])
    manifest = {
        "seed": SEED, "diff_budget_chars": 9000, "system_prompt": "prompts.OPTIMISED_SYSTEM",
        "stale_order": "A1 before A2" if a1_first else "A1 and A2 proportional",
        "audit_any_error_rate_after_filters": rate,
        "source": {"clean_pool": str(CLEAN.relative_to(TRAIN.parents[1])), "clean_pool_sha256": sha256(CLEAN),
                   "clean_pool_rows": len(rows)},
        "dev_orgs": sorted(dev),
        "files": {},
    }
    for name, path in (("train", TRAIN_OUT), ("dev", DEV_OUT)):
        manifest["files"][path.name] = {"split": name, "sha256": sha256(path), **describe(load(path))}
    MANIFEST.write_text(json.dumps(manifest, indent=1) + "\n")
    print(json.dumps({f: {k: v for k, v in d.items() if k != "repos"} | {"repos": len(d["repos"])}
                      for f, d in manifest["files"].items()}, indent=1))


if __name__ == "__main__":
    main()
