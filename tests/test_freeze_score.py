import pytest

import freeze
from agreement import adjudication_rows, adjudication_summary, agreement, kappa
from score import compare, score

KEY = {"P-1": {"b2": "P-1-v", "b3": "P-1-c"}, "P-2": {"b2": "P-2-v", "b3": "P-2-c"}}


def pair(pid, before, after="", quote="", lines=""):
    return {"item_id": pid, "before_breaks_rule": before, "after_complies": after, "gold_rule_quote": quote, "gold_lines": lines}


def test_owner_gold_keeps_only_confirmed_pairs_and_labelled_randoms():
    gold = freeze.owner_gold([pair("P-1", "yes", "yes", "never x", "a.py: x"), pair("P-2", "no")],
                             [{"item_id": "R-1", "label": "VALID", "gold_rule_quote": "", "gold_lines": ""},
                              {"item_id": "R-2", "label": "", "gold_rule_quote": "", "gold_lines": ""}], KEY)
    assert gold == {"P-1-v": {"label": "POLICY_CONFLICT", "quote": "never x", "lines": "a.py: x"},
                    "P-1-c": {"label": "VALID", "quote": "", "lines": ""},
                    "R-1": {"label": "VALID", "quote": "", "lines": ""}}


def test_unclear_fix_drops_only_the_compliant_half():
    gold = freeze.owner_gold([pair("P-1", "yes", "unclear")], [], KEY)
    assert set(gold) == {"P-1-v"}


def test_adjudication_overrides_label_only():
    gold = {"R-1": {"label": "VALID", "quote": "q", "lines": "l"}}
    assert freeze.apply_adjudication(gold, [{"item_id": "R-1", "final_label": "POLICY_CONFLICT"}])["R-1"] == \
        {"label": "POLICY_CONFLICT", "quote": "q", "lines": "l", "owner_label": "VALID"}


def test_owner_label_survives_into_items_and_scores_separately():
    gold = freeze.apply_adjudication({"R-1": {"label": "VALID", "quote": "", "lines": ""}},
                                     [{"item_id": "R-1", "final_label": "POLICY_CONFLICT"}])
    row = {"id": "R-1", "file": "AGENTS.md"}
    item, = freeze.build_items(gold, [(row, {"repo": "o/r", "pair_id": None, "suite": "B3r"})])
    assert item["gold_label"] == "POLICY_CONFLICT" and item["gold_label_owner"] == "VALID"
    pred = {"R-1": {"label": "VALID", "repair": None, "parsed": True}}
    assert score([item], pred)["balanced_accuracy"] == 0.0
    assert score([item], pred, "gold_label_owner")["balanced_accuracy"] == 1.0


def test_freeze_is_immutable_and_detects_tampering(tmp_path, monkeypatch):
    monkeypatch.setattr(freeze, "BENCH", tmp_path / "b.jsonl")
    monkeypatch.setattr(freeze, "MANIFEST", tmp_path / "m.json")
    prompts = tmp_path / "prompts.py"
    prompts.write_text("X = 1\n")
    monkeypatch.setattr(freeze, "PROMPTS", prompts)
    items = [{"id": "R-1", "repo": "o/r", "pair_id": None, "suite": "B3r", "gold_label": "VALID"}]
    with pytest.raises(SystemExit):
        freeze.freeze(items)  # below the 180 / 40 minimum
    freeze.freeze(items, allow_small=True)
    assert freeze.check() == []
    with pytest.raises(SystemExit):
        freeze.freeze(items, allow_small=True)
    freeze.BENCH.write_text(freeze.BENCH.read_text().replace("VALID", "POLICY_CONFLICT"))
    assert freeze.check() == ["benchmark file hash changed"]


def test_kappa_known_values():
    assert kappa(["a", "b", "a", "b"], ["a", "b", "a", "b"]) == 1.0
    assert kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"]) == 0.0


def test_agreement_excludes_unparsed_and_adjudication_hides_rater_identity():
    gold = {"x": "VALID", "y": "POLICY_CONFLICT", "z": "VALID"}
    rater = {"x": {"label": "VALID", "parsed": True}, "y": {"label": "VALID", "parsed": True},
             "z": {"label": "VALID", "parsed": False}}
    stats = agreement(gold, rater)
    assert stats["items"] == 2 and stats["rater_unparsed"] == 1
    rows = adjudication_rows(gold, rater)
    assert [r["item_id"] for r in rows] == ["y"] and {rows[0]["rater_A"], rows[0]["rater_B"]} == {"VALID", "POLICY_CONFLICT"}
    assert set(rows[0]) == {"item_id", "rater_A", "rater_B", "final_label"}


def bench_item(i, repo, gold, suite="B3r"):
    return {"id": i, "repo": repo, "pair_id": None, "suite": suite, "gold_label": gold}


def test_score_counts_false_flags_rewrites_and_missing_predictions():
    bench = [bench_item("a", "r1", "VALID"), bench_item("b", "r2", "POLICY_CONFLICT", "B2"), bench_item("c", "r3", "VALID")]
    preds = {"a": {"label": "POLICY_CONFLICT", "repair": None, "parsed": True},
             "b": {"label": "STALE_FACT", "repair": "rewritten rule", "parsed": True}}
    s = score(bench, preds)
    assert s["false_flag_rate"] == 1.0 and s["rule_rewrites"] == 1 and s["parse_rate"] == round(2 / 3, 3)
    assert s["recall"] == {"VALID": 0.0, "POLICY_CONFLICT": 0.0}


def test_compare_sign_follows_better_system():
    bench = [bench_item(f"i{k}", f"r{k}", "VALID" if k % 2 else "POLICY_CONFLICT") for k in range(20)]
    right = {i["id"]: {"label": i["gold_label"], "repair": None, "parsed": True} for i in bench}
    wrong = {i["id"]: {"label": "VALID", "repair": None, "parsed": True} for i in bench}
    out = compare(bench, right, wrong)
    assert out["delta"] == 0.5 and out["ci95"][0] > 0


def test_adjudication_summary_counts_direction():
    owner = {"a": "VALID", "b": "VALID", "c": "VALID"}
    rater = {k: {"label": "POLICY_CONFLICT", "parsed": True} for k in owner}
    rows = [{"item_id": "a", "final_label": "VALID"}, {"item_id": "b", "final_label": "POLICY_CONFLICT"},
            {"item_id": "c", "final_label": "STALE_FACT"}]
    assert adjudication_summary(owner, rater, rows) == {"kept_owner": 1, "moved_to_rater": 1, "other": 1, "blank": 0}
