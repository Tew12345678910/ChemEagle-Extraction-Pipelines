# ChemEagle article and SI benchmark

The research route processed ten full article–SI pairs. Both arms used Sol 6.2 for figures. The split arm used Terra 6.1 for text, including the SI yield fallback. Both arms used the same hash-verified layouts. The cohort contains 311 supplement pages. It includes the original ACS article with its 47-page publisher supplement.

| Measure | Sol throughout | Sol figures, Terra text |
|---|---:|---:|
| Median extraction time per paper | 3m 53s | 2m 57s |
| Median combined text-stage time per paper | 1m 18s | 0m 34s |
| Exact SI yield with matching identity and physical page | 48/66 | 45/66 |
| Exact SI yields after offline normalization replay | 48/66 | 48/66 |
| Selected SI details with verified source spans | 9/11 | 9/11 |
| Negative controls passed | 4/4 | 4/4 |

The split arm was faster on 10/10 papers. The paired median wall-time reduction was 17.3%. Arms ran consecutively per paper with balanced first-arm order and up to three papers active.

## Per-paper results

| DOI | Article + SI pages | Sol time | Split time | Sol SI yields | Split SI yields |
|---|---:|---:|---:|---:|---:|
| 10.1021/ol0707620 | 3 + 47 | 4m 02s | 2m 57s | 4/4 | 4/4 |
| 10.1039/d5ra07245j | 10 + 25 | 3m 00s | 2m 42s | — | — |
| 10.1039/d5ra09500j | 8 + 59 | 4m 22s | 3m 05s | 24/24 | 24/24 |
| 10.1039/d5ra08010j | 14 + 21 | 4m 02s | 2m 53s | 0/11 | 0/11 |
| 10.1039/d5ra05436b | 4 + 31 | 3m 24s | 2m 57s | 7/7 | 7/7 |
| 10.1039/d6ra01853j | 5 + 40 | 7m 01s | 6m 24s | 6/6 | 6/6 |
| 10.3762/bjoc.13.3 | 7 + 16 | 3m 43s | 2m 41s | 3/3 | 3/3 |
| 10.3762/bjoc.13.26 | 8 + 36 | 3m 14s | 3m 03s | 0/6 | 0/6 |
| 10.1039/d4ra09026h | 12 + 9 | 2m 39s | 2m 13s | — | — |
| 10.1039/d3ra07750k | 15 + 27 | 6m 44s | 5m 28s | 4/5 | 1/5 |

## Additional speed tests

- Verified spectra screening on the original article reduced figure calls from 43 to 5. Extraction took 3m 04s, compared with 2m 57s for the full split run. The screened run matched 4/4 checked SI yields and passed 1/1 negative controls. The gate used a manual page-range audit tied to the supplement SHA-256. Automatic screening needs validation on scans.
- Splitting the dense table into two row bands while screening the same spectra took 2m 29s. The full split-model run took 2m 57s. The row bands retained the complete table header, reaction scheme, and footnotes. All 17 table claims matched.
- Reopening the ten hash-verified layout bundles took 0.09s in total. Rebuilding those bundles on the local detector took 10m 10s. Cache layouts by PDF hashes and detector settings for repeat runs.

The yield audit samples eight supplements. Two supplements with no reported product yields provide negative controls. The score checks compound identity or explicitly linked table entry, SI page, and numeric value. A conflicting value makes the target fail. The independent replay accepts a single explicit percentage with a mass in a verified SI text field. It preserves source references and runs without model requests. The benchmark uses selected source checks and leaves global precision, complete SI recall, measurement method accuracy, and exact structure accuracy unmeasured.

Detailed scores, reference targets, and timing receipts are in the results folder. The source file hashes and provenance are in cohort.json.
