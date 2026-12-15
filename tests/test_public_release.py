"""Checks that run on a public clone: benchmark integrity and headline metrics from the published predictions."""
import json

import pytest

import freeze
from verify_benchmark import ADDED_FIELDS, RELEASE, frozen_line, verify
from verify_metrics import SYSTEMS, macro_recall

HEADLINE = {"s2": 0.1849, "s3": 0.2454, "s3u": 0.2392, "s6_9b": 0.2771, "tuned": 0.4625}


def test_released_benchmark_matches_the_freeze_where_excerpts_are_present():
    out = verify()
    assert out["problems"] == []
    assert out["items"] == 232
    assert out["content_verified"] + out["excerpts_withheld"] == 232
    assert out["excerpts_withheld"] == 33


def test_verifier_detects_a_changed_label(tmp_path):
    rows = [json.loads(l) for l in open(RELEASE)]
    rows = [r for r in rows if not r["excerpt_withheld"]] + [r for r in rows if r["excerpt_withheld"]]
    rows[0]["gold_label"] = "VALID" if rows[0]["gold_label"] != "VALID" else "POLICY_CONFLICT"
    tampered = tmp_path / "bench.jsonl"
    tampered.write_text("".join(json.dumps(r) + "\n" for r in rows))
    problems = verify(tampered)["problems"]
    assert any(rows[0]["id"] in p for p in problems)


def test_only_documented_fields_are_added_and_withheld_rows_carry_no_excerpt():
    for line in open(RELEASE):
        row = json.loads(line)
        assert all(k in row for k in ADDED_FIELDS)
        assert set(json.loads(frozen_line(row))) == set(row) - set(ADDED_FIELDS)
        if row["excerpt_withheld"]:
            assert not {"input", "gold_rule_quote", "gold_lines"} & set(row) and row["license"] is None


def test_freeze_check_passes_on_public_files():
    assert freeze.check() == []


@pytest.mark.parametrize("system", sorted(SYSTEMS))
def test_headline_balanced_accuracy_from_published_predictions(system):
    bench = freeze.load_bench()
    preds = {r["id"]: r for r in map(json.loads, open(SYSTEMS[system]))}
    assert set(preds) == {b["id"] for b in bench}
    pairs = [(b["gold_label"], preds[b["id"]]["label"]) for b in bench]
    assert round(macro_recall(pairs), 4) == HEADLINE[system]
