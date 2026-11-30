# Matched audited-page comparison

Every arm used GPT-6.2 Sol through CLIProxyAPI on the same six source pages and five shared, source-selected detection boxes. Each PDF route ran through its regular document extraction entry point. Upstream is commit 479e812. The historical tuned rows reconstruct the saved workflow settings on the current wrapper, with the listed fixes disabled for comparison. Wall time includes launch and any local crop recreation. Shared detection and PDF splitting are excluded. Two family runs could overlap, so the measurements include shared endpoint contention. An unnamed output crop can be mapped to its pinned source box. This does not repair any chemistry records or entry numbers.

A pair is done when its output can be scored. Counts and times on incomplete rows cover only finished pairs. See scores.json for per-family timing, missing provider usage, and failure receipts.

| Workflow | Pairs done | Wall time | Calls | Input tokens | Output tokens | Full records | Article | SI | Outcomes | Connectivity | Stereo | Extra claims | Figure failures |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| upstream-479e812 | 2/2 | 953.6s | 46 | 169,501 | 35,044 | 0/28 | 0/21 | 0/7 | 0/50 | 0/28 | 0/16 | 32 | 0 |
| targeted | 2/2 | 536.2s | 7 | 12,456 | 24,674 | 12/28 | 12/21 | 0/7 | 40/50 | 12/28 | 12/16 | 9 | 0 |
| optimized-serial | 2/2 | 534.1s | 7 | 12,572 | 24,660 | 12/28 | 12/21 | 0/7 | 40/50 | 12/28 | 12/16 | 9 | 0 |
| optimized-parallel | 2/2 | 330.3s | 7 | 12,566 | 23,548 | 8/28 | 8/21 | 0/7 | 40/50 | 11/28 | 8/16 | 9 | 0 |
| initial-cascade | 2/2 | 357.0s | 7 | 12,572 | 24,232 | 12/28 | 12/21 | 0/7 | 40/50 | 12/28 | 12/16 | 9 | 0 |
| tuned-cascade | 2/2 | 359.0s | 7 | 13,021 | 24,643 | 10/28 | 10/21 | 0/7 | 34/50 | 11/28 | 11/16 | 15 | 0 |
| inline-and-nmr-fixed | 2/2 | 372.4s | 7 | 13,027 | 25,227 | 12/28 | 12/21 | 0/7 | 34/50 | 12/28 | 12/16 | 15 | 0 |
| label-fixed | 2/2 | 358.8s | 7 | 13,227 | 23,903 | 11/28 | 11/21 | 0/7 | 34/50 | 12/28 | 12/16 | 15 | 0 |
| release | 2/2 | 310.5s | 7 | 13,288 | 20,143 | 27/28 | 21/21 | 6/7 | 49/50 | 27/28 | 15/16 | 0 | 0 |
| release after the 99% fix | 2/2 | 286.5s | 7 | 13,288 | 19,710 | 27/28 | 21/21 | 6/7 | 50/50 | 27/28 | 15/16 | 0 | 0 |

The patched candidate uses extraction-profile wall time and the same source-box geometry. The repaired SI observation supplies the yield and its basis, while the complete SI reaction record still lacks structures and conditions.

Original ChemEagle returned 27 figure-linked records, with yields in 25. None included the required printed entry field. The scores count exact, source-linked records and outcomes. The missing entry field explains why upstream records do not match under that metric.

Patched candidate audit · Exact 99% regression evidence · [Separate fresh full-PDF cohort](RESULTS.md)
