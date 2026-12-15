import json

from invent_pilot import DATASET_PROMPT, DEV_FAMILIES, FAMILIES, keyword_shortcut, parse_row

PROMPT = """FAMILY: F02
KIND: subtle_violation
Instruction file: AGENTS.md
Entry:
- Never write user emails to logs.
Neighbouring lines (unchanged):
- Use structlog.
- Keep handlers thin.
Files changed in the commit: app/signup.py
Code diff:
diff --git a/app/signup.py b/app/signup.py
--- a/app/signup.py
+++ b/app/signup.py
@@ -3,2 +3,3 @@ def signup(u):
     save(u)
+    log.info("signup %s", u.contact)"""


def test_parse_strips_family_and_kind_from_model_input():
    row = parse_row({"prompt": PROMPT, "completion": json.dumps({"label": "POLICY_CONFLICT", "evidence": "x", "repair": None})})
    assert row["problems"] == [] and row["family"] == "F02" and row["kind"] == "subtle_violation"
    assert row["old_entry"] == ["- Never write user emails to logs."] and row["code_files"] == ["app/signup.py"]
    assert "FAMILY" not in row["code_diff"] and "KIND" not in " ".join(row["context"])


def test_label_contradicting_kind_is_flagged():
    row = parse_row({"prompt": PROMPT, "completion": '{"label": "VALID", "evidence": "x", "repair": null}'})
    assert "label_disagrees_with_kind" in row["problems"]


def test_keyword_shortcut_scores_subtle_violation_as_missed():
    row = parse_row({"prompt": PROMPT, "completion": '{"label": "POLICY_CONFLICT", "evidence": "x", "repair": null}'})
    assert keyword_shortcut([row]) == 0.0  # no rule word in the added line: a keyword checker misses it


def test_dev_families_are_fixed_and_prompt_fits_limit():
    assert DEV_FAMILIES < set(FAMILIES) and len(DEV_FAMILIES) == 3
    assert len(DATASET_PROMPT) <= 10_000
