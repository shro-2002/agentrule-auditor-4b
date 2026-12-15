"""Build owner labelling sheets for B2/B3 pairs and B3r controls.

Provenance that could bias the labeller (commit messages, PR titles, search queries, heuristic
confidence, match scores) is never written to the sheets. Opaque ids map back to candidate ids
only through labelling/key.json, which the labeller does not need to open.

Usage: python src/build_sheets.py   (run from model-repo/)
"""
import csv
import hashlib
import json
import random
from pathlib import Path

SEED = 20261201
SALT = "sheet-v1"
CONTEXT_LINES = 8
OUT = Path("labelling")
LABELS = "VALID | POLICY_CONFLICT | INSUFFICIENT_EVIDENCE | STALE_FACT | SUPERSEDED_DECISION"


def load(path):
    return [json.loads(line) for line in open(path)]


def opaque(prefix, candidate_id):
    return f"{prefix}-{hashlib.sha256((SALT + candidate_id).encode()).hexdigest()[:6]}"


def rule_excerpt(row):
    lines = row["rule_file_text"].splitlines()
    centre = int(row["rule_line_number"]) - 1
    if centre >= len(lines):  # rule file text was cut before the rule line at mining time
        return f">> {centre + 1:4d}  {row['rule_text_at_parent']}\n   (rest of the rule file was cut at mining time; open the link for context)"
    lo, hi = max(0, centre - CONTEXT_LINES), min(len(lines), centre + CONTEXT_LINES + 1)
    return "\n".join(f"{'>>' if i == centre else '  '} {i + 1:4d}  {lines[i]}" for i in range(lo, hi))


def rule_url(row, sha):
    return f"https://github.com/{row['repo']}/blob/{sha}/{row['rule_file_path']}#L{row['rule_line_number']}"


def page(item_id, row, sha, diff, truncated, questions):
    note = "\n_(diff was cut at mining time; open the link only if the visible part does not decide it)_" if truncated else ""
    return (f"# {item_id}\n\nRepo: `{row['repo']}`  Rule file: `{row['rule_file_path']}` line {row['rule_line_number']}"
            f"  ([file at this commit]({rule_url(row, sha)}))\n\n## Rule clause\n\n> {row['rule_text_at_parent']}\n\n"
            f"## Rule file around the clause\n\n```\n{rule_excerpt(row)}\n```\n\n## Code change\n\n```diff\n{diff}\n```{note}\n\n"
            f"## Questions (answer in the CSV)\n\n{questions}\n")


PAIR_Q = ("1. `before_breaks_rule`: did the code *before* this change (the `-` lines) break the rule? yes / no / unclear\n"
          "2. `after_complies`: does the code *after* the change (the `+` lines) comply? yes / no / unclear\n"
          "3. `gold_rule_quote`: copy the exact rule words that decide it\n"
          "4. `gold_lines`: file and the decisive `-` line(s), e.g. `src/a.rs: // TODO remove`\n")
RANDOM_Q = ("1. `in_scope`: does this rule apply to this change at all? yes / no / unclear\n"
            f"2. `label`: one of {LABELS}\n"
            "3. `gold_rule_quote`: the exact rule words that decide it (blank if VALID and out of scope)\n"
            "4. `gold_lines`: file and decisive `+` line(s) (blank if none)\n")


def write_set(name, items, header):
    folder = OUT / name
    folder.mkdir(parents=True, exist_ok=True)
    with open(OUT / f"{name}.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item_id", *header, "gold_rule_quote", "gold_lines", "opened_link", "notes"])
        for item_id, text in items:
            (folder / f"{item_id}.md").write_text(text)
            w.writerow([item_id] + [""] * (len(header) + 4))


def build_pairs(rows, key):
    tiers = {"A": [r for r in rows if r["confidence"] != "low"],
             "B": [r for r in rows if r["confidence"] == "low"]}
    for tier, members in tiers.items():
        random.Random(SEED).shuffle(members)
        items = []
        for r in members:
            pid = opaque("P", r["candidate_id"])
            key[pid] = {"candidate_id": r["candidate_id"], "b2": f"{pid}-v", "b3": f"{pid}-c"}
            items.append((pid, page(pid, r, r["fix_parent_sha"], r["fix_diff"], r["fix_diff_truncated"], PAIR_Q)))
        write_set(f"pairs_{tier}", items, ["before_breaks_rule", "after_complies"])


def build_random(rows, key):
    random.Random(SEED).shuffle(rows)
    items = []
    for r in rows:
        rid = opaque("R", r["candidate_id"])
        key[rid] = {"candidate_id": r["candidate_id"]}
        items.append((rid, page(rid, r, r["commit_parent_sha"], r["commit_diff"], r["commit_diff_truncated"], RANDOM_Q)))
    write_set("random", items, ["in_scope", "label"])


def main():
    key = {}
    build_pairs(load("data/candidates/b2_candidates.jsonl"), key)
    build_random(load("data/candidates/b3r_candidates.jsonl"), key)
    (OUT / "key.json").write_text(json.dumps(key, indent=1))
    print(f"{len(key)} items written to {OUT}/")


if __name__ == "__main__":
    main()
