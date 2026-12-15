from build_sheets import PAIR_Q, opaque, page

ROW = {
    "repo": "acme/widget", "rule_file_path": "AGENTS.md", "rule_line_number": "2",
    "rule_text_at_parent": "- Never use print for logging.",
    "rule_file_text": "# Rules\n- Never use print for logging.\n- Use ruff.",
    "provenance_text": "fix: remove prints per AGENTS.md", "heuristic_note": "cites AGENTS.md",
    "harvest_query": '"per AGENTS.md"', "confidence": "high", "match_score": "0.93",
}


def test_page_never_contains_labeller_biasing_provenance():
    text = page("P-abc123", ROW, "deadbeef", "-print(x)\n+log.info(x)", False, PAIR_Q)
    for field in ("provenance_text", "heuristic_note", "harvest_query", "match_score"):
        assert ROW[field] not in text
    assert "confidence" not in text


def test_page_marks_the_rule_line_and_links_the_parent_commit():
    text = page("P-abc123", ROW, "deadbeef", "", False, PAIR_Q)
    assert ">>    2  - Never use print for logging." in text
    assert "/blob/deadbeef/AGENTS.md#L2" in text


def test_opaque_ids_are_stable_and_do_not_reveal_the_candidate_id():
    assert opaque("P", "c-b2-0001") == opaque("P", "c-b2-0001")
    assert "0001" not in opaque("P", "c-b2-0001")


def test_excerpt_falls_back_when_rule_file_was_cut():
    from build_sheets import rule_excerpt
    row = {"rule_file_text": "a\nb", "rule_line_number": 9, "rule_text_at_parent": "- Never push to main."}
    assert rule_excerpt(row).startswith(">>    9  - Never push to main.")
