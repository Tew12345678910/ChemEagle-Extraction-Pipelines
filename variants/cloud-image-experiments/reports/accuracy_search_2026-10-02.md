# Best tested cloud ChemEAGLE route — 2 October 2026

Highest validation F1: **89.25%**, configuration **cross_model_ensemble**, on eight figures / 93 labelled reactions. This is the strongest result among tested routes on this sample; it does not establish an absolute global best or a new full-73 score.

All model inference stayed in the cloud. CPU code handles image crops, deterministic scaffold assembly, chemistry validation and scoring. No local OCR/recognition model weights were installed. Production was not changed.

## What leading OCR pipelines do

[MinerU.Chem](https://arxiv.org/html/2608.03525v1) is the strongest recent published chemistry-specific candidate found in this research. Its authors report 93.02% molecular SMILES exact-match accuracy on a revised MolRecBench-Wild subset of 2,392 molecules, versus 74.87% for GPT-5.6-Sol in their comparison. These are author-reported molecular recognition results on a different benchmark, not our reaction F1.

Its pipeline separates chemistry-region filtering, molecule detection, molecule-label association, molecular graph recognition and reaction parsing. It preserves an atom/bond representation with source coordinates before exporting MolFile and SMILES. I inspected its public cloud example: 30 molecule records, expanded/folded SMILES, label associations, and one generic reaction. This was public-demo inspection, not a benchmark on our images. Hosted chemistry access was not authenticated/configured in this session; standard document API chemistry support was not established.

[MolScribe](https://github.com/thomas0809/MolScribe) predicts molecular graphs. [MolNexTR](https://github.com/CYF2000127/MolNexTR) combines graph generation with multi-scale image features. [MolSight](https://arxiv.org/html/2511.17300v1) trains jointly for SMILES, atom localization and bond classification, then optimizes stereochemical recognition. Rankings vary with dataset and stereochemistry; there is no demonstrated universally best OCR model.

[PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) handles document layout, text, tables and formulas. These components help isolate diagrams and labels, but their document scores do not establish chemical graph recognition accuracy. [Mathpix](https://docs.mathpix.com/reference/post-v3-text) exposes cloud chemistry-to-SMILES through include_smiles; credentials were not configured, so it was researched rather than benchmarked.

## Designs tested

- Direct: existing GT4 extraction prompt and full figure.
- Topology: detailed ring/atom tracing prompt with full figure and overlapping crops.
- Template: shared scaffold SMILES with numbered dummy attachment points plus a substitution table; CPU RDKit grafts fragments deterministically. Includes direct-schema fallback for figures that cannot use one common template. This is scaffold assembly, not a trained image-to-graph recognizer.
- Staged: a separate visual inventory of the scheme and row substitutions, then reconstruction from the image and inventory.
- Faithful: source-based topology transcription that retains genuinely underdetermined Markush groups instead of guessing hydrogen or forcing a complete molecule.
- Ensemble: independent faithful Gemini and Sol transcriptions; canonical agreement avoids extra inference. Disagreements receive Sol image adjudication with deterministic 2D renderings of the candidate SMILES, explicitly labelled as hypotheses rather than source evidence. Row identity/count and invalid-structure safeguards retain the original draft on failure. No ground truth enters any inference call.

## Development screen: three figures / 17 GT reactions

| Model / design | F1 | Matched reactions | Responses |
|---|---:|---:|---:|
| gemini-3.7-flash__faithful | 94.44% | 17/17 | 3/3 |
| gpt-5.6-sol__faithful | 88.89% | 16/17 | 3/3 |
| gpt-5.6-sol__template | 83.87% | 13/17 | 2/3 |
| gpt-5.6-sol__topology | 83.87% | 13/17 | 2/3 |
| gemini-3.7-flash__direct | 77.78% | 14/17 | 3/3 |
| gemini-3.7-flash__topology | 77.78% | 14/17 | 3/3 |
| gemini-3.7-flash__template | 77.78% | 14/17 | 3/3 |
| gemini-3.7-flash__staged | 77.78% | 14/17 | 3/3 |
| gpt-5.6-sol__direct | 77.42% | 12/17 | 2/3 |
| qwen/qwen3.8-max__topology | 64.00% | 8/17 | 1/3 |
| qwen/qwen3.8-max__direct | 56.00% | 7/17 | 1/3 |
| gpt-5.6-terra__topology | 38.71% | 6/17 | 2/3 |
| gpt-5.6-terra__direct | 38.71% | 6/17 | 2/3 |

Service failures retain GT in recall. Terra and Qwen scores therefore mix availability with output quality and cannot establish their intrinsic accuracy. The source-faithful development prompt was added after discovering underdetermined substituents; these are development results, not independent validation.

One development figure draws five scope products while GT contains three; all source-faithful extractions kept the five visible products. GT reactants also retain an unresolved R3 substituent absent from the products. The earlier prompt forced a full structure and guessed hydrogen, producing zero matches. Faithful Gemini recovered all three GT matches without dropping the additional visible rows.

## Separate eight-figure comparison

| Configuration | Official exact F1 | Matches | Responses | Invalid SMILES |
|---|---:|---:|---:|---:|
| cross_model_ensemble | 89.25% | 83/93 | 8/8 | 0 |
| previous_gemini_sol_review | 87.10% | 81/93 | 8/8 | 0 |
| gpt-5.6-sol__faithful | 80.65% | 75/93 | 8/8 | 6 |
| gemini-3.7-flash__faithful | 76.34% | 71/93 | 8/8 | 0 |

The original optimized saved draft scored 74.19% on these same eight figures; the original cloud two-pass route scored 45.16%. The previous selective-review pipeline reached 87.10%. New one-pass latency is not directly comparable with the saved review-only timing. Ensemble timings include source arms and adjudication for disagreements; canonical-agreement rows reuse the source timing.

The ensemble made three adjudication calls and reused five agreeing figures. One saved response initially failed the identity guard because it appended numeric percentage yields to every product label. A conservative normalization now restores those labels only when they map uniquely to all original identities. Replaying that saved response, without another model call or reference-guided graph edit, changed ensemble F1 from 86.02% to 89.25%. The original aggregate is preserved alongside the corrected result.

## Practical result and limits

Best observed route: **cross_model_ensemble**. Use the actual score table to choose the accuracy mode; neither model size nor adding stages automatically guarantees improvement. The underlying unresolved-graph problem needs explicit source fidelity and chemistry-aware representations.

The remaining known reference issue is ajoc.202300468: ten GT product molecules contain neutral radical carbons that appear inconsistent with the source drawing. Official scores keep GT4 unchanged. The previous separate hypothetical annotation sensitivity is not counted as an improvement. The scorer ignores stereochemistry and conditions, so these F1 scores are not complete chemical fidelity measurements.

The three development figures and eight comparison figures are disjoint, but both appeared in earlier full evaluation. The sample is small, predictions are stochastic, and one run cannot establish generalization or global optimality. Larger validation and annotation adjudication remain necessary before a production model switch.

Eighteen unit tests passed, including scaffold grafting, hydrogen substitution, invalid attachment rejection, yield-label normalization with rejection of duplicate/unknown identities, and forced-review fallback. Experimental scripts compile. No deployment or production default change.

Artifacts: benchmark-runs/accuracy-search-2026-10-02/{screen,faithful-screen,faithful-validate,ensemble}; consolidated scores.json contains per-image scores and failures. Prompts and implementations: accuracy_pipeline.py, faithful_accuracy.py; runners: benchmarks/search_accuracy.py, benchmarks/screen_faithful.py and benchmarks/ensemble_accuracy.py.
