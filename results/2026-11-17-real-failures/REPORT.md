# Real-paper failure check — 17 November 2026

Three CLI Proxy API requests were made using its `gpt-6-luna` alias: epoxidation Figure 2, iodination Figure 2, and iodination Table 1. No retries, full-paper batch, or new GPU recognition run was performed. Existing upstream full-pipeline outputs from commit 479e812 were the baseline. This is targeted live recovery from saved hybrid-pipeline failures, not a fresh end-to-end run of either pipeline or a model-controlled baseline comparison.

## Results

| Case | Saved upstream finding | Live recovery |
| --- | --- | --- |
| Epoxidation 3ai / 3aj | Neither label present in final reactions | Both recovered; 54% yield / 93% ee and 92% yield / 95% ee match the page |
| Iodination 3i / 3j | Recognizer candidates present, both absent from final reactions | Both recovered; 74% yield / 86:14 er and 72% yield / 81:19 er match the page |
| Table 1, entry 7, P2 | Existing reaction/catalyst data incomplete | 94% yield / 96:4 er recovered; P2 exact graph still unresolved |

All four missing product labels survive the new ledger recovery path. All ten selected yield/selectivity values across five records match the source. This is a deliberately selected development sample, not a recall or precision estimate.

The Table 1 row was already represented among legacy reactions without a stable entry label. Its `before_records: 0` in the runner summary means the new entry matcher could not uniquely associate that old record with entry 7; it must not be interpreted as proof that the old extraction omitted that experimental row.

## Remaining errors

- `3i` returned null temperature; its shared source temperature is −20 °C. The CH2Cl2 footnote overrides solvent only.
- `3i` and `3j` returned calculated ee values (72% and 62%). The source reports er, so these are unreported derived fields and count as errors.
- Epoxidation product/substrate graphs and every catalyst graph remain unresolved. No complete experiment with all required exact inputs was recovered.
- Iodination substrate/product SMILES parse without wildcard atoms. Product strings match the saved recognizer candidates, which were supplied as evidence. This is evidence reuse, not independent recognition success. Axial stereochemistry and exact chemical identity are not established by these parsing checks.
- Of 15 selected condition fields (temperature, loading, solvent), 14 match. Counting the two unreported ee additions gives 14/17 checks passed. All raw outputs are preserved, including these errors.

Recovery prompt instructions in our fork now explicitly forbid converting er to ee and require inheritance of shared temperature/solvent/loading with cited overrides. This prompt adjustment passed the three local ledger regression tests, but was not retested with the model to keep this run small. Existing outputs were not silently corrected.

## Method and provenance

The original PDFs were rendered with Poppler at 144 dpi; full relevant pages were visually inspected. Target identities came from manual source inventory and saved recognition. Each page received one focused request for its target record(s), with page text and full image. No expected numerical answer was supplied. Corrections were passed to the production `Ledger.recover` implementation, and unmatched structures remained unresolved. The benchmark groups targets per page into one request; current production missing-entry recovery normally calls per entry. Independent inventory, planner, specialist agents and final synthesis were not rerun.

Source DOI: epoxidation 10.1038/s41467-024-49435-2, PDF page 4; iodination 10.1038/s42004-025-01584-1, PDF pages 3–4. Supporting information was not fetched. Source hashes and baseline paths are in `cases.json`. Original baseline files were left unchanged.

Requests took 31.7, 32.2 and 13.3 seconds (77.2 seconds total). Provider-reported usage totals 11,241 input and 3,431 output tokens, 14,672 total, with zero reported cache tokens. Image tokens are not separately reported. Billing cost, GPU recognition time and cost per correctly complete experiment cannot be calculated from this run; no complete experiment was verified.

HPC access was restored and RDKit scoring ran as Slurm job 2319591 on the CPU partition. `score.json` records graph parsing and outcome checks. `source-review.json` records assistant visual checks, not independent expert chemistry review. No HPC GPU or extraction jobs were launched.

## Artifacts

- `cases.json`: PDF hashes, source pages and saved baseline files.
- `epoxidation/`, `iodination/`, `catalyst/`: request hashes, raw responses, corrections, before/after ledgers.
- `ground-truth.json`, `source-review.json`, `score.json`: limited source-reviewed fields and mechanical scores.
- `run.py`, `score.py`: reproducible bounded runner and HPC scoring script. Runner refuses to repeat an attempted API request.

Next component to address is structure reconstruction using the missing scaffold/definition evidence, starting with epoxidation (S)-4a and iodination P2. Parser benchmarking remains pending; this check does not establish a parser benefit or the plan's rollout targets.
