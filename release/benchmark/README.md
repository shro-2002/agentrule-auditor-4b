---
license: other
license_name: mixed-source-licences-and-cc-by-4.0-annotations
license_link: LICENSE.md
pretty_name: AgentRule-Auditor benchmark v1 (frozen)
size_categories: [n<1K]
task_categories: [text-classification]
annotations_creators: [machine-generated]
language: [en, code]
tags: [code-review, agents-md, claude-md, instruction-files, benchmark]
---

# AgentRule-Auditor benchmark v1 (frozen)

232 real items from 172 public repositories. Each item pairs one rule from an AI-agent instruction file (`AGENTS.md`, `CLAUDE.md`, …) with one code change, and asks whether the change breaks the rule.

It was built to evaluate AgentRule-Auditor-4B. Links to the model and the project repository are below.

**Release links:**
- **Code and docs (the "project repository"):** https://github.com/shro-2002/agentrule-auditor-4b
- **Model on Hugging Face:** https://huggingface.co/shro-2002/AgentRule-Auditor-4B
- **Model on Kaggle:** https://www.kaggle.com/models/sonika20000002/agentrule-auditor-4b
- **Benchmark dataset on Kaggle:** https://www.kaggle.com/datasets/sonika20000002/agentrule-auditor-bench
- **Reproduction notebook on Kaggle:** https://www.kaggle.com/code/sonika20000002/agentrule-auditor-4b-eval

## Reference labels are AI-generated, not human-validated

- `gold_label` was written by an AI annotator (OpenAI Codex), following the project's labelling guide (`labelling/GUIDE.md` in the project repository).
- `gold_label_owner` is the pre-adjudication label. No adjudication took place, so it is the same Codex label. **Despite its name, it is not a human label.**
- Agreement between Codex and an independent Qwen3.5-9B rater is moderate: κ = 0.45 for flag versus VALID, 0.21 on the exact label.
- A blinded 40-item human audit was **prepared but not carried out**. No human has validated these labels.

## Integrity: frozen file versus this release

| | SHA-256 |
|---|---|
| Frozen benchmark file (2026-12-14, before the tuned model was scored; kept privately) | `5edd523b432b5bc49e8966dfc47f5edaf7614bf0ed1fbc7d3f7f0209daeb5582` |
| This release, `agentrule_auditor_bench_v1.jsonl` | `9548347771afeee44ef0f8409b7eb6f965c5959d995ca89d6ce05cd233787091` |

**Same 232 records, in the same order.** They differ from the frozen file in two documented ways:
- **Three added metadata fields per row:** `license` (SPDX licence in force at the excerpted commit), `source_repo` and `excerpt_withheld`.
- **33 rows (21 repositories) without their source excerpts.** No licence could be verified at the excerpted commit, so `input`, `gold_rule_quote` and `gold_lines` are removed and `license` is null. Their id, labels, suite, pair and repository remain, so every published metric can still be recomputed over all 232 items.

**How to check the release against the freeze:**
- **The 199 rows with excerpts:** remove the added fields and re-serialise each row as `json.dumps(row, sort_keys=True) + "\n"`. Every one reproduces its per-item hash in the freeze manifest exactly.
- **The 33 withheld rows:** only their ids and order can be checked; their labels cannot be verified against the freeze from public files.
- **Tool:** `src/verify_benchmark.py` in the project repository. The manifest is `manifests/benchmark_v1.json`.

## Fields

| Field | Meaning | Model input? |
|---|---|---|
| `input` (`file`, `old_entry`, `context`, `code_files`, `code_diff`, `id`) | Exactly what the model sees, rendered by `prompts.render_input` | **Yes, only this** |
| `gold_label` | Reference label (Codex) | No |
| `gold_label_owner` | Pre-adjudication reference label (also Codex; see above) | No |
| `gold_rule_quote`, `gold_lines` | Codex's decisive rule words and diff lines (violations only) | No |
| `suite` | B2: violation (reversed fix commit). B3: its fix. B3r: random commit | No |
| `pair_id`, `repo` | Pairing; repository cluster id | No |
| `license`, `source_repo`, `excerpt_withheld` | Added: SPDX licence at the excerpted commit (null when withheld), source repository URL, and whether the excerpts are withheld | No |

- **Class balance:** 155 VALID, 73 POLICY_CONFLICT, 4 INSUFFICIENT_EVIDENCE.
- **Suites:** 65 B2, 60 B3, 107 B3r.
- **Scoring:** balanced accuracy (mean recall over the gold classes present), with repository-clustered bootstrap CIs. See `src/score.py` and `src/verify_metrics.py` in the project repository.

## Licences

See `LICENSE.md`. In short:
- **Third-party excerpts** (instruction-file text, code diffs) keep their source licence, named per row. The 199 rows with excerpts are MIT 137, Apache-2.0 59, BSD-2-Clause 2 and MPL-2.0 1.
- **Notices:** `THIRD_PARTY_NOTICES.md` reproduces the licence text and copyright notice of all 151 repositories whose excerpts are distributed, and the NOTICE files where present.
- **Excerpts are modified:** truncated, and reversed for suite B2.
- **Withheld excerpts:** 33 rows ship without excerpts because their licence could not be verified at the excerpted commit.
- **Annotations and dataset structure:** the labels, ids, suites and schema are offered under CC BY 4.0. Quoted rule words and diff lines remain under their source licence.

## Personal data

- Some excerpts contain names and email addresses that appear in the source repositories' own copyright and author lines.
- They are kept verbatim, because the source licences require copyright notices to be retained and the benchmark records are frozen.
- No other personal data was added.
