# Submission record: criteria, deviations, compliance

## Submission description

**AgentRule-Auditor-4B** is a 4B open-weight model that checks a code change against one rule from an AI coding agent's instruction file (`AGENTS.md`, `CLAUDE.md`). It flags violations, proposes repairs for stale facts, and leaves valid rules alone. It is a **research prototype for human-assisted repository policy auditing**, not an autonomous compliance enforcement system.

**Frozen real-world benchmark:** 232 items from 172 public repositories, none seen in training. The reference labels were written by an AI annotator (OpenAI Codex) and are not human-validated.
- **Headline:** balanced accuracy 0.4625 against 0.2454 for the same 4B model with our best prompt. That is +0.217, with a 95% repo-clustered CI of [+0.170, +0.274] and a permutation p ≤ 1e-4.
- **Policy conflicts:** recall rose from 1/73 to 41/73. The model also scores above the evaluated prompted 9B baseline (0.2771).
- **Safety criterion failed:** 8 rule rewrites against a pre-registered target of zero. A post-hoc guard reduces this to 1.

**External SWE-CC check (unfavourable):** 99 off-domain items with labels from AI-written checkers.
- **The model is at chance:** 0.510, against 0.500 for the prompted 4B and 9B models.
- **A 10-line deterministic baseline beat it:** 0.600, with V1 − baseline = −0.090, 95% CI [−0.170, −0.020], exact McNemar p = 0.035.

**Supplementary check, 21 maintainer-flagged violations:**
- The tuned model labelled 8/21 as conflicts; the 4B and 9B prompted baselines labelled 0/21.
- Only 2/21 came with the maintainer's actual reason.
- The sample is positive-only, AI-adjudicated by a single rater, concentrated in 3 repositories, and mostly off-domain.

**Model selection:**
- A second model (V2) was trained on a redesigned dataset and **rejected**. It failed pre-registered criteria A2, A7, S1 and S3, and it regressed on the benchmark and on the human-evidenced items.
- V1 is released. V2's 0.924, measured on transformed data, is not V1's performance.

**Training and reproducibility:**
- Trained with Adaption AutoScientist in 39 minutes (2 iterations, LoRA r=32). 10 Adaption credits were deducted, for the Invent pilot.
- Recorded per-item predictions, a hash-verified benchmark, an independent metric recomputation that runs on a clean clone, and a Kaggle evaluation script.

## Pre-registered protocol: deviations

| # | Pre-registered | What happened | Why |
|---|---|---|---|
| D1 | The owner labels the benchmark; a blind 9B second rater; the owner adjudicates | **OpenAI Codex labelled all 342 candidates.** The owner labelled 8, kept separately. No adjudication took place. Codex vs 9B: κ 0.45 (flag vs VALID), 0.21 (exact label). A 40-item blinded human audit was prepared but **not carried out** | The owner could not label 342 items in time |
| D2 | B-REAL includes abstention (B4) and new-drift (B7) suites | B-REAL v1 contains violations, fixes and random controls only | Not minable in time. Balanced accuracy is macro recall over the gold classes present |
| D3 | A 3,000-character diff budget | 9,000 characters | Decisive lines were being cut |
| D4 | Zero rule rewrites (safety co-primary) | **Failed: 8 raw.** A guard added after scoring gives 1 | Reported as a failure; the guard is a separate system |
| D5 | Training on verified real rows plus Invent rows | Real A1 stale facts, a programmatic policy set and 60 Invent rows | Real policy rows had about 40% label noise, and the Invent pilot failed its audit |
| D6 | Deterministic baselines S1a (path checks plus a rule compiler), S1b (`rulewarden`) and S8 (`bylaw`) on benchmark v1 | **Not run on benchmark v1.** A separate deterministic baseline (B0, line-length rule) was evaluated on the external SWE-CC set and **beat the model** there | Time. We make no claim about how the model compares with deterministic tools on benchmark v1 |

**What Codex could see.** Codex was told not to read `reports/`, `data/`, `kaggle/`, any `preds_*` file or `labelling/key.json`.
- **Checkable:**
  - `key.json` was last accessed on 6 Dec, so it was not opened;
  - the tuned model's predictions did not exist until about three hours after Codex finished.
- **Not checkable:** whether Codex opened the baseline prediction files. Our own scoring later overwrote their access times.

## Metric verification

**What the public files let you check (232 / 199 / 33):**
- **232 original evaluation items.** All ids and reference labels are public. Every headline metric (balanced accuracy, recalls, false flags, raw rewrites, CIs, p-values) is fully recomputable from the published predictions.
- **199 items with source excerpts.** These are the publicly distributable inference inputs. A fresh re-run of the model can reproduce results only on these. The recorded predictions give 0.4747 on these 199 (VALID 113/136, POLICY_CONFLICT 35/59, INSUFFICIENT_EVIDENCE 0/4).
- **33 items with withheld source excerpts.** Their licence could not be verified at the excerpted commit. Their labels are public but cannot be checked against the freeze hash.
- **Guarded rewrites.** The guard reads the rule text, so the post-guard count can be checked independently only for the 5 raw rewrites on public rows (1 remains). The other 3 raw rewrites fall on withheld rows.


`src/verify_metrics.py` is an independent implementation that shares no code with the scorer. It reproduces every reported benchmark number from public files: the released benchmark and `reports/predictions/`. That covers every balanced accuracy, delta, CI and permutation p-value, plus the false-flag and rewrite counts. The output is `reports/verify_metrics.json`. See `docs/REPRODUCIBILITY.md`, which also lists the claims that still depend on private artefacts.

**The 0.667 figure:**
- Balanced accuracy = (recall_VALID + recall_PC + recall_IE) / 3.
- It is a ceiling only when recall_IE = 0, which holds for every system evaluated (0 of 4).
- It is not a property of the benchmark.

## Supplementary research (15 December, after the release evaluation)

No V1 metric, benchmark item, recorded prediction or adapter changed. No Adaption credits were used. Free Kaggle GPU runs only.
- **Human-evidence feasibility** (`docs/supplementary/HUMAN_EVIDENCE_FEASIBILITY.md`):
  - Verdict: NO-GO for training or a stand-alone benchmark.
  - 21 examples were accepted, against a target of 30–50.
  - On a 3,100-PR sample, 1,390 of 1,566 rule-citing review comments (89%) came from automated reviewers.
- **The 21-item exploratory check:** `docs/supplementary/HUMAN_EVIDENCE_EVAL.md`.
- **The SWE-CC external check:** `docs/supplementary/SWE_CC_EVAL.md`, protocol in `SWE_CC_PROTOCOL.md`.
- **V2 iteration and rejection:** `docs/supplementary/ITERATIVE_ADAPTATION.md`.

## Judging criteria

| Criterion | Evidence | Status |
|---|---|---|
| 1. Measurable improvement over baseline | +0.217 BA on the frozen real benchmark, repo-clustered CI, publicly recomputable | Met on the primary benchmark. The safety co-primary failed. On SWE-CC there was no gain over prompted models, and a deterministic baseline was better |
| 2. Quality and originality of the dataset | Real instruction-file history, checker-confirmed programmatic scenarios, audits, a separation proof | Met, with caveats: mostly synthetic policy data; generator templates written with AI assistance (`docs/PROVENANCE.md`) |
| 3. Real-world applicability | 4B adapter; benchmark false-flag rate reported (17.4%) | Partial. A base Qwen3.5-4B measurement (not the adapter) on Kaggle T4×2, fp16, batch 1, 12 items gave p50 10.4 s and 12.2 GB peak; the log is not published. The adapter's own latency was not measured |
| 4. Use of Adaptive Data, AutoScientist, Visualize | AutoScientist: 2 runs (`661d045f…` released, `a37e1d48…` rejected). Invent: 100-row pilot, 60 rows trained on. Adaptive Data: raw dataset upload only. Visualize: used after training to audit the V1 training set (3 questions; [supplementary/VISUALIZE.md](supplementary/VISUALIZE.md)). It confirmed the label counts, the disclosed path-check shortcut, and no rule-word shortcut. It did not influence training | Visualize use is post-hoc only |
| 5. Open release on Kaggle and Hugging Face | Published 17 Dec 2026: [HF model](https://huggingface.co/shro-2002/AgentRule-Auditor-4B), [Kaggle model](https://www.kaggle.com/models/sonika20000002/agentrule-auditor-4b), [Kaggle benchmark](https://www.kaggle.com/datasets/sonika20000002/agentrule-auditor-bench), [Kaggle notebook](https://www.kaggle.com/code/sonika20000002/agentrule-auditor-4b-eval), [GitHub](https://github.com/shro-2002/agentrule-auditor-4b) | Done |

## Credits (Adaption platform credits; no money)

| Item | Credits |
|---|---|
| Invent pilot (100 rows) | 10 |
| Raw dataset upload | 0 (balance checked before and after) |
| AutoScientist run 1 (V1, `661d045f`) | No deduction in the account ledger (balance 1,240 before and after) |
| AutoScientist run 2 (V2, rejected, `a37e1d48`) | 0: covered by an AutoScientist voucher |
| **Total deducted** | **10 credits** (account ledger, `manifests/credit_ledger.jsonl`) |

## Basis for releasing the adapter (not a legal ruling)

- **Base model:** Qwen/Qwen3.5-4B is Apache-2.0.
- **Challenge rules:** "The final model must be released with open weights and submitted on both Kaggle and Hugging Face."
- **Organiser:** Adaption organises the challenge.
- **Adaption documentation:** "To publish manually to Hugging Face, create an empty model repository and upload the extracted files".
- **Permission to publish is therefore established** by the organiser's own rules and documentation.
- **Licence:** Apache-2.0, matching the base model.
- **Open point:** Adaption's Terms of Service (last updated 24 Feb 2026) do not say which licence applies to exported weights. See `docs/LICENSING.md`.
