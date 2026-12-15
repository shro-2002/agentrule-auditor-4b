import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if not (ROOT / "data" / "train" / "real_pool.jsonl").exists():
    pytest.skip("restricted training data (data/) is not published; see docs/REPRODUCIBILITY.md", allow_module_level=True)

from build_train_pool import LICENCES, POOL, PROVENANCES, exclusions

LABELS = {"VALID", "STALE_FACT", "SUPERSEDED_DECISION", "POLICY_CONFLICT", "INSUFFICIENT_EVIDENCE"}


def pool_rows():
    return [json.loads(line) for line in open(POOL)]


def test_pool_is_disjoint_from_benchmark_and_pilot():
    bench, orgs, pilot = exclusions()
    repos = {r["repo"].lower() for r in pool_rows()}
    assert repos
    assert not repos & bench
    assert not repos & pilot
    assert not {r.split("/")[0] for r in repos} & orgs


def test_no_row_is_model_labelled():
    assert {r["provenance"] for r in pool_rows()} <= PROVENANCES


def test_every_row_has_a_permissive_licence():
    assert {r["license"] for r in pool_rows()} <= LICENCES


def test_every_target_is_json_with_a_valid_label():
    for r in pool_rows():
        t = json.loads(r["target"])
        assert t["label"] in LABELS, r["id"]
        assert isinstance(t["evidence"], str) and t["evidence"], r["id"]
        assert t["repair"] is None or t["label"] in {"STALE_FACT", "SUPERSEDED_DECISION"}, r["id"]
