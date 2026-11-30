# ChemEagle SI extraction repair benchmark

Ten matched full article–SI pairs used Sol 6.2 for figures and Terra 6.1 for text. The repair used the same hash-verified PDFs and layout crops as the previous benchmark. Timings include extraction from a cached layout and come from separate runs, with up to three papers active.

| Measure | Previous | Repaired |
|---|---:|---:|
| Exact SI yields under the original scoring | 45/66 | 65/66 |
| Exact SI yields after original normalization replay or source-aware A2 check | 48/66 | 66/66 |
| Median Sol figure-stage time | 2m 18s | 2m 33s |
| Hosted SI fallback calls across ten papers | 5 | 5 |
| Median extraction time | 2m 57s | 3m 15s |
| Median text-stage time | 0m 34s | 0m 35s |

The repaired run passed 4/4 negative controls and 9/11 selected other SI detail checks. The paired median wall-time change was +7.7%. The offline replay measured 6.5 ms of added local SI parsing across all ten papers after PDF text was loaded.

## A2 yield evidence

The independent scheme and procedure check passed: True.
- 56% in the scheme on SI page 4, figure si_p4_2.
- 79% in the procedure on SI page 4, text line 19.

## Per-paper extraction

| DOI | Previous | Repaired | Repaired exact SI yields |
|---|---:|---:|---:|
| 10.1021/ol0707620 | 2m 57s | 3m 15s | 4/4 |
| 10.1039/d5ra07245j | 2m 42s | 2m 30s | — |
| 10.1039/d5ra09500j | 3m 05s | 3m 15s | 24/24 |
| 10.1039/d5ra08010j | 2m 53s | 6m 28s | 11/11 |
| 10.1039/d5ra05436b | 2m 57s | 3m 05s | 7/7 |
| 10.1039/d6ra01853j | 6m 24s | 6m 07s | 6/6 |
| 10.3762/bjoc.13.3 | 2m 41s | 3m 05s | 3/3 |
| 10.3762/bjoc.13.26 | 3m 03s | 6m 44s | 6/6 |
| 10.1039/d4ra09026h | 2m 13s | 2m 07s | — |
| 10.1039/d3ra07750k | 5m 28s | 8m 08s | 5/5 |

The score is limited to the original selected SI targets. The A2 source-aware check accepts the procedure yield only when the scheme yield also survives as a separately sourced observation. The original score treats both values on one page as a conflict.
