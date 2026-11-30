# ChemEAGLE small-sample visual review — 2 October 2026

Completed eight figures / 93 labelled reactions. Reviewing every optimized draft with GPT-5.6 Sol high reasoning increased F1 from **74.19% to 87.10%** (69 to 81 matches). No figure lost matches. All eight reviews succeeded, preserved row identities/counts, and produced zero invalid SMILES. Production was not changed.

## Why the cloud route trails the GitHub hybrid

1. The [current upstream code](https://github.com/CYF2000127/ChemEagle/tree/6fea3e1f1fcb54803471522b3327c6ef15a88063) builds detector/recognizer molecular graphs, applies constrained model edit plans deterministically, expands substitutions and repairs structures. Direct cloud image-to-SMILES extraction lacks that graph scaffolding. This is an architectural explanation, not an isolated causal benchmark. GitHub has no published Release object; latest main is 6fea3e1 (21 September).
2. The deployed-style cloud prompt permits null SMILES and unresolved R groups. The saved full run has 136 invalid/missing entries. Its same-model validation pass is not a syntax or graph-validity gate.
3. The optimized syntax gate misses valid but wrong molecular graphs. All eight selected drafts passed its checks, despite 24 unmatched reactions. In acs.joc.3c00534, a wrong ring connectivity repeated over nine products; enlarged visual review corrected all nine. In acs.joc.3c00690, review recovered three more matches.
4. The latest upstream scorer uses exact reactant/product multiset matching (with role reconciliation), rather than our historical 0.5 overlap rule. Rescoring the same saved 73 images / 893 reactions gives **67.34% cloud** and **81.76% optimized**. Yufan’s email reports 90.0%, but his predictions and exact email-run scoring configuration are still unavailable here. Do not claim a directly verified ranking against that email.

## Fixed eight-figure comparison

| Configuration | Exact/current upstream F1 | Matches | Invalid SMILES |
|---|---:|---:|---:|
| Saved current all-cloud | 45.16% | 42/93 | 35 |
| Saved optimized pipeline | 74.19% | 69/93 | 0 |
| Optimized draft + new visual review | 87.10% | 81/93 | 0 |

The 0.5 overlap and exact scores coincide on this sample. These are sample scores, not new full-73 results.

## Cost and design

- Eight new inference calls; account balance decreased by HK$10.19. Other concurrent account activity cannot be excluded.
- Incremental review time: 85.5 seconds per image. Saved optimized time: 39.3 seconds; sequential combined estimate: 124.7 seconds.
- Incremental reference token cost: USD 0.637; saved optimized USD 0.223; combined USD 0.860 for eight images. Reference estimates differ from HKUST billing.
- Seed 20261002, uniform random eight successful figures, excluding the earlier 12-image development set. Selected before new inference/scoring. These figures were already in earlier full evaluation, so this is not an untouched external test set.
- Saved drafts reused to isolate the effect of review. Ground truth was used only after inference for scoring and diagnosis. Review receives candidate JSON, validation flags, full figure and three overlapping crops.
- All model inference is remote. RDKit runs on CPU for safeguards/scoring. This experiment is not an implementation inside the pure Cloudflare Worker.
- Default selective behavior is preserved. Explicit force=True enables this experimental review for otherwise syntax-valid drafts; row-count, row-identity, invalid-structure and duplicate safeguards remain active.

## Remaining failure: possible GT annotation problem

For ajoc.202300468 example 1.png, the official result remains 3/15. Ten GT product molecules contain neutral radical carbons. Inspection of the source figure suggests those sites are ordinary saturated substituents, including terminal methyl and benzylic methylene groups.

A separate sensitivity calculation adds the missing hydrogen count to those radical carbon sites. It changes matches from 3/15 to 12/15, without changing predictions. This is a hypothetical annotation correction, not an official result. GT4 and all official scores remain unchanged. Three mismatches still remain under that hypothetical normalization; annotation review and extraction errors must be resolved separately.

## Per-figure results

| Figure | Optimized matches | Reviewed matches | GT reactions |
|---|---:|---:|---:|
| acs.joc.3c00534 example 1.png | 0 | 9 | 9 |
| acs.joc.3c00690 example 1.png | 17 | 20 | 20 |
| acs.orglett.3c01437 example 1.png | 16 | 16 | 16 |
| ajoc.202200438 example 1.png | 12 | 12 | 12 |
| ajoc.202200550 example 2.png | 8 | 8 | 8 |
| ajoc.202300468 example 1.png | 3 | 3 | 15 |
| ejoc.202300506 example 1.png | 6 | 6 | 6 |
| ejoc202300810 example 2.png | 7 | 7 | 7 |

## Recommendation and validation

Keep this as an experimental accuracy mode. Visual review catches real graph errors missed by syntax checks, but the added latency and cost mean it should not silently replace the economical default. Next evaluate a larger fixed sample with the current upstream scorer, after adjudicating suspicious GT rows; develop any selective visual-risk gate on a separate development set.

All 12 local unit tests passed, including forced-review fallback when an otherwise clean draft would gain an invalid graph. The new runners compile. No full rerun, deployment, push, or production model switch was performed.

Artifacts: benchmark-runs/visual-review-probe-2026-10-02/{manifest,aggregate,summary,upstream_scores,radical_sensitivity}.json. Runners: benchmarks/probe_visual_review.py, benchmarks/rescore_latest_upstream.py and benchmarks/probe_radical_sensitivity.py.
