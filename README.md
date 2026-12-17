# AgentRule-Auditor-4B

A 4B open-weight model that checks one rule from an AI coding agent's instruction file (`AGENTS.md`, `CLAUDE.md`, `.github/copilot-instructions.md`) against one code change. It answers with a label, evidence and, for stale factual entries, a proposed corrected entry.

It is a **research prototype for human-assisted repository policy auditing**. It points a reviewer at likely conflicts. It is not an autonomous compliance or enforcement system and must not gate merges, apply repairs or certify compliance on its own.

It is a LoRA adapter for Qwen/Qwen3.5-4B, trained with Adaption AutoScientist for the Adaption Adaptive Intelligence Challenge. The adapter is released under Apache-2.0, the base model's licence. One licensing question is noted under [Licensing](#licensing).

**Release links:**
- **Code and docs (the "project repository"):** https://github.com/shro-2002/agentrule-auditor-4b
- **Model on Hugging Face:** https://huggingface.co/shro-2002/AgentRule-Auditor-4B
- **Model on Kaggle:** https://www.kaggle.com/models/sonika20000002/agentrule-auditor-4b
- **Benchmark dataset on Kaggle:** https://www.kaggle.com/datasets/sonika20000002/agentrule-auditor-bench
- **Reproduction notebook on Kaggle:** https://www.kaggle.com/code/sonika20000002/agentrule-auditor-4b-eval

## Results at a glance

**Primary: frozen benchmark, 232 real items from 172 public repositories, none seen in training.** Reference labels were written by an AI annotator (OpenAI Codex), not by humans.

| System (Kaggle 2×T4, fp16, greedy) | Balanced accuracy | Policy conflicts found | False flags on VALID | Rule rewrites |
|---|---|---|---|---|
| Qwen3.5-4B, best prompt (pre-registered comparator) | 0.245 | 1/73 | 43/155 (27.7%) | 50 |
| Qwen3.5-9B, best prompt | 0.277 | 7/73 | 41/155 (26.5%) | 47 |
| **AgentRule-Auditor-4B (V1, released)** | **0.462** | **41/73** | **27/155 (17.4%)** | **8** |

- **Improvement over the 4B comparator:** +0.217 balanced accuracy, 95% repo-clustered bootstrap CI [+0.170, +0.274].
- **Significance:** repo-level permutation test, p ≤ 1e-4 (the smallest value 10,000 permutations can report).
- **Failed safety criterion:** the pre-registered zero-rewrite criterion was **not met**: 8 rule rewrites. A post-hoc guard reduces them to 1.

**External check, unfavourable: SWE-CC (99 items, off-domain mechanical style rules, labels from AI-written checkers).**

| System | Balanced accuracy | Recall |
|---|---|---|
| Prompted 4B and 9B baselines | 0.500 | 0.00 |
| V1 | 0.510 [0.466, 0.554] | 0.06 |
| 10-line deterministic baseline | **0.600** | 0.20 |

- **V1 vs the prompted models:** +0.010 [−0.034, +0.054], not a meaningful difference.
- **V1 vs the deterministic baseline:** −0.090 [−0.170, −0.020], exact McNemar p = 0.035. The deterministic baseline beat V1.
- **Details:** [docs/supplementary/SWE_CC_EVAL.md](docs/supplementary/SWE_CC_EVAL.md).

**Supplementary, exploratory: 21 maintainer-flagged violations.**
- **Detection:** V1 labelled 8/21 as conflicts; every prompted baseline labelled 0/21.
- **Grounding:** only **2/21** came with the maintainer's actual reason.
- **Caveats:** the sample is positive-only. Applicability was AI-adjudicated by a single rater (Claude). 17 of the 21 items come from 3 repositories, and 20 of 21 cite contributor style guides rather than agent instruction files.
- **Details:** [docs/supplementary/HUMAN_EVIDENCE_EVAL.md](docs/supplementary/HUMAN_EVIDENCE_EVAL.md).

**Training-data audit with Adaption Visualize (after training).**
- It confirmed the label counts (1,328 rows, with no `INSUFFICIENT_EVIDENCE` examples).
- It confirmed the disclosed shortcut: path-check lines appear only on `STALE_FACT` rows.
- It found no rule-word overlap shortcut between violations and compliant rows (p = 0.56).
- **Details:** [docs/supplementary/VISUALIZE.md](docs/supplementary/VISUALIZE.md).

**Model selection: a second model (V2) was trained and rejected.**
- **Where V2 improved:** on a fresh, mostly transformed evaluation set, V2 reached 0.924 balanced accuracy (V1: 0.591) and 0 rule rewrites.
- **Failed pre-registered criteria:**
  - A2, evidence-grounded conflict recall: 0.725 against 0.838;
  - A7, repair quality: 0.795 against 0.80;
  - S1, benchmark balanced accuracy ≥ V1 − 0.02: V2 scored 0.410;
  - S3, at least 6/21 human-evidenced conflicts: V2 found 3/21.
- **Outcome:** V1 is the released model, and the 0.924 is **not** V1's performance. Details: [docs/supplementary/ITERATIVE_ADAPTATION.md](docs/supplementary/ITERATIVE_ADAPTATION.md).

The [model card](release/hf/README.md) lists every limitation. The most important ones:
- the benchmark labels are AI-written, not human-validated;
- most policy-conflict training data is synthetic;
- 17.4% of real compliant changes are falsely flagged;
- the model never abstains correctly (0 of 4 cases);
- its explanations are often not grounded in the actual violation.

A 40-item blinded human audit of the benchmark labels was **prepared but not carried out**.

**What the public files let you check (232 / 199 / 33):**
- **232 original evaluation items.** All ids and reference labels are public. Every headline metric (balanced accuracy, recalls, false flags, raw rewrites, CIs, p-values) is fully recomputable from the published predictions.
- **199 items with source excerpts.** These are the publicly distributable inference inputs. A fresh re-run of the model can reproduce results only on these. The recorded predictions give 0.4747 on these 199 (VALID 113/136, POLICY_CONFLICT 35/59, INSUFFICIENT_EVIDENCE 0/4).
- **33 items with withheld source excerpts.** Their licence could not be verified at the excerpted commit. Their labels are public but cannot be checked against the freeze hash.
- **Guarded rewrites.** The guard reads the rule text, so the post-guard count can be checked independently only for the 5 raw rewrites on public rows (1 remains). The other 3 raw rewrites fall on withheld rows.

## How it works

```mermaid
flowchart LR
  A[GitHub mining<br/>rule-citing fix PRs<br/>+ random commits] --> B[Benchmark candidates<br/>342 items]
  B --> C[Reference labels: OpenAI Codex<br/>told not to read predictions;<br/>Qwen3.5-9B second rater]
  C --> D[(Frozen benchmark v1<br/>232 items, SHA-256 manifest)]
  E[Real instruction-file history<br/>path evidence] --> G[Training set<br/>1,328 rows]
  F[Programmatic policy scenarios<br/>checker-confirmed] --> G
  H[Adaption Invent pilot<br/>60 rows] --> G
  G --> I[Adaption AutoScientist<br/>Qwen3.5-4B SFT, LoRA r=32<br/>2 iterations, 39 min]
  I --> K[load_adapter.py<br/>refuses silent weight drops]
  K --> L[Kaggle 2xT4 eval<br/>recorded predictions]
  D --> M[score.py + verify_metrics.py<br/>repo-clustered bootstrap]
  L --> M
  M --> N[guard.py: post-hoc<br/>rule-rewrite guard]
```

- **Labels:** `POLICY_CONFLICT`, `STALE_FACT`, `SUPERSEDED_DECISION`, `VALID`, `INSUFFICIENT_EVIDENCE`.
- **Output:** JSON `{"label", "evidence", "repair"}`. Input and output formats are defined in `src/prompts.py` (`render_input`, `parse_output`).
- **Separation:** training repositories, organisations, fork networks and commits are disjoint from the benchmark. Benchmark data was never uploaded to Adaption.

## Reproduce

Full detail, including which versions are verified and which are only recommended: [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md). The four levels:

1. **Install and unit-test (CPU, public).**

   ```bash
   python3 -m pip install -r requirements-test.txt
   PYTHONPATH=src python3 -m pytest -q
   ```

   On a clean clone this gives 62 passed and 12 skipped. The skipped tests need the restricted training data, and each says so.

2. **Benchmark integrity and metric recomputation (CPU, public).**

   ```bash
   PYTHONPATH=src python3 src/verify_benchmark.py
   PYTHONPATH=src python3 src/freeze.py --check
   PYTHONPATH=src python3 src/verify_metrics.py
   ```

   `verify_metrics.py` recomputes every headline balanced accuracy, CI, p-value, false-flag count and raw rewrite count over all 232 items, from the published predictions in `reports/predictions/`. The post-guard rewrite count is checkable only on public rows (see above).

3. **Model loading and inference (GPU, public).**
   - Weights: the Hugging Face repository (to be published).
   - Inference: `release/hf/demo.py`, or `load_adapter.load("Qwen/Qwen3.5-4B", "<adapter folder>")`.
   - Benchmark re-scoring on Kaggle: `release/kaggle/agentrule_auditor_eval.py`. It prints the artefact hashes and library versions, then re-runs the model on the 199 items with excerpts (partial fresh reproduction; compare with 0.4747).

4. **Training reproduction (restricted).**
   - Requires the unpublished training data and Adaption AutoScientist access.
   - The construction code is in `src/` (`build_train_pool.py`, `gen_policy.py`, `assemble_train.py`, `split_train.py`), and the run record is `reports/autoscientist_run.json`.

| Path | What it is |
|---|---|
| `src/prompts.py` | Input renderer and output parser (vendored; byte-identical to the file hashed at benchmark freeze) |
| `src/verify_benchmark.py`, `src/freeze.py` | Benchmark integrity |
| `src/score.py`, `src/verify_metrics.py`, `src/stats_clustered.py` | Scoring; independent recomputation |
| `src/load_adapter.py`, `src/guard.py` | Safe adapter loading; post-hoc guard |
| `src/build_train_pool.py`, `src/gen_policy.py`, `src/assemble_train.py`, `src/split_train.py`, `src/audit_train.py`, `src/invent_pilot.py`, `src/mining/` | Training-data and benchmark construction (needs restricted data) |
| `release/hf/` | Model card and files for Hugging Face and Kaggle Models |
| `release/benchmark/` | Benchmark dataset files |
| `reports/predictions/` | Recorded per-item predictions of all five benchmark systems (labels only) |
| `reports/` | Verification output, audits, run record, release-check log |
| `docs/SUBMISSION.md` | Pre-registered criteria, deviations, compliance, credits |
| `docs/supplementary/` | SWE-CC external check, human-evidence study, V2 iteration, third-party notices |

## Licensing

| Material | Licence |
|---|---|
| Original project code (`src/`, `tests/`, `release/hf/*.py`, `release/kaggle/`) | Apache-2.0 ([LICENSE](LICENSE)) |
| Adapter weights | Apache-2.0. The open-weight release is required by the Adaption-organised challenge. Adaption's terms do not state a licence for exported weights; see `docs/LICENSING.md` |
| Base model Qwen/Qwen3.5-4B | Apache-2.0, Copyright 2026 Alibaba Cloud (not redistributed here) |
| Third-party excerpts in the benchmark and supplementary docs | Each source's own licence at the excerpted commit (MIT, Apache-2.0, BSD, MPL-2.0); notices in `release/benchmark/THIRD_PARTY_NOTICES.md` and `docs/supplementary/THIRD_PARTY_NOTICES.md`. The excerpts of 33 benchmark rows are withheld because their licence could not be verified |
| Benchmark annotations, dataset structure and recorded predictions | CC BY 4.0 (`release/benchmark/LICENSE.md`). Quoted source text stays under its source licence |

Full breakdown: [docs/LICENSING.md](docs/LICENSING.md).

## Provenance and originality

- **AI assistance:** the code was written with AI coding assistance (Claude Code). The benchmark reference labels were written by OpenAI Codex. Details and the open questions about provider terms: [docs/PROVENANCE.md](docs/PROVENANCE.md).
- **Relation to the author's earlier entry:** the author separately entered a different hackathon (Agentware 2026) with **ContextProof Agent**, an agent in a related problem area that uses the same five-label taxonomy.
  - The taxonomy originated in this project's earlier research phase.
  - A line-level comparison of the two public code bases found **one** shared boilerplate line (`ROOT = Path(__file__).resolve().parents[2]`) out of 2,382 distinctive lines here.
  - This project's deliverables (an open-weight model, a training set and a frozen benchmark) are not in that repository.
  - The boundary statement and method are in [docs/PROVENANCE.md](docs/PROVENANCE.md).
