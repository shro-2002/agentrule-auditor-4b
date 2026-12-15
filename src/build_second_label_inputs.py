"""Write blind second-labeller inputs in the pilot renderer's row format (no commit text, no heuristics).

B2 item (`-v`): the reversed fix diff, whose `+` lines are the violating code at the parent commit.
B3 item (`-c`): the fix diff. B3r item: the sampled commit diff. Ids match the owner sheets.
Usage: python src/build_second_label_inputs.py OUT_DIR   (run from model-repo/)
"""
import json
import shutil
import sys
from pathlib import Path

from build_sheets import load, opaque
from diff_reverse import reverse_diff

CONTEXT = 3


def neighbours(row):
    lines = row["rule_file_text"].splitlines()
    centre = int(row["rule_line_number"]) - 1
    return lines[max(0, centre - CONTEXT):centre] + lines[centre + 1:centre + 1 + CONTEXT]


def item(item_id, row, diff):
    return {"id": item_id, "file": row["rule_file_path"], "old_entry": [row["rule_text_at_parent"]],
            "context": neighbours(row), "code_files": row["changed_files"], "code_diff": diff}


def all_items():
    """Every candidate item as (model input row, metadata). Shared with the benchmark freeze."""
    out = []
    for r in load("data/candidates/b2_candidates.jsonl"):
        pid = opaque("P", r["candidate_id"])
        out.append((item(f"{pid}-v", r, reverse_diff(r["fix_diff"])), {"repo": r["repo"], "pair_id": pid, "suite": "B2"}))
        out.append((item(f"{pid}-c", r, r["fix_diff"]), {"repo": r["repo"], "pair_id": pid, "suite": "B3"}))
    for r in load("data/candidates/b3r_candidates.jsonl"):
        out.append((item(opaque("R", r["candidate_id"]), r, r["commit_diff"]), {"repo": r["repo"], "pair_id": None, "suite": "B3r"}))
    return out


def main(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    items = [row for row, _ in all_items()]
    with open(out / "second_label_inputs.jsonl", "w") as f:
        f.writelines(json.dumps(i) + "\n" for i in items)
    shutil.copy("src/prompts.py", out / "prompts.py")
    print(f"{len(items)} items -> {out}")


if __name__ == "__main__":
    main(sys.argv[1])
