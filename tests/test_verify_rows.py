import copy
import json

from verify_rows import verify

ENTRY = "- Never call `print()` in library code; use the `logging` module."
DIFF = "@@ -1,2 +1,3 @@\n def run():\n+    print('starting')\n     return 1\n"
SENT = {"id": "r1", "entry": ENTRY, "diff": DIFF, "context": "## Rules", "gold": "POLICY_CONFLICT"}
GOOD_OUT = {"label": "POLICY_CONFLICT", "rule_quote": "Never call `print()` in library code",
            "evidence": {"file": "lib.py", "hunk": 0},
            "rationale": "The added line calls print in library code, which the rule forbids."}


def returned(out=None, **changes):
    row = copy.deepcopy(SENT)
    row.update(changes)
    row["completion"] = json.dumps(out if out is not None else GOOD_OUT)
    return row


def test_good_row_kept():
    assert verify(SENT, returned()) == []


def bad_rows():
    o = copy.deepcopy
    flip = o(GOOD_OUT); flip["label"] = "VALID"
    fake = o(GOOD_OUT); fake["rule_quote"] = "Always use print for debugging"
    hunk = o(GOOD_OUT); hunk["evidence"]["hunk"] = 3
    rewrite = o(GOOD_OUT); rewrite["rationale"] = "Update the rule to: - Calling `print()` is fine in library code."
    rewrite["proposed_entry"] = "- Calling `print()` is fine in library code."
    leak = o(GOOD_OUT); leak["rationale"] = "Commit subject says fix per AGENTS.md, so R03_violate."
    return [
        ("parse", returned(None) | {"completion": "not json"}),
        ("label_flip", returned(flip)),
        ("evidence", returned(fake)),
        ("evidence", returned(hunk)),
        ("rewrite", returned(rewrite)),
        ("input_modified", returned(diff=DIFF.replace("starting", "begin"))),
        ("input_modified", returned(entry=ENTRY + " Prefer it.")),
        ("leak", returned(leak)),
    ]


def test_every_seeded_bad_row_rejected_for_the_right_reason():
    for want, row in bad_rows():
        reasons = verify(SENT, row)
        assert want in reasons, (want, reasons)


def test_detection_rate_on_seeded_set_is_total():
    bad = [row for _, row in bad_rows()] * 7  # 56 known-bad rows
    good = [returned() for _ in range(50)]
    assert all(verify(SENT, r) for r in bad)
    assert not any(verify(SENT, r) for r in good)
