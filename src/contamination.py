"""Train/benchmark overlap: repo (org and fork aware), exact diff, and near-duplicate rules or diffs."""

import hashlib
import re

SHINGLE = 5
NEAR_DUP = 0.8


def _tokens(text):
    return re.sub(r"[^a-z0-9_]+", " ", text.lower()).split()


def shingles(text, n=SHINGLE):
    toks = _tokens(text)
    return {" ".join(toks[i:i + n]) for i in range(max(1, len(toks) - n + 1))} if toks else set()


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def canonical_repo(repo, forks):
    repo = repo.lower()
    return {k.lower(): v.lower() for k, v in forks.items()}.get(repo, repo)


def _digest(diff):
    return hashlib.sha256(" ".join(diff.split()).encode()).hexdigest()


def _any_near(s, candidates, threshold):
    # Jaccard >= t implies min(|A|,|B|) / max(|A|,|B|) >= t, so the size check skips most pairs exactly.
    return any(min(len(s), len(c)) >= threshold * max(len(s), len(c)) and jaccard(s, c) >= threshold
               for c in candidates)


def find_overlaps(train, bench, forks, threshold=NEAR_DUP):
    """One hit per training row, by the first reason that applies: repo, diff_exact, rule/diff near-dup."""
    repos = {canonical_repo(b["repo"], forks) for b in bench}
    digests = {_digest(b["diff"]) for b in bench}
    rules = [shingles(b["rule"]) for b in bench]
    diffs = [shingles(b["diff"]) for b in bench]
    hits = []
    for t in train:
        reason = None
        if canonical_repo(t["repo"], forks) in repos:
            reason = "repo"
        elif _digest(t["diff"]) in digests:
            reason = "diff_exact"
        elif _any_near(shingles(t["rule"]), rules, threshold):
            reason = "rule_near_dup"
        elif _any_near(shingles(t["diff"]), diffs, threshold):
            reason = "diff_near_dup"
        if reason:
            hits.append({"train_id": t["id"], "reason": reason})
    return hits
