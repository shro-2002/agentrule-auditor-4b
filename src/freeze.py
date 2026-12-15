"""Freeze benchmark v1 from the owner sheets (plus adjudication, if done).

Usage (from the repository root):
    python3 src/freeze.py --check   # public: verifies the released benchmark against the frozen manifest
    python3 src/freeze.py           # historical: wrote data/benchmark_v1/ + the manifest from the private label sheets
v1 is immutable: a second freeze is refused; a changed item means v2.

The frozen file data/benchmark_v1/b_real.jsonl is not published. The released file adds three metadata fields per row
and withholds source excerpts for 33 rows; `verify_benchmark` checks every row it can against the frozen per-item
hashes, so `--check` works on a public clone. When the private frozen file is present, it is checked directly instead.
"""
import csv
import hashlib
import os
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

SHEETS = Path("labelling")
GOLD = Path(os.environ.get("GOLD_DIR", "labelling"))  # labelling/ai when gold comes from the AI annotator
BENCH = Path("data/benchmark_v1/b_real.jsonl")
MANIFEST = Path("manifests/benchmark_v1.json")
PROMPTS = Path("src/prompts.py")  # vendored renderer; same bytes as the file hashed at freeze
DIFF_CHARS = 9000  # renderer budget fixed at freeze; the pilot's 3,000 cut decisive lines on the median B2 diff
MIN_ITEMS, MIN_REPOS = 180, 40  # roadmap section 3


def read_csv(path):
    return list(csv.DictReader(open(path))) if path.exists() else []


def owner_gold(pairs_rows, random_rows, key):
    """Item id -> {label, quote, lines}. Pairs count only when the '-' code breaks a normative rule."""
    gold = {}
    for r in pairs_rows:
        if r["before_breaks_rule"] != "yes":
            continue
        ev = {"quote": r["gold_rule_quote"], "lines": r["gold_lines"]}
        ids = key[r["item_id"]]
        gold[ids["b2"]] = {"label": "POLICY_CONFLICT", **ev}
        after = {"yes": "VALID", "no": "POLICY_CONFLICT"}.get(r["after_complies"])
        if after:
            gold[ids["b3"]] = {"label": after, **({"quote": "", "lines": ""} if after == "VALID" else ev)}
    for r in random_rows:
        if r["label"]:
            gold[r["item_id"]] = {"label": r["label"], "quote": r["gold_rule_quote"], "lines": r["gold_lines"]}
    return gold


def apply_adjudication(gold, rows):
    out = dict(gold)
    for r in rows:
        if r.get("final_label"):
            # keep the owner's independent label: human-only gold is scored separately
            out[r["item_id"]] = {**out[r["item_id"]], "label": r["final_label"], "owner_label": out[r["item_id"]]["label"]}
    return out


def load_gold():
    key = json.load(open(SHEETS / "key.json"))
    pairs = read_csv(GOLD / "pairs_A.csv") + read_csv(GOLD / "pairs_B.csv")
    gold = owner_gold(pairs, read_csv(GOLD / "random.csv"), key)
    return apply_adjudication(gold, read_csv(GOLD / "adjudication.csv"))


def build_items(gold, all_items):
    items = []
    for row, meta in all_items:
        if row["id"] in gold:
            g = gold[row["id"]]
            items.append({"id": row["id"], **meta, "gold_label": g["label"], "gold_label_owner": g.get("owner_label", g["label"]), "gold_rule_quote": g["quote"],
                          "gold_lines": g["lines"], "input": row})
    return sorted(items, key=lambda i: i["id"])


def sha(data):
    return hashlib.sha256(data).hexdigest()


def freeze(items, allow_small=False):
    if MANIFEST.exists():
        raise SystemExit(f"{MANIFEST} exists: v1 is immutable. Changes go to v2.")
    repos = {i["repo"] for i in items}
    if not allow_small and (len(items) < MIN_ITEMS or len(repos) < MIN_REPOS):
        raise SystemExit(f"{len(items)} items / {len(repos)} repos is below the {MIN_ITEMS}/{MIN_REPOS} minimum. "
                         "Label more, or rerun with --allow-small and report the shortfall.")
    lines = [json.dumps(i, sort_keys=True) + "\n" for i in items]
    BENCH.parent.mkdir(parents=True, exist_ok=True)
    BENCH.write_text("".join(lines))
    labels = {}
    for i in items:
        labels[i["gold_label"]] = labels.get(i["gold_label"], 0) + 1
    manifest = {"version": 1, "frozen_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "file": str(BENCH), "sha256": sha(BENCH.read_bytes()), "items": len(items), "repos": len(repos),
                "labels": labels, "suites": {s: sum(i["suite"] == s for i in items) for s in ("B2", "B3", "B3r")},
                "renderer": {"diff_chars": DIFF_CHARS, "prompts_sha256": sha(PROMPTS.read_bytes())},
                "item_sha256": {i["id"]: sha(line.encode()) for i, line in zip(items, lines)}}
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(manifest, indent=1))
    return manifest


def check():
    from verify_benchmark import RELEASE, verify
    manifest = json.load(open(MANIFEST))
    problems = []
    if BENCH.exists():  # owner workspace: the private frozen file itself
        if sha(BENCH.read_bytes()) != manifest["sha256"]:
            problems.append("benchmark file hash changed")
    elif RELEASE.exists():  # public clone: rebuild the frozen bytes from the release (src/verify_benchmark.py)
        problems += verify(RELEASE, MANIFEST)["problems"]
    else:
        problems.append(f"neither {BENCH} nor {RELEASE} is present")
    if sha(PROMPTS.read_bytes()) != manifest["renderer"]["prompts_sha256"]:
        problems.append("prompts.py changed since freeze")
    return problems


def load_bench():
    """Benchmark rows in frozen form: the private frozen file if present, else the release with its added fields removed."""
    if BENCH.exists():
        return [json.loads(line) for line in open(BENCH)]
    from verify_benchmark import RELEASE, frozen_rows
    return frozen_rows(RELEASE)


def main(argv):
    if "--check" in argv:
        problems = check()
        print("\n".join(problems) or "benchmark v1 intact")
        raise SystemExit(1 if problems else 0)
    from build_second_label_inputs import all_items
    m = freeze(build_items(load_gold(), all_items()), allow_small="--allow-small" in argv)
    print(json.dumps({k: m[k] for k in ("items", "repos", "labels", "suites", "sha256")}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
