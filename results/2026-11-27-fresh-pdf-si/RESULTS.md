# ChemEagle fresh PDF benchmark

Three source-hashed article/SI families covered 137 physical pages. Accuracy covers 125 annotated article yield outcomes, 44 source-linked product connectivity checks and 24 annotated SI yields. Outputs use the same paired detector geometry. All four configurations processed the complete PDFs.

| Measured route | Summed wall time | Input tokens | Output tokens | Calls | Article yields | Product connectivity | SI yields |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original hybrid and Sol | 115m 38s | 1,849,913 | 148,090 | 464 | 58/125 | 0/44 | 0/24 |
| Targeted Sol | 50m 38s | 325,355 | 98,910 | 188 | 125/125 | 44/44 | 0/24 |
| Targeted GPT-6 Luna | 31m 48s | 327,019 | 79,035 | 188 | 118/125 | 21/44 | 0/24 |
| Targeted GPT-5.6 Luna | 36m 24s | 325,606 | 97,464 | 188 | 98/125 | 21/44 | 0/24 |

Targeted Sol reduced observed wall time by 56.2% and input tokens by 82.4% against the original. GPT-6 Luna ran 37.2% faster than targeted Sol. Sol retained the highest checked connectivity score and is the selected model for the optimized structure-aware route.

Wall time sums the three observed CLI profiles with shared detector geometry. Individual runs overlapped and proxy load varied. Layout audit records measured layout work separately, including the first detector checkpoint download. Accuracy uses geometry, explicit product and ratio bindings, explicit combined yields, and sparse row-ID links audited against printed non-yield evidence. The original workflow recorded three figure errors. Raw-response sensitivity records what two parser failures contained before reconciliation. The checked connectivity score requires correct output and a source-linked reference row. Stereochemistry and recall outside the annotations remain unmeasured.

## Selected implementation

Use `--figure-route optimized --model gpt-6.2-sol` on an endpoint that serves Sol. This combines targeted crop extraction, printed caption linking, native SI spectrum screening and independent source evidence for reported SI yields. The primary comparison above keeps candidate prompts and route settings frozen. Local evidence appears in `reported_si_yields` with source page, product labels and the printed quote.

The screened Sol ablation on the first family kept 34/34 yields and 23/23 checked connectivities. It used 38,134 input tokens over 22 calls, down from 112,726 over 66. The crop stage fell from 517 to 370 seconds. Total observed wall time increased from 746 to 1,113 seconds while the text pass rose from 206 to 724 seconds under different concurrent load.

The local SI parser recovered 24/24 annotated yields in 22.4 seconds and reported two additional statements outside the annotation set. The offline CLI validation recovered the three annotated xyloside table names and 24/24 SI yields. The combined live Sol run on the xyloside article and its 59-page SI recovered 33/33 annotated article yields and 24/24 SI yields, with 0 figure errors. It took 16m 07s with shared detections and used 166,235 input and 35,944 output tokens over 97 calls. The run matched the frozen Sol article score and added SI outcomes with source quotes. Live validation · Verified receipts.

Evidence: cohort, gold rows, [paired scores](paired-summary.json), per-run metrics, row-level results, SI replay, offline CLI validation.
