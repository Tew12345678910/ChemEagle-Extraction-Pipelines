# ChemEAGLE Extraction: Accuracy, Cost and Processing Time

On a 73-image test set, the cost-optimized version reduced estimated model cost by 32.7% and average processing time by 33.2% compared with the current all-cloud version. It also achieved higher reaction-matching scores in this test. This report presents those measurements alongside the GitHub Hybrid (original) results supplied by Yufan for the same image set. His corrected Gemini result is 90.0% F1; our cost-optimized result is 81.99% local overlap F1. The evaluation rules have not yet been reconciled, so this is a reported-score comparison rather than a verified accuracy ranking.

## Version definitions

**[GitHub Hybrid (original)](https://github.com/CYF2000127/ChemEagle).** The original ChemEAGLE framework combines LLM agents with specialist chemistry and image-recognition tools. The comparison uses the updated Gemini 3.7 Flash configuration and the corrected results in Yufan's 22 September 2026 email, “ChemEagle update.” He evaluated the same 73 images and 893 labelled reactions, excluding the generic template row from each figure on both sides.

Source: [https://github.com/CYF2000127/ChemEagle](https://github.com/CYF2000127/ChemEagle)

**[Current all-cloud version](https://github.com/Tew12345678910/ChemEagle-efficient/tree/main/cloud_worker).** The cloud backend performs Gemini 3.7 Flash extraction followed by a second image-grounded validation pass. Both model calls run through the HKUST API. The test used the existing backend prompts and parser, with full-resolution PNG images and validation enabled. Processing time covers these API calls and their orchestration; it excludes the website and cloud hosting overhead.

Source: [https://github.com/Tew12345678910/ChemEagle-efficient/tree/main/cloud_worker](https://github.com/Tew12345678910/ChemEagle-efficient/tree/main/cloud_worker)

**[Cost-optimized version](https://github.com/Tew12345678910/ChemEagle-efficient).** Gemini 3.7 Flash extracts the reactions in one pass. RDKit checks the output on a CPU host. Images with invalid structures, unresolved placeholders or duplicate rows are sent to GPT-5.6 Sol for an additional review. Only five of 73 images triggered that review, giving 78 model calls. Clean results can be cached. All model inference is remote; the CPU validator has not yet been integrated into the pure Cloudflare Worker.

Source: [https://github.com/Tew12345678910/ChemEagle-efficient](https://github.com/Tew12345678910/ChemEagle-efficient)

## Comparison

All three configurations use **Gemini 3.7 Flash for extraction**. The GitHub Hybrid retains specialist tools; the current all-cloud version adds a Gemini validation pass; the cost-optimized version uses local checks and GPT-5.6 Sol review for five flagged images.

| Measure | GitHub Hybrid (original) | Current all-cloud | Cost-optimized |
|---|---:|---:|---:|
| Extraction model | Gemini 3.7 Flash | Gemini 3.7 Flash | Gemini 3.7 Flash |
| Figures | 73 | 73 | 73 |
| Labelled reactions | 893 | 893 | 893 |
| Reaction-matching F1* | 90.00% | 75.93% | 81.99% |
| Precision* | 91.60% | 76.62% | 81.67% |
| Recall* | 88.40% | 75.25% | 82.31% |
| Mean time per figure | Not reported | 59.1 s | 39.4 s |
| Estimated cost, 73 images | Not measured | USD 2.860 | USD 1.926 |

*The GitHub Hybrid scores are Yufan's corrected Gemini results; the two cloud columns use our local overlap scoring. They share the same dataset size, but scorer equivalence has not been verified.

Source for GitHub Hybrid: Yufan's corrected email, “ChemEagle update,” 22 September 2026. Generic template rows were excluded on both sides, giving 789 matched reactions. This email supersedes the earlier 86.3% F1 result. The implementation URL is shown above.

**Scoring distinction.** The image and labelled-reaction counts match, but the email does not specify all matching rules or provide timing and token usage. Our overlap F1 uses a 0.5 reactant/product overlap threshold. Our exact F1 requires complete reactant/product multiset agreement, strips stereochemistry and retains the largest salt fragment; conditions are excluded. Identical template filtering and matching rules must be confirmed before treating the scores as directly comparable. The cost-optimized version improves on the current all-cloud version in our tests; these results do not demonstrate that it matches the original GitHub system's reported 90.0% F1.

## Current all-cloud versus cost-optimized version

These two versions were evaluated on identical source files: 73 R-group images and 893 labelled reactions. The current all-cloud version and the cost-optimized version both completed all 73 images.

| Metric | Current all-cloud version | Cost-optimized version |
|---|---:|---:|
| Overlap F1 | 0.7593 | 0.8199 |
| Exact F1 | 0.6734 | 0.8176 |
| Precision / recall, overlap | 0.7662 / 0.7525 | 0.8167 / 0.8231 |
| Mean seconds/image | 59.1 | 39.4 |
| Reference USD per 73 images | 2.860 | 1.926 |
| Invalid or missing SMILES entries | 136 | 0 |

The cost-optimized version used **32.7% less estimated token cost** and had **33.2% lower mean latency**. Overlap F1 increased by 0.0605, and exact F1 by 0.1442. These are measurements of entire configurations from single runs, not an isolated causal estimate of the review strategy.

The cost-optimized version changes the prompt, bounds the image's longest side to 1,800 pixels, adds local validation, and requests additional review only for flagged images. The current all-cloud version uses its existing general extraction prompt, original image bytes, and unconditional Gemini validation. The comparison consequently combines several changes.

The cost-optimized output contained zero invalid SMILES among 2,543 molecular entries. Syntax validity does not prove agreement with the drawing. Reviews preserve reaction row counts and identities and reject increases in invalid structures, unresolved placeholders or duplicates. A live cache check confirmed that the second identical request made zero paid model calls.

## Alternative models

| Configuration | Success | Overlap F1 | Exact F1 | Mean seconds/image | Reference USD |
|---|---:|---:|---:|---:|---:|
| Gemini 3.7 Flash, default reasoning | 73/73 | 0.795 | 0.766 | 32.4 | 1.466 |
| Gemini 3.7 Flash, low reasoning | 73/73 | 0.777 | 0.692 | 24.0 | 0.934 |
| Kimi K3, reasoning off | 73/73 | 0.265 | 0.229 | 27.2 | 0.888 |
| Qwen 3.8 Flash service, reasoning off | 72/73 | 0.169 | 0.132 | 19.3 | 0.074 |
| MiniMax M3, reasoning off | 70/73 | 0.113 | 0.055 | 49.5 | 0.130 |

These direct image-to-SMILES tests use the cost-optimized extraction prompt. They do not measure the models inside the original GitHub specialist framework. Kimi and MiniMax were much weaker on this route, despite their low price. Qwen Flash's weight availability was not verified.

## Scope and limitations

GT4 has 78 rows, but only 73 matching PNGs are available. Failed responses retain their ground truth in recall. Conditions, PDF segmentation and document-level extraction were not scored. The GitHub reference is a result supplied by Yufan, rather than a fresh run executed for this report.

USD figures reprice measured usage at the same 1 October OpenRouter reference rates, including reported reasoning tokens. They are estimates, not HKUST invoices, and exclude infrastructure/GPU costs. New inference requests used HKUST; OpenRouter supplied pricing only.

The selective-review policy was developed on a 12-image subset reused in the full benchmark. No independent held-out evaluation has been completed. F1 measures precision and recall, not the proportion of fully correct images.
