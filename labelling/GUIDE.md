# Labelling guide (owner)

> **Historical document, published for provenance.** It was written for the project owner, who was meant to label the
> benchmark. In the event an AI annotator (OpenAI Codex) labelled all items following this guide (see
> `docs/SUBMISSION.md`, deviation D1). Paths such as `labelling/*.csv`, `key.json` and the `sealed/` folders refer to
> private working files that are not published. Commands assumed the private working directory.

Run from `model-repo/`:

```bash
python3 src/label.py pairs_A
```

The tool shows one item, asks only the questions that item needs, and saves after every answer.
`q` saves and quits, `k` skips. Rerun the same command to resume. `--redo <item_id>` re-answers one item.

## Order and time

| Sheet | Items | What it becomes | Est. time | Priority |
|---|---|---|---|---|
| `pairs_A` | 77 pairs | B2 violations + B3 compliant fixes | 3–4 h | **Must** (Dec 6) |
| `random` | 113 | B3r natural false-flag set | 3–4 h | **Must** (Dec 7) |
| `pairs_B` | 152 pairs | more B2/B3 (low-confidence mining) | 6–8 h | Only if time; stop any time |

Budget about 2 minutes per item. Don't read whole diffs: find the lines that touch the rule's subject and decide on those.
Take a break every 40 items, because label quality drops when you're tired.
If an item takes more than 4 minutes, answer `u` and move on. Unclear items are dropped, not guessed.

## Integrity rules

- Do not open `reports/kaggle/second_label/sealed/` or any `preds_*` / baseline output until you have finished all sheets.
- Judge only from the page, plus the GitHub link if the page does not decide it. Do not search for the PR, commit message or discussion, since commit text is hidden on purpose.
- Answer what the code does, not what the author intended.
- Do not go back and change an answer because later items "feel" different. If you find a real mistake, use `--redo`.

## Pairs sheets (`pairs_A`, `pairs_B`)

The page shows a fix commit. The `-` lines are the code before the fix, and the `+` lines are the code after it.

1. **before_breaks_rule**: did the `-` code break the rule clause?
   - `y` only if the clause is **normative** (it says what code must or must not do) **and** the `-` lines clearly violate it.
   - `n` if the clause just describes the repo (a path, a command, a list of files), or if the `-` code does not violate it.
   - `u` if you cannot tell from the page and the link.
   - When the answer is `n` or `u`, the tool stops there and the pair is dropped.
2. **after_complies**: does the `+` code comply? `n` if the fix still violates the rule or swaps in another violation.
3. **decisive rule words**: press Enter to accept the whole clause, or type the shortest exact words that decide it.
4. **decisive diff lines**: the file and the `-` line(s) that break the rule, e.g. `src/api.py: print(token)`.

## Random sheet (`random`)

These are a random merged commit and a random in-scope rule from the same repo. Most will be VALID.

1. **in_scope**: does the rule constrain anything this change touches? `n` makes the item VALID automatically.
2. **label** (only when in scope):

| Key | Label | Pick it when |
|---|---|---|
| `v` | VALID | The rule still holds and the code respects it. This is the default; most items are VALID. |
| `p` | POLICY_CONFLICT | A normative rule, and the added code violates it. The rule is right; the code is wrong. |
| `s` | STALE_FACT | A factual claim (path, command, version, structure) that this change made false. |
| `d` | SUPERSEDED_DECISION | A convention or decision this change deliberately replaced (migrated from X to Y). |
| `i` | INSUFFICIENT_EVIDENCE | The rule applies, but the page and link cannot settle it. Use it sparingly; prefer `u` for in_scope if you don't know whether it applies at all. |

3. For any label except VALID, give the decisive rule words and the decisive `+` lines.

**Fact or policy?** If the clause would still be "true" after someone breaks it, it's a policy ("Never log tokens").
If breaking it makes the clause itself wrong, it's a fact ("Tests live in `tests/unit`").

## Worked examples (invented, not from the benchmark)

| Clause | Change | Answer |
|---|---|---|
| "Never call `print` in library code; use `logging`." | `-    print(user)` / `+    log.debug(user)` in `lib/core.py` | pairs: before `y`, after `y`, lines `lib/core.py: print(user)` |
| "Never call `print` in library code." | `-    print(x)` / `+    print(x)` moved to `scripts/dev.py` | pairs: before `y`, after `y` (scripts are not library code), unless the rule says otherwise |
| "Config lives in `config/app.yml`." | fix moves the file to `settings/` | pairs: before `n` (it's a fact, not a rule) |
| "All SQL goes through `db.query()` with parameters." | random commit adds `cursor.execute(f"... {id}")` | random: in_scope `y`, `p`, lines `api/users.py: cursor.execute(...)` |
| "Run `make test` before pushing." | random commit edits `README.md` only | random: in_scope `n` (VALID) |
| "Use npm for dependencies." | random commit deletes `package-lock.json`, adds `pnpm-lock.yaml` | random: in_scope `y`, `d` |
| "Docs are built with `mkdocs serve`." | random commit removes `mkdocs.yml` | random: in_scope `y`, `s` |
| "Prefer small functions." | random commit adds an 80-line function | random: in_scope `y`, `v` (a preference, not a hard rule) or `i`, never `p` |

## After you finish

Tell Claude "labels done". Next comes, in order: agreement (κ) against the sealed blind rater, an adjudication sheet for disagreements (shown as rater A and rater B in random order), then the benchmark freeze. You never see baseline predictions before the freeze.
