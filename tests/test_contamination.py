from contamination import canonical_repo, find_overlaps, jaccard, shingles


def test_jaccard_identical_and_disjoint():
    a = shingles("never use print for logging in library code")
    assert jaccard(a, a) == 1.0
    assert jaccard(a, shingles("completely different words go here today friends")) == 0.0


def test_fork_maps_to_source_and_case_folds():
    forks = {"someone/Repo": "Owner/Repo"}
    assert canonical_repo("SomeOne/repo", forks) == "owner/repo"


def test_planted_overlaps_are_caught():
    bench = [{"id": "b1", "repo": "owner/repo", "rule": "Never use print for logging; use the logging module.",
              "diff": "+print('x')\n"}]
    train = [
        {"id": "t1", "repo": "someone/repo", "rule": "Prefer tabs.", "diff": "+a = 1\n"},  # fork of bench repo
        {"id": "t2", "repo": "x/y", "rule": "never use print for logging, use the logging module", "diff": "+b\n"},
        {"id": "t3", "repo": "z/w", "rule": "Keep functions short.", "diff": "+print('x')\n"},  # exact diff
        {"id": "t4", "repo": "q/r", "rule": "Document public APIs with docstrings.", "diff": "+def f(): pass\n"},
    ]
    hits = find_overlaps(train, bench, forks={"someone/repo": "owner/repo"})
    assert {h["train_id"] for h in hits} == {"t1", "t2", "t3"}
    assert {h["reason"] for h in hits} == {"repo", "rule_near_dup", "diff_exact"}
