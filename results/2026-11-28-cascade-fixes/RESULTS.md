# ChemEagle extraction fixes

**Decision: Hold the 100-paper batch and database import.** The two requested fixes pass their regression cases. The fresh benchmark matched every checked yield and connectivity after a source row identifier audit. A full-record check found incorrect product labels on 13 rows of one table.

## Original failures

| Source case | Before | After |
|---|---:|---:|
| Inline SI yield observations in D5RA07454A | 0/13 from the native parser | 13/13 |
| Article Table 2 in D6RA01559J | 0/7 when skipped | 7/7 from Sol after the routing fix |

The inline parser ties the printed product label to its measured yield, including adjacent-line wraps and an optional reported mass. It emits a source quote separately from reaction records. The routing change recognizes a printed outcome column and protects the table from an NMR-based skip. Layout bundle version 2 ensures extraction picks up the revised SI evidence.

## Fresh PDFs

Three article and supporting-info pairs, six complete PDFs, 183 pages. The published references were frozen before model calls. HPC4 prepared the layout, and GPT‑6.2 Sol through CLIProxyAPI ran the tuned cascade with four crop workers and four text workers.

| Publication | Exact article yields | Exact SI yields | Exact checked product connectivity |
|---|---:|---:|---:|
| D4RA09026H | 13/13 | — | 13/13 |
| D3RA07750K | 25/25 | — | 25/25 |
| D5RA03553H | 21/21 | 8/8 | — |
| **Total** | **59/59** | **8/8** | **38/38** |

The unadjusted geometry-linked score was 50/59 article yields because the extracted IDs preserved nine superscript footnote markers. The audited score maps them to the printed row numbers using the source footnotes, independently of the extracted yields and structures. The reference claims were unchanged. Connectivity excludes stereochemistry.

Extraction after prepared layout took 21m 55s across the three pairs, with 154 measured model calls, 291,627 input tokens, 179,463 output tokens, and zero figure errors. The HPC4 layout profiles totaled 1m 56s, separately from extraction and file transfer.

**Remaining accuracy failure.** The 13 D4RA09026H Table 4 records used the yield column header as a product label. The extraction got the measured yield and molecular graph right in each row. The PDF depicts the compound without that label. This error would travel with the extracted records into the database.

Published reference scope and hashes · Per-claim results · Original SI regression · Original table regression · Product-label audit
