# Full-PDF regression comparison

The same two article and SI pairs total 67 pages. All arms used GPT-6.2 Sol through CLIProxyAPI. This comparison applies the corrected exact SI label matching to every arm and keeps the existing source references. Time is the sum of each extraction profile, excluding shared GPU layout preparation and transfer. The original and earlier arms may include local crop recreation. These are regression measurements.

| Workflow | Time | Calls | Input tokens | Output tokens | Missing usage | Full records | Article | SI | Extra claims | Figure errors |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Original ChemEagle (479e812) | 2548.0s | 209 | 753,807 | 87,433 | 0 | 0/25 | 0/22 | 0/3 | 22 | 2 |
| targeted | 1341.5s | 87 | 180,842 | 55,512 | 0 | 8/25 | 8/22 | 0/3 | 0 | 0 |
| optimized-serial | 1358.4s | 87 | 182,344 | 54,017 | 0 | 8/25 | 8/22 | 0/3 | 0 | 0 |
| optimized-parallel | 649.9s | 87 | 180,062 | 52,844 | 0 | 8/25 | 8/22 | 0/3 | 0 | 0 |
| initial-cascade | 643.4s | 79 | 141,725 | 54,632 | 0 | 8/25 | 8/22 | 0/3 | 0 | 0 |
| tuned-cascade | 414.4s | 79 | 142,320 | 53,937 | 0 | 8/25 | 8/22 | 0/3 | 0 | 0 |
| inline-and-nmr-fixed | 418.6s | 79 | 143,010 | 54,617 | 0 | 8/25 | 8/22 | 0/3 | 0 | 0 |
| label-fixed | 433.4s | 79 | 142,170 | 53,818 | 0 | 22/25 | 22/22 | 0/3 | 0 | 0 |
| release | 383.3s | 79 | 142,847 | 52,666 | 0 | 22/25 | 22/22 | 0/3 | 0 | 0 |
| cross-referenced SI before table fix | 371.6s | 79 | 143,259 | 53,704 | 0 | 10/25 | 8/22 | 2/3 | 0 | 0 |
| shared table reactants and SI context | 389.1s | 79 | 144,378 | 55,397 | 0 | 25/25 | 22/22 | 3/3 | 0 | 0 |

The original route omitted the printed entry identifier in the audited tables. The strict record score requires that identifier, so the original score does not measure standalone yield transcription. Relating a yield to its source row is part of the release criterion.

The fresh holdout uses two different paper pairs. Its reference rows were frozen before extraction.
