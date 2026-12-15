# Licensing

This is an engineering record of what is licensed how, and which questions are still open. It is not legal advice.

| # | Material | Where | Licence | Basis | Status |
|---|---|---|---|---|---|
| 1 | Original project code | `src/`, `tests/`, `release/hf/*.py`, `release/kaggle/` | Apache-2.0 (`LICENSE`) | Written for this project and its Phase 0 research stage, with AI coding assistance. A search found no third-party copyright, licence or "adapted from" markers. Anthropic's terms assign Claude outputs to the user | Licensed |
| 2 | Adapter weights | `release/hf/adapter_model.safetensors` (Hugging Face and Kaggle) | Apache-2.0 (same as the base model) | **Permission to publish: established** by the organiser's rules and documentation (see below). Qwen Apache-2.0 obligations are met: licence copy, change notice and attribution in `release/hf/NOTICE` | Licensed. One open point: Adaption's terms do not state a licence for exported weights |
| 3 | Base model | Qwen/Qwen3.5-4B, not redistributed | Apache-2.0, Copyright 2026 Alibaba Cloud | HF card `license: apache-2.0`, not gated (checked 2026-12-15, revision `851bf6e…`) | Attribution in `release/hf/NOTICE` |
| 4 | Third-party excerpts in the benchmark | `release/benchmark/agentrule_auditor_bench_v1.jsonl` | Each source's licence at the excerpted commit, per row: 199 rows (MIT 137, Apache-2.0 59, BSD-2-Clause 2, MPL-2.0 1) | Licence verified at each excerpted commit. Notices for the 151 distributed repositories in `release/benchmark/THIRD_PARTY_NOTICES.md`, with a modification statement (Apache-2.0 §4(b)) | Licensed. **33 rows withheld:** licence unverified at the commit |
| 5 | Benchmark annotations and dataset structure | labels, ids, suites, pairing, schema, the `excerpt_withheld` flag | CC BY 4.0 (`release/benchmark/LICENSE.md`) | Labels written by OpenAI Codex; OpenAI's terms assign output to the user. Quoted rule words and diff lines are not covered; they stay under their source licence | Approved by the owner |
| 6 | Supplementary research excerpts | `docs/supplementary/HUMAN_EVIDENCE_*.md` | Each source's licence | `docs/supplementary/THIRD_PARTY_NOTICES.md`: licence text at the quoted commit for the 7 source repositories, plus openthread's NOTICE | Covered |
| 7 | SWE-CC results | `docs/supplementary/SWE_CC_*.md`, `reports/supplementary/swecc_results.json` | Results and ids only; no SWE-CC rule text or code redistributed | SWE-CC is MIT (https://github.com/dangtruong01/swe-cc-arxiv); SWE-bench instance ids are public identifiers | Covered |
| 8 | Recorded predictions | `reports/predictions/` | CC BY 4.0 | Labels and booleans produced by the Qwen base models (Apache-2.0, no output restrictions) and by the adapter (our model) | Approved by the owner |
| 9 | Training data, including Adaption Invent rows | not published | — | Adaption's terms limit platform "Content" to personal or internal use; publication permission was not obtained | Not released |

## Adapter weights: basis for publication

**Permission to publish (established):**
- **Organiser:** the Adaptive Intelligence Challenge is organised by Adaption, which supplied the credits and the AutoScientist training used here.
- **Rules:** the challenge rules (section 3, https://hackculture.io/hackathons/adaptive-intelligence-challenge, read 2026-12-15) say "The final model must be released with open weights and submitted on both Kaggle and Hugging Face".
- **Overview page:** the challenge overview lists the step "Export and release. Publish open weights to Hugging Face and Kaggle."
- **Adaption documentation** (https://docs.adaptionlabs.ai, "Download the model"): "To publish manually to Hugging Face, create an empty model repository and upload the extracted files", and "Need to publish on Hugging Face: download the model … and upload the files".

**Licence applied:** Apache-2.0, matching Qwen/Qwen3.5-4B. The base model's obligations are met:
- a copy of the licence (`release/hf/LICENSE`);
- a statement of changes (LoRA fine-tuning; the edited `base_model_name_or_path`);
- the retained notice "Copyright 2026 Alibaba Cloud" (`release/hf/NOTICE`);
- no use of the Qwen name as the model's brand.

**Remaining point (licence only, not permission):**
- Adaption's Terms of Service (last updated 24 Feb 2026, https://adaptionlabs.ai/terms-of-service) do not name a licence for exported weights.
- They license Adaption's own "Content" for personal, non-commercial or internal business use. We read that as covering Adaption's materials, not weights trained on the user's own uploaded data, which the terms leave in the user's ownership ("You retain full ownership of all of your Contributions").
- If Adaption states specific terms for exported weights, the licence statement will be updated.

## MPL-2.0 obligations

The benchmark row `R-8f3965` quotes `jinja2cpp/Jinja2Cpp` (MPL-2.0). MPL-2.0 requires that:
- the excerpt stays under MPL-2.0: its row carries `license: MPL-2.0`;
- recipients are told the source form is available: the notices header points to the repository;
- the licence text is included: it is in `THIRD_PARTY_NOTICES.md`.

The dataset as a whole is a "Larger Work", so other rows are unaffected. No MPL-2.0 material is in the training data.

## Licence history of benchmark sources (resolved by withholding)

Licences were recorded at repository level when the benchmark was mined. On 2026-12-15 each row's repository licence was re-checked through the GitHub API at the excerpted commit. Results: `reports/benchmark_licence_at_commit.json`.

| Result at the excerpted commit | Repositories | Rows | Treatment in the public file |
|---|---|---|---|
| Licence verified and equal to the recorded licence | 150 | 198 | Published with excerpts |
| Licence verified but different (`OpenCoworkAI/open-codesign`: Apache-2.0 then, MIT now) | 1 | 1 | Published; `license` set to Apache-2.0, and the NOTICE at that commit reproduced |
| No licence file detectable | 10 | 18 | **Excerpts withheld** |
| Licence file present but not classified ("NOASSERTION") | 11 | 15 | **Excerpts withheld** |
| **Total** | 172 | 232 | 199 with excerpts, **33 withheld** |

- `yee94/yuri` is counted in the first row: MIT at the excerpted commit. GitHub classifies it as NOASSERTION today, which does not affect the excerpt.
- **Clearance count: exactly 33 rows from 21 repositories.** Their ids, labels and cluster fields stay public, so the reported results are unchanged.
- The private frozen benchmark keeps all 232 items unchanged.

## Base-model naming

The model is named "AgentRule-Auditor-4B", not after Qwen, and does not imply endorsement by Alibaba or Qwen (Apache-2.0 §6).
