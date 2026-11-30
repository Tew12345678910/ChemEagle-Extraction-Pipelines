# Row-linkage improvements and bounded checks

The update preserves experiment rows across review failure, uses shared compound definitions instead of repeating full structures per row, and adds a focused structure-resolution step.

## Changes

1. **Compact compound catalog.** Extraction defines distinct identities once and links each row to them with separate identity evidence and measured-product flags. Different substitutions remain distinct. Public results and exports still receive inline compound records. Unknown/duplicate catalog IDs fail explicitly.
2. **Strict response schemas.** Extraction, review and focused transcription use strict JSON Schema where supported. Format negotiation falls back only on an explicit unsupported-format error, retains the schema in the fallback prompt, and does not retry unrelated billing/auth errors. Incomplete or refused completions are rejected.
3. **Non-destructive review.** Review returns keep/correct/reject decisions keyed by unique row IDs. Missing, empty, malformed or failed review retains the candidate with an unreviewed note. Corrections and rejections require current-page evidence and a reason. Review provenance is retained inside each page result for durable jobs. Explicit review citations can supply missing row-link identity evidence.
4. **Focused structure resolution.** After row review, one additional call targets at most four unresolved definitions, prioritizing a shared substrate pair, catalyst and measured product. It receives images and structure-specific text, independently of the long experiment ledger. It has a 60-second deadline. Updates cannot change compound identities or apply to unrequested IDs. Graphs without complete identity/structure evidence remain partial; usable graphs are retained for review.
5. **Row-completeness checks.** Scope panels are explicitly requested as individual rows. A grouped record with multiple measured products and no individual outcomes remains flagged and cannot be marked fully reviewed. Embedded designation/entry strings are separated into their corresponding fields.

Detailed production extraction uses at most three successful generations: extraction, row review and focused resolution. Screening uses extraction only. Extraction and review retain the existing 180-second deadlines. Optional failures never regenerate the page. No deployment or remote push was performed.

## Verification, kept small

### Local regression checks

47 tests passed across `test_pipeline.py`, `test_row_review.py` and `test_provider_transport.py`. Changed Python paths passed Ruff; Git diff whitespace checks passed. These cover independent row evidence, distinct substitutions, scoped catalog updates, unknown IDs, preserved zero-ee values, failure retention, citation-required corrections/rejections, aggregation warnings and provider-format negotiation.

### Fresh CLI Proxy check: one page, two requests

The check used the existing local CLI Proxy API's `gpt-6-luna` alias and the first frozen case, `8d476423856418bc-p5` (22 reference rows). No batch was restarted.

- Extraction returned valid JSON in 158.0 seconds; row review returned valid JSON in 79.3 seconds, both within the 180-second limit.
- The extraction returned 11 candidate records, including an aggregate scope record. It recovered no complete required input-graph sets.
- The combined review still did not transcribe missing structures. This motivated the final separate structure-only step and aggregation checks.
- The final focused-step prompt was not exercised with a fresh model request. It was checked through the offline integration replay below to respect the small test limit. The final prompt also adds explicit instructions against aggregating product panels; its effect on row recall is unmeasured.

These results demonstrate syntax recovery on one development page, not improved chemistry accuracy, row recall, full pipeline acceptance or production deployment. Raw responses, settings and the tested generation-pipeline hash are in `focused-improvement-20261117/`.

### Offline replay: two saved validation failures, zero API calls

The existing valid extraction outputs for `c354e168b08d111c-p3` and `c354e168b08d111c-p4` were replayed with their actual malformed/empty review outputs.

| Measure | Previous improved pipeline | Updated review replay |
| --- | ---: | ---: |
| Delivered candidate records | 0 | 31 (14 + 17) |
| Matched reference outcomes at a unique source entry | 0/27 | 22/27 |
| Complete required input-graph sets | 0/27 | 0/27 |

The 31 candidates are model outputs, not 31 independently verified experiments. The source-entry association scorer is heuristic and still needs source review. The original main-branch outputs matched 27/27 outcomes on these two pages; the updated replay has not exceeded that baseline. Replays verify failure recovery, not fresh extraction quality. Evidence is under `replayed-validation-failures/`.

### Offline structure integration: zero API calls

An earlier independently verified transcription of the same paper's 2-methoxyfuran reagent (`COC1=CC=CO1`, canonical match confirmed in the earlier control) was replayed through the final focused-resolution code. The wrapper supplies the selected catalog identity and existing structure evidence; it is not a fresh response to the new focused prompt.

The graph linked to nine matching, reviewed row records, preserving their separate evidence. The grouped/unreviewed record remained unresolved. This checks graph-to-row propagation and evidence gates; it does not establish the new resolver's live accuracy or complete substrate/catalyst/product recovery. Evidence is in `focused-improvement-20261117/offline-control-linkage/`.

## Remaining limits

The full exact-input-graph gap remains open. A fresh end-to-end run of the final focused resolver has not been performed. Full measured-product graph truth and separate condition-linking accuracy were not evaluated. Only two fresh model requests were made during this improvement; all subsequent checks reused saved data. There are no active extraction helpers.
