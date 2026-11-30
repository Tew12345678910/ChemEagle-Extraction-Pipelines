# ChemEagle 10-PDF speed and accuracy pilot

Ten distinct main-article PDFs, 66 physical pages. The papers are a convenience sample of born-digital chemistry articles from the curated corpus. The quantitative ground truth covers one source region per paper: three optimization tables and seven product-scope schemes or figures. A separate omitted-table audit covers 14 more printed outcomes. The two denominators below measure the checked regions. Whole-paper outcome recall remains unmeasured.

The 153 numeric outcomes were transcribed from the source images. One inherited value was corrected and 15 additional printed rows were added. The 134 product graphs come from the source-linked curated corpus and were compared with RDKit canonical, non-isomeric SMILES. The accuracy of stereochemistry, reactants, conditions and yield basis remains unmeasured. Zero yields without a product were excluded from graph scoring. A correct exact yield requires its own physical page, region, and unique printed entry. Ambiguous conflicting yields do not count as correct.

| Workflow | Exact yields / 153 | Product connectivity / 134 | Model requests | Summed processing time |
|---|---:|---:|---:|---:|
| Luna, whole-document text | 50 | 0 | 10 | 4m 34s |
| Local tables + Luna crops | 152 | 0 | 7 | 1m 43s |
| Local tables + Luna crops, OCR-triggered Sol retry (replay) | 153 | 13 | 8 | 2m 14s |
| Local tables + Sol crops | 153 | 77 | 7 | 3m 36s |
| Local tables + Sol crops and table-product reads | 153 | 118 | 10 | 5m 18s |
| Focused Sol + three targeted page reads | 153 | 129 | 13 | 7m 03s |
| Sol on 41 screened pages + local tables (replay) | 153 | 129 | 18 | 15m 33s |
| Sol on all 66 pages + local tables (replay) | 153 | 129 | 30 | 17m 00s |
| Original ChemEagle, one matched region per paper | 19 | 75 | 104 | 90m 53s |

Times sum the individual request or worker durations. Estimate elapsed time separately for the worker count and provider capacity. Model-route timings exclude PDF preparation and OCR. The original pipeline times include model initialization within each per-crop process and its relay wait. The size of the input and available proxy capacity will change wall time. The original pipeline uses the same Sol proxy alias with its normal multiple prompts and preserve-entries enabled. In the single-call comparison, Sol used low reasoning and Luna used none. The crop arms use visually located anchors. The detector audit measures region discovery separately. The whole-page arms select pages without scores and all-page mode processes the previously omitted pages too. The merge and OCR escalation were replays of actual saved calls and deterministic outputs.

## Where the runtime went

- The original pipeline made 104 sequential model calls across ten regions on a three-worker GPU array. Across workers, 83m 06s of 90m 53s (91.4%) elapsed between queuing a request and receiving its response. The median wait was 34.6s and the longest wait was 300.4s. The response wait includes inference, relay queueing and both SSH transfers.
- The array finished in 35m 10s of active wall time with a two-slot proxy relay. The relay completed 3.0 requests per minute between the first request and last response. That rate is a measurement for these prompts and this relay setup. Additional GPU workers alone leave the shared model call limit in place. See the request timestamps and Slurm accounting.
- The earlier 578-image job also recorded two laptop SSH disconnects, repeated HTTP 503 overloads, and individual images that stalled in native recognition. Those failures required restarts or sectioned image retries. See the earlier batch run log.

## Discovery and data integrity

- Poppler extracted text from all 66 pages in 0.84s. The initial heuristic selected 40 pages. Accepting the plural 'yields' recovered one additional benchmark page and its eight numeric outcomes. The 25 omitted pages were also evaluated separately.
- VisualHeist identified 74 regions across the ten PDFs. Every matched anchor had at least 86.8% area covered by its best detected crop. It assigned the right caption to 4/10 best matches. The nearby-text linker raised that to 6/10. Correct geometry alone is not proof that the crop is correctly associated with the paper's numbered caption.
- One detector load took 4m 15s. The subsequent ten documents took 1m 19s in the same warm process, including PDF parsing and crop generation from pre-rendered pages. Warm-start performance includes the first document's initialization overhead. Render and model-cache staging are separate.
- The original ChemEagle pipeline recorded yield fields in all three table specialists, then omitted them from the final reaction rows. The local parser preserved the row-level values. See the legacy table field audit.
- The omitted-page pass recovered a full optimization table that the first screen missed. Nine of its 14 values are lower bounds above 95%, which the model placed in an exact numeric field. The revised parser retained all 14 printed strings and encoded nine strict lower bounds. It flagged mixed measurement methods for review rather than assigning a single basis. The omitted-page pass also returned outcomes in experimental prose. Some duplicate figures, and their whole-paper recall and precision remain unmeasured.
- Apple Vision OCR found the single scheme label absent from the Luna output. It triggered one Sol retry on seven scheme crops in replay, recovering the missed yield. The OCR inventory was incomplete. It can trigger escalation where it sees an extra label. The HPC OCR equivalent still needs validation.

## Recommendation for the 10,000-PDF job

1. Deduplicate PDFs by SHA-256 and link main articles to SI. Extract the embedded text from every page once. Run a warm GPU region detector. Retain both text and display coordinates. Treat tables and unnamed figure crops as candidates even if a caption keyword filter misses them.
2. Parse machine-readable yield columns and preserve the printed value, inequality, basis evidence and row-specific footnotes. For a yield-only dataset, try Luna on figure crops and escalate mismatches or unreadable coverage to Sol. Review measured yield and selectivity separately and reconcile duplicates across prose, tables, and SI.
3. For structure-aware records, start with Sol on padded figure crops and small table diagrams. Escalate missing structures, weak caption links, contradictory results, multi-panel ambiguity, or stereo-sensitive cases to page and SI context. A targeted retry on three pages matched the broad read on the checked graphs with less than half its summed processing time. Routing used missing or invalid product graphs and repeated variable R labels, with the details in the saved routing manifest. Keep uncertain structures pending, even when their SMILES parse.
4. Run warm HPC workers for detection and a separate model request queue on an approved always-on host. Save one result per PDF hash, source region and extraction version so interrupted runs can resume individual regions. Increase request concurrency gradually within the proxy's available capacity and back off on overload. Budget by detected regions, ambiguity, calls and review load. The next scale gate should use unseen papers, SI, scans, and formats outside this corpus, and should score complete reaction records.

At the pilot's one checked region per PDF and 1.3 requests per PDF, 10,000 PDFs would require about 13,000 requests. The model stage alone would take about 72 hours at 3 completed requests per minute, 36 hours at 6, or 18 hours at 12. These are throughput scenarios. Whole-paper extraction can require multiple regions per PDF, and the proxy must sustain the chosen rate through retries. Measure successful calls per minute, calls per paper, failure rate and review minutes on a representative 100-PDF sample to put an elapsed-time range on the full job.

## Reproducibility

- Input list and hashes, annotated regions, checked yields and graph references, source transcription changes.
- Paired row-level scores, aggregate and per-paper metrics, detector geometry audit, bound-value audit, OCR gate replay, targeted structure routing.
- Yield-first outputs, focused structure-aware outputs, selective structure retry outputs, all-page outputs. Unscored rows in these exports are candidates.
- Run scripts and model request receipts are in this directory. The ChemEagle checkout was pinned at b72eee5daf1ea9115da0c0c936cd09ea20a97416; the local and HPC main.py and main_pdf.py hashes agreed. All hosted model calls used the existing CLI Proxy aliases. The pilot used the existing account and services.
