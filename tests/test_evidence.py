from evidence import semantic_scores, span_iou, structural_valid

DIFF = "@@ -1,2 +1,3 @@\n def run():\n+    print('starting')\n     return 1\n"
ENTRY = "- Never call `print()` in library code; use the `logging` module."


def test_structural_checks_quote_and_hunk():
    assert structural_valid({"rule_quote": "Never call `print()`", "evidence": {"hunk": 0}}, ENTRY, DIFF)
    assert not structural_valid({"rule_quote": "Never call print", "evidence": {"hunk": 0}}, ENTRY, DIFF)
    assert not structural_valid({"rule_quote": "Never call `print()`", "evidence": {"hunk": 1}}, ENTRY, DIFF)


def test_span_iou():
    assert span_iou((0, 10), (0, 10)) == 1.0
    assert span_iou((0, 10), (5, 15)) == 5 / 15
    assert span_iou((0, 5), (6, 9)) == 0.0


def test_structurally_valid_but_semantically_wrong_quote_scores_low():
    gold = {"clause": (2, 37), "lines": [2]}  # "Never call `print()` in library code"
    out = {"rule_quote": "use the `logging` module", "evidence": {"hunk": 0, "lines": [2]}}
    s = semantic_scores(out, ENTRY, gold)
    assert structural_valid(out, ENTRY, DIFF)
    assert s["clause_iou"] < 0.5 and s["lines_hit"] is True and s["correct"] is False
