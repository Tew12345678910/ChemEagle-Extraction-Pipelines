# PR 16 paired extraction results

Both versions matched all 36 published yield and selectivity pairs across two Table 1 crops. The PR emitted one experiment record for each reference row. Upstream emitted the same 36 experiments plus one extra template record per crop. The pilot supports the PR's row-accounting behavior on these inputs. It leaves complete molecular identity unverified and exposes unresolved R-group expansion.

| Table 1 crop | Upstream outcome pairs | PR outcome pairs | Extra export records, upstream → PR | Reported tokens, upstream → PR |
| --- | ---: | ---: | ---: | ---: |
| Nazarov cyclization | 20/20 | 20/20 | 1 → 0 | 60,579 → 73,602 |
| Asymmetric addition to allenamides | 16/16 | 16/16 | 1 → 0 | 53,637 → 60,476 |
| Total | 36/36 | 36/36 | 2 → 0 | 114,216 → 134,078 |

The allenamide PR returned partial product templates for 16/16 rows and exact product SMILES for 0/16. The `before_assembly` checkpoint already contains the same R-group wildcard template in each product. The graph validator correctly retained those values as `partial_smiles` and cleared the exact field. The upstream output supplied product SMILES in 16/16 rows, with chemical identity still unverified. The upstream catalyst assignments also carry disconnected iodine fragments across all 16 rows, although the corresponding printed catalyst drawings contain no iodine. The PR left those catalyst graphs unresolved. Both versions supplied product SMILES for all 20 Nazarov rows. [Nazarov source](https://doi.org/10.1039/c7sc03183a) · [Allenamide source](https://doi.org/10.1039/c5sc04202j)

The 36 row-level yield and selectivity pairs were frozen before reading the model exports. The scorer uses the table-entry label or unique table-specialist provenance for linkage. The two jobs for a paper received identical crops with the same trained vision checkpoints, local model assets and cloud model alias. They received no reference values or supplement context. This is one paired trial per paper with `gpt-6-luna`. The underlying provider snapshot, run-to-run variation, whole-paper recall and stereo-aware molecular accuracy remain unmeasured.

All four HPC4 cells completed in array `2354340`. The successful runs used 33 model requests and 1,367 allocated A30 GPU-seconds. The PR used 17.4% more reported tokens across the two inputs. The earlier array `2353789` failed in all four cells during model initialization because the local BioBERT asset was missing and made zero model requests. The retry linked the same cached BioBERT directory into both source trees. Provider and compute dollar cost is unknown.

Prioritize a row-level R-group graph answer key, then evaluate substrate, product and catalyst identities and stereochemistry alongside the measured outcomes. Use complete papers and supplements from held-out publication families to test cross-page retrieval. The [machine-readable results](pr16-paired-pilot/results-2026-11-23.json) include row scores, request receipts, output hashes and scheduler accounting.
