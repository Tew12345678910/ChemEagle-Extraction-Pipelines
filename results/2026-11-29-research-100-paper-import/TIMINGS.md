# ChemEagle research batch timing

Verified 100 PDFs, 836 pages and 5,931 dataset rows.
ChemEagle now contains 200 corpus PDFs for this owner.
Elapsed wall time after HPC launch through verified publication was 1h 2m 32s.

| Stage | Timing |
|---|---:|
| Source selection and local PDF verification | 2s |
| PDF transfer to HPC4, elapsed window | 4m 40s |
| Slurm queue, median across jobs | 1s |
| HPC4 GPU jobs, elapsed window | 5m 25s |
| HPC4 GPU jobs, summed across jobs | 13m 8s |
| Layout return transfer, summed across shards | 8m 1s |
| Sol extraction including retries, elapsed window | 56m 24s |
| Sol extraction per paper, median successful run | 4m 5s |
| Sol extraction per paper, p95 successful run | 6m 49s |
| R2 source PDF uploads and checksum readback | 2m 42s |
| R2 publication phase and checksum readback | 1m 22s |
| Dataset database commits | 30s |
| Dataset database readback | 3s |

GPU work, transfers, and extraction overlapped. The stage durations cannot be added to calculate wall time.
1,256 provider calls recorded 2,636,291 input and 2,915,893 output tokens. 0 calls lacked one or both token counts.

| Research candidate field | Count |
|---|---:|
| characterization | 1,399 |
| quantities | 2,982 |
| workup | 834 |

Research candidates are paragraph-linked. The authenticated dataset view presents reaction rows. The private R2 research objects contain the supplemental candidates and their source text.

See `timings.json`, `transfers/`, `profiles/`, and `publication/` for underlying receipts.
