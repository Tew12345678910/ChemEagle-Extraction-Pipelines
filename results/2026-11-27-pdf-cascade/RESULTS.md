# ChemEagle PDF cascade

The workflow runs native PDF text and VisualHeist layout on a GPU worker, then passes a portable layout bundle to the CLIProxyAPI host for Sol extraction. Native text provides separately sourced SI yields. A conservative crop rule screens SI NMR plots using a printed axis and ticks. Ambiguous crops and crops on pages with reaction or procedure evidence stay eligible. Figure and document-text requests can execute concurrently, with source validation and reconciliation in document order. Optional table guidance preserves product-column identity, shared outcomes and row-specific ratios.

## Same 67-page article and supporting information

| Configuration | Wall time after precomputed layout | Model calls | Input tokens | Output tokens | Article yields | SI yields |
|---|---:|---:|---:|---:|---:|---:|
| Earlier optimized Sol, detections cached, one crop worker | 16m 07s | 97 | 166,235 | 35,944 | 33/33 | 24/24 |
| Matched optimized Sol control, detections cached, four crop workers | 8m 43s | 97 | 166,179 | 36,578 | 32/33 | 24/24 |
| Initial cascade, detections cached, four crop workers | 8m 13s | 46 | 55,528 | 34,194 | 32/33 | 24/24 |
| Tuned cascade, GPU bundle, four crop workers, four text workers, table guidance | 3m 52s | 46 | 56,169 | 35,199 | 33/33 | 24/24 |

With four crop workers in both arms, screening reduced the crop stage from 3m 03s to 2m 25s and removed 51 requests. The text stage stayed near 4m 55s for both. Both arms missed the same shared-yield product binding.

The tuned run's 3m 52s covers the full extraction and reconciliation after GPU preparation. Preparation took 1m 22s in Slurm job 2391477 with no model calls. The two measured stages total 5m 14s of active time, excluding upload, bundle transfer, queue time and handoff. The tuned comparison includes changes to concurrency, routing and the layout handoff. Hosted load varied across runs. The tuned run reported zero figure errors.

The 51 crops routed out by the initial cascade had previously been classified as spectra by Sol and produced zero reactions in the earlier run. The initial scorer incorrectly treated multiple ratios quoted in a table header as competing outcomes even when each row had an explicit structured ratio. The corrected scorer uses the structured entry or condition first and applies the rule to every arm. This leaves one true initial miss, a shared yield whose affected product column labels were absent. Table guidance recovered it in a focused replay and again in the tuned full run. Parallel document text alone took 1m 18s in the four-worker replay versus 4m 55s in the initial run, with the same scores on the annotated rows. Independent model calls can still produce different unannotated records.

This pair's gold data covers source-linked yield values. Molecular connectivity and stereochemistry have no gold check for this pair. The tuned prompt and concurrency combination has one complete article/SI trial.

Initial cascade output · Tuned output · Tuned profile · Tuned score · Skipped crop audit · Table replay · Parallel text replay · GPU layout profile

## Three-pair development check

The initial cascade ran through CLIProxyAPI on all 137 pages. The prior targeted Sol runs used the same detections and annotation rules. Their timings come from earlier proxy sessions. The table-guidance and four-text-worker combination was checked separately on d5ra09500j.

| Configuration | Sum of wall times | Model calls | Input tokens | Annotated article yields | Checked product connectivities | Annotated SI yields |
|---|---:|---:|---:|---:|---:|---:|
| Earlier targeted Sol | 50m 38s | 188 | 325,355 | 125/125 | 44/44 | 0/24 |
| Initial cascade | 21m 13s | 92 | 138,661 | 124/125 | 44/44 | 24/24 |

The SI text parser contributed the gain on the annotated supplement. Only one family had annotated SI outcomes. The crop-axis audit establishes equivalence for the observed skipped regions of that family, and the development check measures the annotated article outcomes of the other two families. It does not establish completeness on new SI formats, scans or stereochemistry.

Three-pair scores · Prior results rescored · Per-reference scores
