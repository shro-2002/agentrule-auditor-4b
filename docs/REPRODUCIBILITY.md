# Reproducibility

What an outside engineer can reproduce from this repository, and what depends on material that is not published. Run every command from the repository root. Python ≥ 3.12; the CPU code uses only the standard library.

## Level 1: install and unit tests (CPU, public)

```bash
python3 -m pip install -r requirements-test.txt
PYTHONPATH=src python3 -m pytest -q
```

**Expected on a clean clone: 62 passed, 12 skipped, 0 failed** (checked on a fresh copy on 2026-12-15, Python 3.13.5, pytest 9.1.0).

- **Why 12 are skipped:** they need the restricted training data under `data/`, which is not published. Each skip prints its reason.
- **Which files they are in:** `tests/test_build_train_pool.py` (module skipped: 4 tests, reported as one skip), `tests/test_gen_policy.py` (4 tests) and `tests/test_split_train.py` (7 tests).
- **Owner workspace:** with the restricted data present, the same suite runs 77 tests and all pass.
- **Not comparable with "66 tests":** earlier project documents mention 66 tests. That was the private workspace suite before the public-release tests were added.

## Level 2: model loading and inference (GPU, public)

- **Files:** the adapter folder is `release/hf/` in this repository (weights distributed on Hugging Face and Kaggle):
  - `adapter_model.safetensors`, SHA-256 `adac0ecc3831302d32aaf4ace95b42132784294f81852f3f18637a9f4c3bb83c`;
  - `adapter_config.json`, `load_adapter.py`, `prompts.py`, `guard.py`, `demo.py`.
- **Command:** `cd release/hf && python3 demo.py` runs three examples on a GPU with about 10 GB free.
- **Loading code:**

  ```python
  from load_adapter import RECOMMENDED_BASE_REVISION, load
  model, tok = load("Qwen/Qwen3.5-4B", "release/hf", revision=RECOMMENDED_BASE_REVISION)
  ```

- **Why the loader matters:** `load()` picks the model class that matches the adapter's tensor names (a vision-language layout). It then checks that every adapter tensor landed unchanged, and raises otherwise. A plain `AutoModelForCausalLM` + `PeftModel` load drops every LoRA weight silently.
- **Base revision:**
  - The evaluation runs loaded `Qwen/Qwen3.5-4B` without a revision and did not record which one they got.
  - `RECOMMENDED_BASE_REVISION` = `851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a` is that repository's current commit, last modified 2026-03-02, before any of our runs.
  - It is **recommended, not proven** to be the revision evaluated.
- **Base model path:**
  - AutoScientist exported the adapter with `base_model_name_or_path: togethercomputer/Qwen3.5-4B`, a Together-hosted copy that is not publicly readable.
  - The released config says `Qwen/Qwen3.5-4B`; that is the only edit to exported files.
  - The packaged evaluation below reproduced the result on the official base.
- **Release smoke test (2026-12-16, private Kaggle run, 2×T4).** The evaluation script:
  - loaded the adapter, using the default revision;
  - printed the expected SHA-256 for the adapter, the benchmark and `prompts.py` (all OK);
  - printed the runtime versions;
  - scored 8 public items.

  `demo.py` loaded the model with `revision=RECOMMENDED_BASE_REVISION`, then failed in `generate()`. That was a pre-existing tokenisation bug: in transformers 5.26 `apply_chat_template(return_tensors="pt")` returns a dict. It is fixed to use the same tokenisation as the evaluation script.

  **Re-run on 2026-12-16 (Kaggle 2×T4): passed end to end** on the public V1 adapter (`adac0ecc…`), `prompts.py` `d1465439…` and `demo.py` `ad8f3801…`. All three examples ran:
  - the policy conflict and the compliant change were correct;
  - the stale-fact example printed INSUFFICIENT_EVIDENCE with `guarded: true`: the post-hoc guard blocked the model's repair, the documented guard regression.

  The fix touches only `demo.py`. The evaluation script, the renderer, the adapter, the benchmark and the generation settings (greedy decoding, 320 new tokens) are unchanged.

### Dependency versions

| Package | Evaluated runs | Release smoke test (2026-12-16, Kaggle 2×T4) | Status |
|---|---|---|---|
| transformers | 5.26.0 | 5.26.0 | **Verified**, pinned |
| peft | not recorded (AC-10 loader runs: 0.22.0) | 0.21.2 (installed unpinned) | 0.22.0 is **selected**. 0.21.2 loaded the adapter and passed the tensor check |
| accelerate | not recorded | 1.15.0 | Unpinned |
| torch | Kaggle image | 2.11.0+cu130 (CUDA 13.0) | Kaggle image build |
| huggingface_hub | 2.7.0 (release-check log) | 2.7.0 | Observed |
| safetensors | not recorded | 0.8.0 | Observed |
| Python | 3.13 | 3.13.16 | Observed |

`requirements-inference.txt` holds these pins. The Kaggle script now prints every version at start-up, so future runs record them.

## Level 3: evaluation and metric recomputation

**CPU, public, from published files:**

```bash
PYTHONPATH=src python3 src/verify_benchmark.py   # 199 rows match the freeze exactly; 33 rows have excerpts withheld
PYTHONPATH=src python3 src/freeze.py --check      # same check through the original freeze tool
PYTHONPATH=src python3 src/verify_metrics.py      # all headline metrics from reports/predictions/ (a few seconds)
```

`verify_benchmark.py`:
- removes the three added metadata fields (`license`, `source_repo`, `excerpt_withheld`);
- re-serialises each row as `json.dumps(row, sort_keys=True) + "\n"`;
- checks the 199 rows that carry excerpts against their per-item hashes in `manifests/benchmark_v1.json`;
- checks that the 33 withheld rows carry no excerpt. Only their ids and order can be verified;
- the whole-file hash (`5edd523b…`) cannot be rebuilt publicly, because excerpts are withheld.

`verify_metrics.py` recomputes, for the five evaluated systems:
- balanced accuracy and per-class recall;
- false flags on VALID;
- rule rewrites, with and without the post-hoc guard;
- parse counts;
- the repo-clustered bootstrap CI and permutation p-value of the tuned model against the 4B comparators.

It shares no code with `src/score.py`. It reproduces the private run exactly:
- balanced accuracy: 0.1849 / 0.2454 / 0.2392 / 0.2771 / 0.4625;
- Δ +0.2171 with CI [0.1703, 0.2738], and Δ +0.2232 with CI [0.1778, 0.2779];
- p ≤ 1e-4 for both comparisons;
- rewrites 8. After the guard: 1 among the 5 rewrites on public rows; 3 rewrites fall on withheld rows, where the guard needs the withheld rule text.

The permutation p-value is (extreme + 1) / (10,000 + 1). A printed 0.0001 means p ≤ 1e-4, not an exact probability.

**`reports/predictions/`** holds the recorded predictions of the five systems on the 232 items:
- **Fields:** `id`, `system`, `label`, `repair_proposed` (bool) and `parsed` (bool).
- **Source:** they were derived from the original sealed prediction files, which are kept privately. Their hashes are listed in `reports/predictions/manifest.json`.
- **Not included:** raw generations, evidence text, repair text and prompts.

**GPU, public: re-scoring the tuned model on Kaggle.**
- `release/kaggle/agentrule_auditor_eval.py` (Kaggle, 2×T4, internet on) takes the model folder and the benchmark as inputs.
- It prints the SHA-256 of the adapter, the benchmark and `prompts.py`, and the runtime versions, then scores.
- A private run of an earlier version of this script, on all 232 items, reproduced 0.4625 exactly (`reports/release_check/`). That run predates the hash printing and the excerpt withholding.

**What still depends on private artefacts:**

| Claim | Why it is not publicly recomputable |
|---|---|
| κ 0.45 / 0.21 (Codex vs 9B rater) | Computed over all 342 labelled candidates. Only the 232 frozen items are published |
| Dev-set numbers (0.892, 0.668, guard effect on dev) | The dev set contains Adaption Invent rows, which are not redistributed |
| V2 numbers (0.924 etc.) | V2 data, weights and predictions are not released |
| SWE-CC numbers | Per-item reference and predicted labels are published (`reports/supplementary/swecc_results.json`). The inputs are not, because they contain third-party rule text and code |
| Supplementary 21-item results | Per-item results are published (`reports/supplementary/supp_eval.json`). The AI adjudication is a single-rater record |
| Base-model latency figures | Internal measurement logs, not published |
| Labels of the 33 withheld rows; the post-guard rewrite count on them | Their excerpts are withheld for licensing. Labels are published but cannot be checked against the freeze hash |
| Re-running the model on all 232 items | The Kaggle script can re-run only the 199 rows with excerpts. The recorded predictions give 0.4747 on those rows; the 232-item headline is 0.4625 |

## Level 4: training reproduction (restricted)

Not reproducible from public files. It needs:
- **the restricted training data under `data/`:** mined candidates, the pilot pool, the programmatic policy set and the Adaption Invent rows. They are not published because they include Adaption-generated text and data without collected per-row notices;
- **Adaption AutoScientist access and credits.**

**Code and record that are published:**
- the construction code (`src/build_train_pool.py`, `src/gen_policy.py`, `src/assemble_train.py`, `src/split_train.py`, `src/audit_train.py`, `src/invent_pilot.py`, `src/mining/`);
- the run record (`reports/autoscientist_run.json`);
- the audits (`reports/train_audit.md`, `reports/mining_yield.md`, `reports/contamination_v0.md`).

**Run settings:** AutoScientist run `661d045f-258a-4b3d-92ff-72c78756c020`, Qwen/Qwen3.5-4B, instruction SFT, LoRA r 32 / α 64 / dropout 0, 3 epochs, learning rate 1.5e-4, cosine schedule, 2 iterations, best win rate 0.5919.

## Vendored renderer

`src/prompts.py` is byte-identical to `release/hf/prompts.py` and to the renderer hashed at benchmark freeze: SHA-256 `d14654391d1537ce8b477cc7e2c5a5fffcbbf8d1d89f94919ffe9c7f42211def`, recorded in `manifests/benchmark_v1.json`. It originated in this project's Phase 0 research code and was copied into this repository unchanged.
