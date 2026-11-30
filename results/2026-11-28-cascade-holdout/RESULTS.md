# Held-out PDF extraction benchmark

**Decision: Keep the tuned cascade opt-in.** Both systems missed 12 of 13 supplemental yields and all seven yields in a table that the shared caption rule skipped. The tuned system also fell short of the frozen exact-connectivity threshold and used slightly more input tokens.

## Paired results

Three publication families, six original PDFs and 279 pages. Neither the papers nor PDF hashes overlap the previous cascade development cohort. Both arms used GPT‑6.2 Sol through CLIProxyAPI, the same source files and HPC4 detection geometry, four crop workers, and disabled auxiliary network lookup. The optimized control used sequential document text extraction and rebuilt crops from cached detections. The tuned cascade reused the prepared GPU bundle, added table bindings, and used four text workers. Each arm processed each full article and supplement.

| Metric | Optimized Sol | Tuned cascade Sol |
|---|---:|---:|
| Sum of extraction wall times | 20m 50s | 10m 54s |
| Model calls | 290 | 290 |
| Input tokens | 709,536 | 712,127 |
| Output tokens | 78,498 | 78,987 |
| Exact article yields, source linked | 36/43 | 36/43 |
| Exact supporting-info yields, source linked | 1/13 | 1/13 |
| Exact checked product connectivity | 11/21 | 14/21 |
| Figure extraction errors | 0 | 0 |

Extraction time fell by 47.7%. Document text fell from 12m 02s to 3m 39s and local parsing from 1m 59s to less than a second. The figure stage took 6m 35s and 6m 56s, respectively. No crop triggered the new native-text axis rule in these three pairs, so request volume did not fall. The extraction timings start from prepared geometry and exclude the shared GPU layout pass and SSH transfer. HPC4 preparation totaled 4m 51s in the stage profiles. Transferring the three full bundles took about 4m 42s across transfers. Layout and transfers overlapped with each other and with portions of extraction.

## Accuracy against published reference data

| Paper | Article yields, optimized / tuned | SI yields, optimized / tuned | Connectivity, optimized / tuned |
|---|---:|---:|---:|
| D5RA08635C | 8/8 / 8/8 | — | 8/8 / 8/8 |
| D5RA07454A | 22/22 / 22/22 | 1/13 / 1/13 | 3/13 / 6/13 |
| D6RA01559J | 6/13 / 6/13 | — | — |

The annotation set was frozen before model extraction. Published measurements establish the reference for the selected tables and SI claims. Product connectivity was scored without stereochemistry. Accuracy outside the selected regions was not measured.

- On D5RA07454A, all 13 annotated yields appear in readable native PDF text beside compound labels. The local SI parser expects a mass followed by a parenthesized yield. Its evidence output had zero rows for this publication. The model text reconciliation also discards proposals for paragraphs without a printed reactant, even when the product yield itself is explicit.
- On D6RA01559J, both arms detected Table 2 on physical page 5. The shared caption rule tagged it as a spectrum because its caption refers to NMR integration, even though the detected crop contains a yield column. Both skipped that region, accounting for seven article misses.
- Zero figure errors indicates the eligible crop calls parsed. The intentionally skipped Table 2 registered as a skip.

Reference scope and source PDFs · Frozen criteria and hashes · Scores · Per-claim results · SI audit · Table routing audit
