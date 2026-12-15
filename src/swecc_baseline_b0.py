"""B0: independent deterministic baseline for the SWE-CC external set (see docs/supplementary/SWE_CC_PROTOCOL.md).

Sees only the rendered model input. If the rule text states a limit "N characters/chars/columns",
predicts POLICY_CONFLICT when any added diff line is longer than N; otherwise VALID.
Does not use the SWE-CC checkers.

Usage: python baseline_b0.py <ext_inputs.jsonl> <preds_b0.jsonl>
"""
import json
import re
import sys

LIMIT = re.compile(r"(\d+)\s*(?:characters|chars|columns)", re.I)


def predict(item):
    limit = LIMIT.search(" ".join(item["old_entry"]))
    if not limit:
        return "VALID"
    added = [l[1:] for l in item["code_diff"].splitlines() if l.startswith("+") and not l.startswith("+++")]
    return "POLICY_CONFLICT" if any(len(l) > int(limit.group(1)) for l in added) else "VALID"


def main(inputs, out):
    with open(out, "w") as f:
        for item in map(json.loads, open(inputs)):
            f.write(json.dumps({"id": item["id"], "label": predict(item), "evidence": None, "parsed": True}) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
