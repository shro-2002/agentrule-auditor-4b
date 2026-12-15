import json
from functools import lru_cache
from pathlib import Path

import pytest

from gen_policy import CHECKERS, RULES, generate, hunks_ok, rule_words, unified

NEEDS_DATA = pytest.mark.skipif(not Path("data/candidates/b2_candidates.jsonl").exists(),
                                reason="generate() filters against restricted mining candidates (data/), not published")


@lru_cache(maxsize=1)
def generated():
    rows, _, _ = generate(7, n_train=112, n_dev=48)
    return rows, rows["train"] + rows["dev"]


def added(row):
    return " ".join(l[1:] for l in row["code_diff"].split("\n") if l.startswith("+") and not l.startswith("+++")).lower()


def test_hunk_header_counts_are_checked():
    diff, _ = unified("a.py", "x\ny\nz", "x\ny2\nz\nw")
    assert hunks_ok(diff) and "@@ -1,3 +1,4 @@" in diff
    assert not hunks_ok(diff.replace("+1,4", "+1,5"))


@NEEDS_DATA
def test_generated_hunk_headers_are_valid():
    assert all(hunks_ok(r["code_diff"]) for r in generated()[1])


@NEEDS_DATA
def test_splits_balanced_and_family_disjoint():
    ROWS, ALL = generated()
    assert {r["family"] for r in ROWS["train"]}.isdisjoint({r["family"] for r in ROWS["dev"]})
    labels = [json.loads(r["target"])["label"] for r in ALL]
    assert labels.count("POLICY_CONFLICT") == labels.count("VALID")


@NEEDS_DATA
def test_subtle_rows_avoid_rule_words_and_hard_negatives_use_them():
    _, ALL = generated()
    for r in ALL:
        words = rule_words(r["old_entry"][0])
        if r["kind"] == "subtle_violation":
            assert not any(w in added(r) for w in words)
        if r["kind"] == "hard_negative":
            changed = " ".join(l[1:] for l in r["code_diff"].split("\n") if l[:1] in "+-").lower()
            assert any(w in changed for w in words)


def test_checker_flags_a_planted_violation():
    _, info = unified("app/x.py", "def f():\n    pass", 'def f():\n    token = "ghp_abcdefghijklmnop"')
    sem = RULES["F01"][0][1]
    assert CHECKERS["F01"](sem, [info]) and not CHECKERS["F01"](sem, [dict(info, added=['    token = os.environ["T"]'])])


@NEEDS_DATA
def test_generation_is_seeded():
    assert generate(7, n_train=112, n_dev=48)[0] == generated()[0]
