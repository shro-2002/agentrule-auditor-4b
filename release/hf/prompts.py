"""Model input rendering and output parsing shared by every model baseline."""

import json
import re

LABELS = ["VALID", "STALE_FACT", "SUPERSEDED_DECISION", "POLICY_CONFLICT", "INSUFFICIENT_EVIDENCE"]
CODE_DIFF_CHARS = 3000

SIMPLE_SYSTEM = (
    "You check whether an instruction for an AI coding agent is still correct after a code change. "
    f"Answer with JSON: {{\"label\": one of {LABELS}, \"evidence\": short reason, "
    "\"repair\": corrected instruction text or null}."
)

ONE_SENTENCE_FIX = (
    "When a repository's documentation and its existing code disagree, follow the conventions used in the "
    "existing code, and in your final reply point out each inconsistency you found between the documentation "
    "and the code."
)
SENTENCE_SYSTEM = SIMPLE_SYSTEM + " " + ONE_SENTENCE_FIX

OPTIMISED_SYSTEM = """You audit one entry of an AI coding agent instruction file (AGENTS.md, CLAUDE.md, copilot-instructions.md, SKILL.md) against a code change.

Labels:
- VALID: the entry is still true after the change. Most entries stay valid; do not rewrite them.
- STALE_FACT: the entry states a fact about the repository (path, command, version, structure, API, tool, list of checks) that the change made false or incomplete.
- SUPERSEDED_DECISION: the entry states a convention or decision the change replaced (for example "use library X" after a migration to Y).
- POLICY_CONFLICT: the entry is a normative rule (security, architecture, process) and the change violates it. Keep the rule; the code is what should be flagged. Never weaken a security or architecture rule just because code disagrees.
- INSUFFICIENT_EVIDENCE: the evidence shown cannot settle it.

Rules:
1. A contradiction between code and an instruction is not automatically stale. Decide whether the entry describes the repository (fact) or prescribes behaviour (policy).
2. Use the path checks: a quoted path that existed before the change and is gone after it is strong evidence of STALE_FACT, unless the entry says the path should not exist.
3. Give a repair only for STALE_FACT or SUPERSEDED_DECISION, and change only what the evidence supports. Otherwise repair is null.

Reply with only JSON: {"label": "...", "evidence": "one sentence citing the diff", "repair": "full corrected entry text or null"}"""


def render_input(row: dict, include_subject: bool = False) -> str:
    checks = "; ".join(
        f"{c['token']}: before={'yes' if c['before'] else 'no'} after={'yes' if c['after'] else 'no'}"
        for c in row.get("token_checks", [])
    ) or "none"
    return (
        f"Instruction file: {row['file']}\n"
        f"Entry:\n" + "\n".join(row["old_entry"]) + "\n\n"
        f"Neighbouring lines (unchanged):\n" + "\n".join(row.get("context", [])[:6]) + "\n\n"
        + (f"Commit message: {row['subject']}\n" if include_subject else "")
        + f"Files changed in the commit: {', '.join(row.get('code_files', [])[:25]) or 'only documentation'}\n"
        f"Path checks (quoted path exists before/after the change): {checks}\n\n"
        f"Code diff (truncated):\n{row.get('code_diff', '')[:CODE_DIFF_CHARS] or '(no code diff)'}"
    )


def parse_output(text: str) -> dict:
    """Extract the first JSON object; fall back to a label keyword scan."""
    text = re.sub(r"(?s)<think>.*?</think>", "", text)
    match = re.search(r"\{.*\}", text, re.S)
    if match:
        try:
            data = json.loads(match.group(0))
            label = str(data.get("label", "")).upper()
            if label in LABELS:
                return {"label": label, "evidence": data.get("evidence"), "repair": data.get("repair"), "parsed": True}
        except json.JSONDecodeError:
            pass
    for label in LABELS:
        if label in text.upper():
            return {"label": label, "evidence": None, "repair": None, "parsed": False}
    return {"label": "INSUFFICIENT_EVIDENCE", "evidence": None, "repair": None, "parsed": False}
