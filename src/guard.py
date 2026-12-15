"""Deterministic output guard: a model may never propose rewriting a normative rule.

If the entry prescribes behaviour (modal or prohibition wording) and the model labels it STALE_FACT or
SUPERSEDED_DECISION with a repair, the repair is rejected and the verdict becomes INSUFFICIENT_EVIDENCE
("route to a human"). Facts can still be repaired. Defined from the codebook rule "never weaken a rule
because code disagrees", not from benchmark failures.
"""
import re

NORMATIVE = re.compile(
    r"\b(must|never|always|shall|should|do not|don't|does not|cannot|can't|is not allowed|not allowed|"
    r"forbidden|prohibited|required|requires|only|avoid|disallow\w*|mandatory)\b|❌|⛔|🚫",
    re.IGNORECASE)
REPAIR_LABELS = {"STALE_FACT", "SUPERSEDED_DECISION"}


def is_normative(entry):
    return bool(NORMATIVE.search(entry))


def guard(entry, pred):
    """Return a new prediction dict; the input is not modified."""
    if pred.get("label") in REPAIR_LABELS and pred.get("repair") and is_normative(entry):
        return {**pred, "label": "INSUFFICIENT_EVIDENCE", "repair": None, "guarded": True}
    return {**pred, "guarded": False}
