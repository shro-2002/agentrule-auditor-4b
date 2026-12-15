import pytest

from label import Quit, collect


def scripted(*replies):
    it = iter(replies)
    return lambda prompt: next(it)


def test_pair_not_breaking_rule_skips_remaining_questions():
    out = collect("pairs", "- Never use print.", scripted("n", "", ""))
    assert out == {"before_breaks_rule": "no", "opened_link": "no", "notes": ""}


def test_pair_violation_defaults_quote_to_whole_clause():
    out = collect("pairs", "- Never use print.", scripted("y", "y", "", "src/a.py: print(x)", "y", "ok"))
    assert out["gold_rule_quote"] == "- Never use print." and out["after_complies"] == "yes"
    assert out["gold_lines"] == "src/a.py: print(x)" and out["opened_link"] == "yes"


def test_random_out_of_scope_is_valid_without_label_prompt():
    assert collect("random", "x", scripted("n", "", ""))["label"] == "VALID"


def test_invalid_reply_is_asked_again_and_q_quits():
    assert collect("random", "x", scripted("maybe", "y", "p", "never", "f.py: 1", "", ""))["label"] == "POLICY_CONFLICT"
    with pytest.raises(Quit):
        collect("pairs", "x", scripted("q"))
