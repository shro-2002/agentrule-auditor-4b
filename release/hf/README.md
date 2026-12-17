---
license: apache-2.0
base_model: Qwen/Qwen3.5-4B
base_model_relation: adapter
library_name: peft
pipeline_tag: text-generation
tags: [code-review, agents-md, claude-md, lora, adaption, autoscientist, research-prototype]
---

# AgentRule-Auditor-4B: a 4B auditor for AI-agent instruction files

AgentRule-Auditor-4B is a LoRA adapter for **Qwen/Qwen3.5-4B**, trained with **Adaption AutoScientist**. It reads one rule from an AI coding agent's instruction file (`AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`) and one code change, then answers with one of these labels:

- `POLICY_CONFLICT`: the change breaks a rule. The rule is right; the code should change.
- `STALE_FACT` / `SUPERSEDED_DECISION`: the change made a factual entry wrong. The model proposes a corrected entry.
- `VALID`: the rule still holds and the code respects it.
- `INSUFFICIENT_EVIDENCE`: the change does not decide the case.

Output is JSON: `{"label", "evidence", "repair"}`.

**Intended use: a research prototype for human-assisted repository policy auditing.** It surfaces candidate rule conflicts and stale entries for a person to review. It is **not** an autonomous compliance enforcement system: do not use it to block merges, apply repairs or certify compliance without human review. Its explanations are often not grounded in the actual violation (see the supplementary check below).

**Licence: Apache-2.0**, the base model's licence. Releasing the weights openly on Hugging Face and Kaggle is required by the rules of the Adaption-organised challenge it was trained for. One question remains open: Adaption's terms do not state which licence applies to exported weights. See [Licence](#licence).

**Release links:**
- **Code and docs (the "project repository"):** https://github.com/shro-2002/agentrule-auditor-4b
- **Model on Hugging Face:** https://huggingface.co/shro-2002/AgentRule-Auditor-4B
- **Model on Kaggle:** https://www.kaggle.com/models/sonika20000002/agentrule-auditor-4b
- **Benchmark dataset on Kaggle:** https://www.kaggle.com/datasets/sonika20000002/agentrule-auditor-bench
- **Reproduction notebook on Kaggle:** https://www.kaggle.com/code/sonika20000002/agentrule-auditor-4b-eval

## Headline result: frozen real-world benchmark (primary)

The benchmark has **232 real items from 172 public repositories, none seen in training**:
- 65 real violations: the reversed fix commit of a PR that cited an instruction-file rule;
- 60 of the paired fixes;
- 107 randomly sampled commits, each checked against a random rule from the same repository.

**Reference labels were written by an AI annotator (OpenAI Codex), not by humans.** The benchmark is not human-validated.

The benchmark was frozen before the tuned model was scored:
- frozen file SHA-256 `5edd523b…5582`, with per-item hashes in the project repository's `manifests/benchmark_v1.json`;
- the published file (SHA-256 `95483477…7087091`) holds the same 232 records with three added metadata fields per row;
- for 33 rows the source excerpts are withheld, because their licence could not be verified at the excerpted commit. Their labels remain, so every metric below is still computed over all 232 items;
- the other 199 rows match their frozen per-item hashes exactly (`src/verify_benchmark.py` in the project repository).

Statistics are clustered by repository: 10,000 cluster-bootstrap resamples and a repo-level permutation test.

| System (Kaggle 2×T4, fp16, greedy) | Balanced accuracy | Policy-conflict recall | VALID recall | False flags on VALID | Rule rewrites |
|---|---|---|---|---|---|
| Qwen3.5-4B, simple prompt | 0.185 | 0/73 | 86/155 | 44.5% | 45 |
| Qwen3.5-4B, best prompt (**pre-registered comparator**) | 0.245 | 1/73 | 112/155 | 27.7% | 50 |
| Qwen3.5-9B, best prompt | 0.277 | 7/73 | 114/155 | 26.5% | 47 |
| **AgentRule-Auditor-4B (tuned 4B)** | **0.462** | **41/73** | **128/155** | **17.4%** | **8** |
| AgentRule-Auditor-4B + post-hoc guard | 0.462 | 41/73 | 128/155 | 17.4% | 1 |

- **Tuned vs the best-prompt 4B:** +0.217 balanced accuracy, 95% CI [+0.170, +0.274]. This passes the pre-registered bar (≥ +0.08, with a CI lower bound above 0).
- **Significance:** permutation p ≤ 1e-4. That is the smallest value 10,000 permutations can report ((0 + 1) / 10,001), not an exact probability.
- **Tuned 4B vs 9B:** +0.185.
- **Reproducible from public files:** every number in this table except the guarded rewrite count can be recomputed on a CPU with `src/verify_metrics.py`, from the published per-item predictions (`reports/predictions/` in the project repository). The guard reads rule text: 3 of the 8 raw rewrites fall on rows whose excerpts are withheld, so the post-guard figure of 1 is publicly checkable only for the other 5 (1 remains among them).

**The pre-registered safety criterion (zero rule rewrites) was NOT met.** The raw model proposed edits to 8 normative rules that the code had violated:
- 4 substantive edits, such as changing `22.7` to `20.7` in a version rule;
- 4 that echo the rule unchanged under a stale label.

**Post-hoc remediation, added after the benchmark was scored:**
- A deterministic guard (`guard.py`) blocks repairs on rules written as obligations or prohibitions, and routes them to a human. It is defined from the codebook, not fitted to these failures, but it was written after we saw them.
- It leaves **1 rewrite** on the benchmark.
- It causes a **regression on held-out dev data**: it blocks 4 of 18 genuine stale-fact repairs, so stale-fact recall falls from 1.00 to 0.78 and dev balanced accuracy from 0.892 to 0.818.
- The raw model, without the guard, is the headline system.

**What can be checked from public files (232 / 199 / 33):**
- **232 original evaluation items.** All ids and reference labels are public. Every headline metric (balanced accuracy, recalls, false flags, raw rewrites, CIs, p-values) is fully recomputable from the published predictions.
- **199 items with source excerpts.** These are the publicly distributable inference inputs. A fresh re-run of the model can reproduce results only on these. The recorded predictions give 0.4747 on these 199 (VALID 113/136, POLICY_CONFLICT 35/59, INSUFFICIENT_EVIDENCE 0/4).
- **33 items with withheld source excerpts.** Their licence could not be verified at the excerpted commit. Their labels are public but cannot be checked against the freeze hash.
- **Guarded rewrites.** The guard reads the rule text, so the post-guard count can be checked independently only for the 5 raw rewrites on public rows (1 remains). The other 3 raw rewrites fall on withheld rows.

**Reading the balanced accuracy:**
- It is the mean recall over the three gold classes present: VALID, POLICY_CONFLICT and INSUFFICIENT_EVIDENCE.
- Every system evaluated scored 0 of 4 on INSUFFICIENT_EVIDENCE. For these systems the reachable maximum is therefore (1 + 1 + 0) / 3 ≈ 0.667.
- That ceiling comes from zero abstention recall, not from the benchmark: a system that abstained correctly could reach 1.0.

## External check: SWE-CC (unfavourable, off-domain)

We also evaluated the released model on 99 rows built from SWE-CC, an external benchmark of repository-policy checks. Its labels come from deterministic checkers:
- **Rules:** sentences from the contributor guides of django, sympy, astropy and scikit-learn.
- **Patches:** human-written SWE-bench Verified gold patches.
- **Labels:** verdicts of SWE-CC's checkers. An LLM agent wrote the checkers; humans audited 150 of 823 checkers at population level. **No individual label in this set was confirmed by a human.**

| System | Balanced accuracy [95% CI, instance clusters] | Recall | False-positive rate |
|---|---|---|---|
| Qwen3.5-4B best prompt; same prompt in training format; Qwen3.5-9B | 0.500 each (all answer VALID) | 0.00 | 0.00 |
| **AgentRule-Auditor-4B** | **0.510** [0.466, 0.554] | 0.06 (3/50) | 0.04 (2/49) |
| Deterministic baseline B0 (10 lines: flags added lines longer than a limit stated in the rule) | **0.600** [0.548, 0.663] | 0.20 (10/50) | 0.00 |

- **Against the prompted models:** +0.010 [−0.034, +0.054], exact McNemar p = 1.0. Not a meaningful difference.
- **Against the deterministic baseline:** −0.090 [−0.170, −0.020], exact McNemar p = 0.035. **The 10-line deterministic baseline beat the model.**
- **Where the model detected anything:** only on Django test-idiom rules (3 of 50 violations). It found 0 of 21 docstring-structure violations and 0 of 10 line-length violations.

Limitations of this check:
- The rules are mechanical style rules (line length, docstring layout, test idioms), not the semantic agent-instruction conflicts the model targets.
- 2 projects (django and sympy) supply 88 of the 99 rows.
- Rules from current documentation were applied retrospectively to patches written between 2016 and 2023.
- The labels come from AI-written checkers.
- Protocol, all breakdowns and deviations: `docs/supplementary/SWE_CC_EVAL.md` and `SWE_CC_PROTOCOL.md` in the project repository. Source: SWE-CC, https://github.com/dangtruong01/swe-cc-arxiv at commit `02ee1f3` (MIT).

## Held-out development set (synthetic-heavy, secondary)

The dev set has 220 rows from rule families never used in training: 180 programmatic, 22 Invent and 18 real stale facts.

| System | Balanced accuracy | Policy-conflict recall | Stale-fact recall | VALID recall |
|---|---|---|---|---|
| Base 4B (best prompt in the training format, "S3u") | 0.668 | 0.34 | 0.72 | 0.95 |
| AgentRule-Auditor-4B | 0.892 | 0.93 | 1.00 | 0.75 |

- Tuning raised false flags on compliant dev rows from 5% to 25%, mostly on hard negatives where the rule's words appear only in comments or tests.
- **This set is mostly synthetic and is not headline evidence.**
- It contains Adaption-generated rows, so it is not published, and these numbers cannot be recomputed from public files.

## Supplementary exploratory check: maintainer-flagged violations (not a benchmark)

We tried to replace AI-written labels with real human evidence: code-review comments in which a repository maintainer says a change breaks a written repository rule, followed by a commit that fixes it. Each item links to the public comment, the rule file pinned to the reviewed commit, and the fix commit.

**This sample is exploratory, positive-only, human-evidenced and AI-adjudicated. It is not a human-labelled benchmark.**
- The violation and the cited rule come from the maintainer. Whether the rule applies, and whether the fix addresses it, were judged by an AI (Claude) as a **single rater**, with no second rater.
- **Positive-only:** all 21 items are violations, so this measures recall only. False-positive behaviour comes from the main benchmark.
- **Concentrated:** 17 of the 21 items come from 3 repositories; there are 7 repositories in total.
- **Domain mismatch:** 20 items cite contributor style guides (`CONTRIBUTING.md`, `STYLE_GUIDE.md`). Only 1 cites an AI-agent rule file, this model's target domain.
- Rule entries are whole linked sections (up to 8 lines), not single bullets as in training.

| System (same settings as the main benchmark) | Classification recall (labelled POLICY_CONFLICT) | Evidence-grounded detection (label right **and** evidence names the maintainer's violation) |
|---|---|---|
| Qwen3.5-4B, best prompt (system message) | 0/21 | 0/21 |
| Qwen3.5-4B, best prompt (training format) | 0/21 | 0/21 |
| Qwen3.5-9B, best prompt | 0/21 | 0/21 |
| **AgentRule-Auditor-4B** | **8/21** (38%; Wilson 95% CI 21–59%) | **2/21** |

- The tuned model flagged 8 items that no baseline flagged, while every baseline labelled all 21 VALID.
- **Only 2 of the 8 flags are right for the right reason.** In the other 6, the explanation cites an unrelated line.
- The one in-domain item (an agent rule file) was flagged, with the correct reason.
- An item-level sign test gives p = 0.008. But the items cluster in 7 repositories, and the 8 flags come from 4 of them. **This is not evidence that the result generalises across repositories.**

**Why only 21 items:**
- Human evidence for this task is scarce. We searched public PRs for rule-file names and sampled 3,100 of them, 2,600 for agent instruction files.
- Of the 1,566 rule-citing review comments, 1,390 (89%) came from automated reviewers.
- None of the remaining human comments on agent instruction files yielded a verifiable example.
- These items were not used for training. Details: `docs/supplementary/` in the project repository.

**Training-data audit (Adaption Visualize, after training):**
- The V1 training set has no `INSUFFICIENT_EVIDENCE` examples.
- Path-check lines appear only on `STALE_FACT` rows, so that cue alone predicts the label.
- Rule-word overlap does not separate violations from compliant rows (p = 0.56).
- Details: `docs/supplementary/VISUALIZE.md` in the project repository.

## Iterative adaptation and model selection (supplementary; this model is V1)

After release preparation we diagnosed a source-label confound in this model's training data:
- every real-repository row was STALE_FACT with a path cue;
- every synthetic row was POLICY_CONFLICT or VALID.

We hypothesise this caused its rule rewrites.

A redesigned set of 2,260 rows (script-checked labels on real diffs from 422 repositories) trained a second AutoScientist model, V2. On a fresh evaluation set frozen before training, V2 improved over V1. That set has 299 items, **259 of them transformed real diffs, not naturally occurring human-labelled data**:
- balanced accuracy: 0.591 → 0.924;
- unauthorised rule rewrites: 16 → 0;
- false positives on VALID: 0.278 → 0.096.

**V2 failed four pre-registered checks:**
- **A2**, evidence-grounded conflict recall: 0.725 against a required 0.838.
- **A7**, repair quality: 0.795 against 0.80.
- **S1**, frozen-benchmark balanced accuracy ≥ V1 − 0.02: V2 regressed from 0.462 to 0.410, and its false flags on VALID rose from 0.174 to 0.458.
- **S3**, at least 6/21 human-evidenced conflicts: V2 found 3/21.

Our hypothesis is that V2 learned to abstain whenever a file is listed but its diff is not shown. **We therefore release V1, not V2. The 0.924 is not this model's performance.**

Disclosures about the V2 data:
- three metadata shortcut gates failed (an owner-approved exception);
- 18% of sampled injected lines would not compile;
- the injected code reuses a small set of templates.

Details: `docs/supplementary/ITERATIVE_ADAPTATION.md` in the project repository.

## Training data (1,328 rows; labels by construction, none written by a model)

| Source | Rows | Label source | Audit |
|---|---|---|---|
| Real instruction-file history (a quoted path existed before a commit and is gone after it) | 450 STALE_FACT | Construction; the target repair is the human's own fix | 0/30 errors (AI-read sample) |
| Programmatic code transformations (7 rule families) | 818 (409 POLICY_CONFLICT, 409 VALID) | Generator, confirmed by a per-family checker on the changed code | Subsampled so that a keyword rule scores exactly chance |
| Adaption **Invent** pilot (training families only, label consistent with the requested kind) | 60 | Invent specification | The pilot failed its balance audit, so it was not scaled |

- **Invent rows:** their *text* was generated by Adaption Invent; their labels come from the requested kind.
- **Programmatic rows:** the templates in the generator code were written with AI coding assistance. See `docs/PROVENANCE.md` in the project repository.
- **Separation from the benchmark:**
  - 0 overlap by repository, renamed repository, fork network, commit SHA, or near-duplicate rule or diff;
  - rows sharing an organisation with the benchmark were dropped;
  - benchmark data was never uploaded to Adaption.
- **Training:**
  - Adaption AutoScientist run `661d045f-258a-4b3d-92ff-72c78756c020`;
  - SFT with LoRA r=32 / α=64, 3 epochs, learning rate 1.5e-4, 2 iterations, 39 minutes;
  - the best iteration was exported, with a platform win rate of 0.59 (the platform's own internal metric).
- **Not published:** the training data. It contains Adaption-generated rows and restricted mining data.

## Use

```python
from load_adapter import RECOMMENDED_BASE_REVISION, load   # load_adapter.py ships in this repository
model, tok = load("Qwen/Qwen3.5-4B", ".", revision=RECOMMENDED_BASE_REVISION)  # "." = this repository's files
```

- **Loader:** `load()` refuses to return a model if any adapter tensor failed to load.
- **Vision-language layout:** the adapter uses `model.language_model.layers`. A plain `AutoModelForCausalLM` + `PeftModel` load drops every LoRA weight **silently**, with only a warning; we measured this. Use `load_adapter.py`, or load with `AutoModelForImageTextToText`.
- **Base revision:**
  - `RECOMMENDED_BASE_REVISION` = `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a`, the current Qwen/Qwen3.5-4B commit (last modified 2026-03-02, before any of our runs).
  - Our evaluation runs loaded the base without a revision and did not record which one they got. So this is the recommended revision, **not proven** to be the one evaluated.
- **Base model path:**
  - AutoScientist exported the adapter with `base_model_name_or_path: togethercomputer/Qwen3.5-4B`, a Together-hosted copy that is not publicly readable.
  - We changed that field to `Qwen/Qwen3.5-4B`; it is the only edit to the exported config.
  - The packaged evaluation reproduced the benchmark result exactly on the official base.
- **Prompt:** the system text in `prompts.OPTIMISED_SYSTEM`, followed by `render_input(row)`, sent as a single user turn. Use greedy decoding and transformers 5.26.0 (the verified version).
- **Demo:** `python demo.py` runs three examples. It needs a GPU with about 10 GB free.

## Examples (from the held-out dev set, not the benchmark)

`demo_examples.json` holds three dev-set inputs:
- a policy conflict: `domain/` code adding an `axios` call;
- a stale fact: a removed `.cursor/skills` path;
- a compliant change: configuration read through the settings object.

`demo.py` prints the model's answer **after the post-hoc guard**. The result of a run on 2026-12-16 (Kaggle 2×T4, public V1 adapter `adac0ecc…`):

| Example | Expected | Printed | Comment |
|---|---|---|---|
| Policy conflict | POLICY_CONFLICT | POLICY_CONFLICT, citing the added `axios.get` line | Correct |
| Compliant change | VALID | VALID, citing `config.ledgerRegion` | Correct |
| Stale fact | STALE_FACT | **INSUFFICIENT_EVIDENCE**, `guarded: true` | **Incorrect as printed.** The model proposed a stale-fact repair; the guard read the entry as a normative rule and blocked it. This is the known guard regression on genuine stale facts (4 of 18 on dev) |

## Limitations, stated plainly

1. **The reference labels on the real benchmark were written by an AI annotator (OpenAI Codex), not a human.** This deviates from the pre-registered protocol, which called for owner labels.
   - Codex was instructed not to read predictions, training data or results.
   - Its labels were finished about three hours before the tuned model's predictions existed.
   - Whether it opened the earlier baseline prediction files cannot be verified either way.
   - Agreement between Codex and an independent Qwen3.5-9B rater is moderate: κ = 0.45 for flag versus VALID, and 0.21 on the exact label.
   - A blinded 40-item human audit was **prepared but not carried out**. No human has validated these labels.
2. **The training data is mostly synthetic for policy conflicts.** Real violation data was too noisy to train on: about 40% label errors in an audit.
3. **Synthetic-to-real transfer risk.** Most policy-conflict training data is programmatic. The real-benchmark gain (+0.217) is the evidence that transfer worked; the dev-set numbers are not.
4. **Weak on mechanical style rules.** On SWE-CC the model is at chance (0.510), and a 10-line deterministic baseline beats it (−0.090, p = 0.035).
5. **False positives:** 17% on real compliant changes, and 25% on synthetic hard negatives.
6. **Rule rewrites:** 8 raw, and 1 with the guard. The zero-rewrite criterion failed.
7. **Abstention:** 0 of 4 real INSUFFICIENT_EVIDENCE items were recognised.
8. **Explanations are often not grounded.** On the supplementary maintainer-flagged sample, only 2 of 8 flags came with the maintainer's actual reason. Treat the `evidence` field as a pointer for a reviewer, not as a justification.
9. **Human-labelled evidence is small.** The only human-evidenced evaluation is the 21-item, positive-only, AI-adjudicated supplementary sample.
10. **Single training run.** There is no ablation and no second seed.
11. **Not state of the art.** No frontier model was evaluated on this benchmark.
12. **Not an enforcement tool.** It is a research prototype to assist human review; it must not gate merges or certify compliance on its own.

## Licence

- **Adapter weights: Apache-2.0** (`LICENSE`), the licence of the base model.
- **Permission to publish.** These weights were trained with Adaption AutoScientist for the Adaptive Intelligence Challenge, which Adaption organises. The challenge rules require that "The final model must be released with open weights and submitted on both Kaggle and Hugging Face". Adaption's documentation describes downloading the checkpoint and publishing it to a Hugging Face model repository.
- **Open point on the licence.**
  - Adaption's Terms of Service (last updated 24 Feb 2026) say nothing about exported weights or the licence that applies to them.
  - They license the platform's own "Content" for personal, non-commercial or internal business use only. We read that as covering Adaption's materials, not weights trained on the user's own uploaded data, which the terms leave in the user's ownership.
  - If Adaption states different terms for exported weights, this card will be updated.
- **Code in this repository** (`load_adapter.py`, `guard.py`, `prompts.py`, `demo.py`): original code, Apache-2.0.
- **Base model:** Qwen/Qwen3.5-4B, Apache-2.0, Copyright 2026 Alibaba Cloud. It is not redistributed here.
- **Training context:** trained with Adaption AutoScientist for the Adaption Adaptive Intelligence Challenge.
- **Generated data:** Invent-generated rows are not redistributed.
- **Attribution:** see `NOTICE`.
