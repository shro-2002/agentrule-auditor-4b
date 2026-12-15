# Licence terms for the AgentRule-Auditor benchmark v1

This dataset combines material under different terms.

1. **Third-party excerpts.** Each row's `input` field quotes instruction-file text and code from the repository named in `source_repo`.
   - Those excerpts remain under that repository's licence, recorded per row in `license`.
   - The licence texts, copyright notices and NOTICE files are reproduced in `THIRD_PARTY_NOTICES.md`.
   - The excerpts are modified: long diffs and files may be truncated, and the fix diff is reversed for suite B2.
   - The MPL-2.0 excerpt (one row) stays under MPL-2.0. Its source form is available at the linked repository.
   - 33 rows carry no excerpts: their licence could not be verified at the excerpted commit.

2. **Annotations and dataset structure.**
   - **Covered:** the reference labels (`gold_label`, `gold_label_owner`), the choice of decisive lines (not the quoted text itself, which stays under its source licence), item ids, `suite`, `pair_id`, `repo`, `excerpt_withheld` and the schema.
   - **Licence:** Creative Commons Attribution 4.0 International (CC BY 4.0), https://creativecommons.org/licenses/by/4.0/.
   - **Origin of the labels:** they were produced by an AI annotator (OpenAI Codex), whose terms assign the output to the user.
   - **Attribution:** "AgentRule-Auditor benchmark v1".

3. **No warranty.** The reference labels are AI-generated and have not been validated by a human. See `README.md`.
