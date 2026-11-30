# ChemEagle fresh full-PDF release benchmark

Two previously unused published article and SI pairs, four complete PDFs totaling 67 pages. The frozen reference includes every row in two selected tables, three SI prose outcomes, and checks for false reaction records on the spectral-only SI pages. The coverage is scoped to these records, so the exact-record score measures agreement with the annotated fields.

Every arm uses GPT-6.2 Sol through CLIProxyAPI. Original ChemEagle is upstream commit `479e812`. Historical tuned arms reconstruct the documented settings and remove more recent parser and prompt changes. All arms use the same detector geometry. Tuned arms other than the current release rebuild crops locally from that geometry. Paired wall time sums the two workflow runs and excludes shared GPU preparation and SSH transfer. Overlapping runs can contend for the same proxy and upstream compute.

| Workflow | Pairs scored | Inference wall time | Calls | Input tokens | Output tokens | Matched records | Article | SI | Outcomes | Connectivity | Stereochemistry | Extra claims | Figure failures |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| upstream-479e812 | 2/2 | 2553.7s | 209 | 753,807 | 87,433 | 0/25 | 0/22 | 0/3 | 0/25 | 0/23 | 0/15 | 22 | 2 |
| targeted | 2/2 | 1345.3s | 87 | 180,842 | 55,512 | 8/25 | 8/22 | 0/3 | 22/25 | 22/23 | 14/15 | 0 | 0 |
| optimized-serial | 2/2 | 1362.9s | 87 | 182,344 | 54,017 | 8/25 | 8/22 | 0/3 | 22/25 | 22/23 | 14/15 | 0 | 0 |
| optimized-parallel | 2/2 | 655.5s | 87 | 180,062 | 52,844 | 8/25 | 8/22 | 0/3 | 22/25 | 22/23 | 14/15 | 0 | 0 |
| initial-cascade | 2/2 | 647.6s | 79 | 141,725 | 54,632 | 8/25 | 8/22 | 0/3 | 22/25 | 22/23 | 14/15 | 0 | 0 |
| tuned-cascade | 2/2 | 421.1s | 79 | 142,320 | 53,937 | 8/25 | 8/22 | 0/3 | 22/25 | 22/23 | 14/15 | 0 | 0 |
| inline-and-nmr-fixed | 2/2 | 427.3s | 79 | 143,010 | 54,617 | 8/25 | 8/22 | 0/3 | 22/25 | 22/23 | 14/15 | 0 | 0 |
| label-fixed | 2/2 | 437.9s | 79 | 142,170 | 53,818 | 22/25 | 22/22 | 0/3 | 22/25 | 22/23 | 14/15 | 0 | 0 |
| release | 2/2 | 386.6s | 79 | 142,847 | 52,666 | 22/25 | 22/22 | 0/3 | 22/25 | 22/23 | 14/15 | 0 | 0 |

## Shared layout

| Source pair | HPC4 layout | Transfer |
|---|---:|---:|
| pmc5238572 | 52.5s | 119.7s |
| pmc5331298 | 28.1s | 179.4s |

Upstream emitted 54 figure-linked records across the two full runs. None supplied the printed entry field used by the strict source-linked scorer. Raw yield values were present. Upstream also reported two figure errors.

## Checklist

| Check | Evidence |
|---|---|
| Repository regressions | 46 tests passed |
| The previously missed nominal yield | Compound 8, 99% isolated, with page, quote and purification evidence. See REGRESSION-99.json. |
| Reference and source identity | Frozen PDF hashes for both pairs; tracked audit correction for printed salts and punctuation |
| Fresh full records | See paired exact-record and field counts above. |
| Spectrum-only pages | 10 labeled SI pages audited for false reaction records |
| Image-only scan | The separate two-page raster stress case preserves the frozen source crosswalk. |
| 100-PDF ingestion and import | Conditional on the release gate |

## Gate

The candidate failed the exact-record gate. The 100-document batch and database import are held.

The native holdout omitted three source-linked outcomes on physical SI page 4. Sol proposed **3b, 30% isolated** and **3c, 70% isolated**, but the text validator discarded them when a reactant or product label was outside the cited paragraph. **5b, 37% by NMR under conditions C** was absent from the exported outcomes. [Published SI parent paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC5238572/)

The separate raster stress case matched 14/17 full records. The table was detected and all 14 rows matched. No crop was proposed on the SI prose page, so its three outcomes were absent. Raster audit

Frozen input hashes and scope · Source reference rows · Field audit · Per-paper and stage metrics · [Prior six-page matched comparison](MATCHED-PANEL.md)
