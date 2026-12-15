import hashlib
import json
from collections import Counter

import pytest

from audit_train import NETWORK, bench_records, identities, pilot_records, quality_filters, separation_hits, wilson
from split_train import DEV_OUT, MANIFEST, MAX_STALE_PER_REPO, TRAIN_OUT

NEEDS_DATA = pytest.mark.skipif(not (TRAIN_OUT.exists() and DEV_OUT.exists() and NETWORK.exists()),
                                reason="restricted training data (data/train/) is not published")
LABELS = {"VALID", "STALE_FACT", "SUPERSEDED_DECISION", "POLICY_CONFLICT", "INSUFFICIENT_EVIDENCE"}


def rows(path):
    return [json.loads(line) for line in open(path)]


def names_orgs_roots(repos, network):
    names, orgs, roots = set(), set(), set()
    for repo in repos:
        n, o, r = identities(repo, network)
        names, orgs, roots = names | n, orgs | o, roots | r
    return names, orgs, roots


def split_identities():
    network = json.loads(NETWORK.read_text())
    return network, {name: names_orgs_roots({r["repo"] for r in rows(p)}, network)
                     for name, p in (("train", TRAIN_OUT), ("dev", DEV_OUT))}


@NEEDS_DATA
def test_train_and_dev_are_repo_and_org_disjoint():
    _, ids = split_identities()
    assert ids["train"][0] and ids["dev"][0]
    assert not ids["train"][0] & ids["dev"][0]
    assert not ids["train"][1] & ids["dev"][1]


@NEEDS_DATA
def test_no_split_repo_or_org_in_benchmark_or_pilot():
    network, ids = split_identities()
    bench = names_orgs_roots({b["repo"] for b in bench_records()}, network)
    pilot = names_orgs_roots(pilot_records()[1], network)
    for names, orgs, _ in ids.values():
        for other in (bench, pilot):
            assert not names & other[0]
            assert not orgs & other[1]


@NEEDS_DATA
def test_no_fork_network_overlap_with_benchmark():
    network, ids = split_identities()
    bench_roots = names_orgs_roots({b["repo"] for b in bench_records()}, network)[2]
    for _, _, roots in ids.values():
        assert not roots & bench_roots


@NEEDS_DATA
def test_every_completion_parses_with_a_consistent_label():
    for path in (TRAIN_OUT, DEV_OUT):
        for r in rows(path):
            t = json.loads(r["completion"])
            assert t["label"] in LABELS and t["label"] == r["label"], r["id"]
            assert isinstance(t["evidence"], str) and t["evidence"], r["id"]
            assert t["repair"] is None or t["label"] in {"STALE_FACT", "SUPERSEDED_DECISION"}, r["id"]
            assert r["system"] and r["prompt"].startswith("Instruction file: "), r["id"]


@NEEDS_DATA
def test_mix_caps_and_complete_policy_pairs():
    for path in (TRAIN_OUT, DEV_OUT):
        part = rows(path)
        stale = [r for r in part if r["label"] == "STALE_FACT"]
        assert len(stale) * 2 <= len(part)
        assert max(Counter(r["repo"].lower() for r in stale).values()) <= MAX_STALE_PER_REPO
        pairs = Counter(r["pair_id"] for r in part if r.get("pair_id"))
        assert set(pairs.values()) == {2}


@NEEDS_DATA
def test_manifest_hashes_match_files():
    files = json.loads(MANIFEST.read_text())["files"]
    for path in (TRAIN_OUT, DEV_OUT):
        assert files[path.name]["sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        assert files[path.name]["rows"] == len(rows(path))


def a2_row(token, repair, diff="diff --git a/x b/x\n+y"):
    return {"bucket": "A2", "provenance": "real_path", "old_entry": [f"see `{token}`"], "code_diff": diff}, {
        "evidence": f"Quoted path {token} was already missing before the change and is still missing after it.",
        "repair": repair}


def test_a2_filters():
    assert "a2_repair_keeps_missing_path" in quality_filters(*a2_row("src/a.py", "see `src/a.py` now"))
    assert "a2_token_not_a_repo_path" in quality_filters(*a2_row("tests/path/to/test.py", "x"))
    assert "a2_token_not_a_repo_path" in quality_filters(*a2_row("10.11/11.8/12.3", "x"))
    assert "a2_empty_code_diff" in quality_filters(*a2_row("src/a.py", "see `src/b.py`", diff=""))
    assert quality_filters(*a2_row("src/a.py", "see `src/b.py`")) == []


def test_policy_overlap_filter():
    row = {"bucket": "policy_fix", "provenance": "real_policy_heuristic",
           "old_entry": ["Never call `format!()` for Core Erlang fragments; use docvec"],
           "code_diff": "--- a/x\n+++ b/x\n-format!(\"x\")\n+docvec![x]"}
    assert quality_filters(row, {}) == []
    unrelated = {**row, "code_diff": "--- a/x\n+++ b/x\n-let queue = 1\n+let list = 2"}
    assert quality_filters(unrelated, {}) == ["policy_rule_diff_overlap_lt2"]


@NEEDS_DATA
def test_separation_flags_benchmark_repo_and_org():
    repo = bench_records()[0]["repo"]
    fake = [{"id": "a", "repo": repo, "sha": "0", "old_entry": ["x"], "code_diff": ""},
            {"id": "b", "repo": repo.split("/")[0] + "/not-in-benchmark", "sha": "0", "old_entry": ["y"],
             "code_diff": ""}]
    assert separation_hits(fake, {}) == {"a": "benchmark_repo", "b": "benchmark_org"}


def test_wilson_interval():
    assert wilson(0, 30) == [0.0, 0.114]
    assert wilson(12, 30) == [0.246, 0.577]
