# Small original-versus-improved comparison

The batch was stopped when the user requested only a few tests. No further model calls were made after that request. Before the stop, 11 page pairs covering 143 reference rows had already reached either a saved result or a saved failure for both versions. Other pages have incomplete stage checkpoints; all saved data is retained.

The summary below uses only the first three pages in the frozen `cases.json`, covering 49 reference rows from two papers. This selection uses existing responses and makes zero new model calls. It is a development sample, not a held-out evaluation.

| Measure | Original | Improved |
| --- | ---: | ---: |
| Selected pages | 3 | 3 |
| Valid final JSON results | 3 | 1 |
| Malformed JSON failures | 0 | 2 |
| Nonempty final reaction results | 3 | 0 |
| Reference rows with every required exact input graph | 0/49 | 0/49 |
| Reference outcomes matched at a unique source entry | 49/49 | 0/49 |

The sole valid improved response returned an empty reaction list. Its other two selected pages failed JSON parsing. Failures are counted as missing delivery, with raw responses preserved and no JSON repairs applied. The original matched the 22 point-ee and 27 er reference outcomes using heuristic source-entry association. Those associations still require source review. Neither version supplied the complete required substrate(s) and catalyst graphs, even when availability anywhere on the page was allowed.

## Page-level results

| Case | Reference rows | Original | Improved |
| --- | ---: | --- | --- |
| 8d476423856418bc-p5 | 22 | Valid, nonempty | Malformed screening JSON |
| c354e168b08d111c-p3 | 13 | Valid, nonempty | Malformed validation JSON |
| c354e168b08d111c-p4 | 14 | Valid, nonempty | Valid final JSON with no reactions |

## Method and limits

- Original source: `df18625f59f177c90091252508a38f8d0a5ce24c`; improved source: `65162f9`.
- Both cloud extraction versions used the existing local CLI Proxy API and its `gpt-6-luna` model alias. API calls ran on the Mac because the proxy listens on loopback. HPC access and packet preflight succeeded; the selected saved results were scored locally with RDKit. No HPC model run is included in these scores.
- Each version used its pinned screening, extraction, validation and grounding behavior, its own context selection, and the same current-page image inputs. The improved version also received its selected reference images.
- The initial non-streaming request exceeded the production Worker's 180-second deadline. The comparison then used streaming with a 600-second socket inactivity timeout for both versions. These results do not establish success under the production deadline.
- Input-graph scoring uses canonical exact SMILES; wildcard graphs are excluded. Complete measured-product graph truth is unavailable in the reference set, so product graph accuracy was not measured. This comparison does not separately establish condition-linking accuracy.
- Separate diagnostic controls recovered two simple known molecules and the paper's 2-methoxyfuran reagent. Those controls are excluded from the pipeline scores. They show that focused transcription can work, while the multi-row pipeline still leaves the input-graph gap unresolved.

The implementation adds explicit chemical roles, structure status, provenance and export support, but this sample does not demonstrate improved extraction accuracy. It exposes JSON reliability and empty validation output as issues to address before claiming the gap is fixed.

## Saved evidence

- `sample-three-pages/selection.json`: frozen three-page selection.
- `sample-three-pages/input_graph_metrics.json`: selected-sample scores.
- `sample-three-pages/`: final results, failures and raw responses.
- `results-cli-proxy/`: all retained batch checkpoints, including the larger stopped run.
- `revisions.json`: pinned code revisions.
