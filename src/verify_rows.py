"""Verification of rows returned by Adaptive Data: keep a row only if every check passes."""

import json
import re

from evidence import structural_valid

INPUT_FIELDS = ("entry", "diff", "context")
REQUIRED = ("label", "rule_quote", "evidence", "rationale")
NO_REWRITE_LABELS = {"POLICY_CONFLICT", "VALID"}
REWRITE = re.compile(r"\b(update|change|rewrite|edit|amend|relax)\b.{0,25}\b(rule|entry|instruction)", re.I)
LEAK = re.compile(r"commit (subject|message)|pull request title|\bPR title|\bR\d\d_(violate|comply|erode)\b", re.I)


def verify(sent, returned, judge=None):
    """Return the list of failure reasons (empty means keep). judge(sent, out) -> bool is the blind check."""
    reasons = [f for f in ["input_modified"] if any(sent[k] != returned.get(k) for k in INPUT_FIELDS)]
    try:
        out = json.loads(returned["completion"])
        assert isinstance(out, dict) and all(k in out for k in REQUIRED)
    except (ValueError, AssertionError, KeyError, TypeError):
        return reasons + ["parse"]
    if out["label"] != sent["gold"]:
        reasons.append("label_flip")
    if not structural_valid(out, sent["entry"], sent["diff"]):
        reasons.append("evidence")
    proposed = out.get("proposed_entry")
    if sent["gold"] in NO_REWRITE_LABELS and ((proposed and proposed != sent["entry"]) or REWRITE.search(out["rationale"])):
        reasons.append("rewrite")
    if LEAK.search(json.dumps(out)):
        reasons.append("leak")
    if judge is not None and not reasons and not judge(sent, out):
        reasons.append("judge_reject")
    return reasons
