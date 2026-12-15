from guard import guard, is_normative

STALE = {"label": "STALE_FACT", "repair": "new text", "evidence": "x"}


def test_normative_rule_rewrite_is_rejected():
    for rule in ("- Never log tokens.", "Handlers MUST NOT import the DB layer", "❌ Hard-coding any path",
                 "Use pnpm only.", "Do not add dependencies without review"):
        out = guard(rule, STALE)
        assert out["label"] == "INSUFFICIENT_EVIDENCE" and out["repair"] is None and out["guarded"]


def test_factual_entry_repair_is_kept():
    for fact in ("Tests live in `tests/unit`.", "Docs are built with mkdocs from `docs/`.", "The API is served on port 8080"):
        assert not is_normative(fact)
        assert guard(fact, STALE) == {**STALE, "guarded": False}


def test_non_repair_labels_and_empty_repairs_pass_through():
    assert guard("- Never log tokens.", {"label": "POLICY_CONFLICT", "repair": None})["label"] == "POLICY_CONFLICT"
    assert guard("- Never log tokens.", {"label": "STALE_FACT", "repair": None})["guarded"] is False


def test_adversarial_wording_without_modal_is_not_blocked():
    # a fact that merely mentions a forbidden-sounding word inside a path is still a fact
    assert not is_normative("Config lives in `config/onlyoffice.yml`.")
