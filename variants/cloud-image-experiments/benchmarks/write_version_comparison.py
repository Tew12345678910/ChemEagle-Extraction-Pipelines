"""Write the author-reported GitHub reference and the two local cloud comparisons."""
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]

def main():
    d=json.loads((ROOT/'reports/version_comparison.json').read_text())
    cloud=d['cloud_worker'];lite=d['lite']
    cost_saved=100*(1-lite['estimated_usd']/cloud['estimated_usd'])
    time_saved=100*(1-lite['mean_seconds']/cloud['mean_seconds'])
    text=f'''# ChemEAGLE Extraction: Accuracy, Cost and Processing Time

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
| Reaction-matching F1* | 90.00% | {cloud['soft_match']['f1']*100:.2f}% | {lite['soft_match']['f1']*100:.2f}% |
| Precision* | 91.60% | {cloud['soft_match']['precision']*100:.2f}% | {lite['soft_match']['precision']*100:.2f}% |
| Recall* | 88.40% | {cloud['soft_match']['recall']*100:.2f}% | {lite['soft_match']['recall']*100:.2f}% |
| Mean time per figure | Not reported | {cloud['mean_seconds']:.1f} s | {lite['mean_seconds']:.1f} s |
| Estimated cost, 73 images | Not measured | USD {cloud['estimated_usd']:.3f} | USD {lite['estimated_usd']:.3f} |

*The GitHub Hybrid scores are Yufan's corrected Gemini results; the two cloud columns use our local overlap scoring. They share the same dataset size, but scorer equivalence has not been verified.

Source for GitHub Hybrid: Yufan's corrected email, “ChemEagle update,” 22 September 2026. Generic template rows were excluded on both sides, giving 789 matched reactions. This email supersedes the earlier 86.3% F1 result. The implementation URL is shown above.

**Scoring distinction.** The image and labelled-reaction counts match, but the email does not specify all matching rules or provide timing and token usage. Our overlap F1 uses a 0.5 reactant/product overlap threshold. Our exact F1 requires complete reactant/product multiset agreement, strips stereochemistry and retains the largest salt fragment; conditions are excluded. Identical template filtering and matching rules must be confirmed before treating the scores as directly comparable. The cost-optimized version improves on the current all-cloud version in our tests; these results do not demonstrate that it matches the original GitHub system's reported 90.0% F1.

## Current all-cloud versus cost-optimized version

These two versions were evaluated on identical source files: 73 R-group images and 893 labelled reactions. The current all-cloud version and the cost-optimized version both completed all 73 images.

| Metric | Current all-cloud version | Cost-optimized version |
|---|---:|---:|
| Overlap F1 | {cloud['soft_match']['f1']:.4f} | {lite['soft_match']['f1']:.4f} |
| Exact F1 | {cloud['exact_match']['f1']:.4f} | {lite['exact_match']['f1']:.4f} |
| Precision / recall, overlap | {cloud['soft_match']['precision']:.4f} / {cloud['soft_match']['recall']:.4f} | {lite['soft_match']['precision']:.4f} / {lite['soft_match']['recall']:.4f} |
| Mean seconds/image | {cloud['mean_seconds']:.1f} | {lite['mean_seconds']:.1f} |
| Reference USD per 73 images | {cloud['estimated_usd']:.3f} | {lite['estimated_usd']:.3f} |
| Invalid or missing SMILES entries | {cloud['invalid_smiles']} | {lite['invalid_smiles']} |

The cost-optimized version used **{cost_saved:.1f}% less estimated token cost** and had **{time_saved:.1f}% lower mean latency**. Overlap F1 increased by {lite['soft_match']['f1']-cloud['soft_match']['f1']:.4f}, and exact F1 by {lite['exact_match']['f1']-cloud['exact_match']['f1']:.4f}. These are measurements of entire configurations from single runs, not an isolated causal estimate of the review strategy.

The cost-optimized version changes the prompt, bounds the image's longest side to 1,800 pixels, adds local validation, and requests additional review only for flagged images. The current all-cloud version uses its existing general extraction prompt, original image bytes, and unconditional Gemini validation. The comparison consequently combines several changes.

The cost-optimized output contained zero invalid SMILES among 2,543 molecular entries. Syntax validity does not prove agreement with the drawing. Reviews preserve reaction row counts and identities and reject increases in invalid structures, unresolved placeholders or duplicates. A live cache check confirmed that the second identical request made zero paid model calls.

## Alternative models

| Configuration | Success | Overlap F1 | Exact F1 | Mean seconds/image | Reference USD |
|---|---:|---:|---:|---:|---:|
'''
    economical=json.loads((ROOT/'reports/full-economical.json').read_text())['models']
    normal=json.loads((ROOT/'reports/full-gemini-default.json').read_text())['models']
    kimi=json.loads((ROOT/'reports/full-kimi-no-reasoning.json').read_text())['models']
    entries=[('Gemini 3.7 Flash, default reasoning',normal['gemini-3.7-flash']),('Gemini 3.7 Flash, low reasoning',economical['gemini-3.7-flash']),('Kimi K3, reasoning off',kimi['moonshotai/kimi-k3']),('Qwen 3.8 Flash service, reasoning off',economical['qwen/qwen3.8-flash']),('MiniMax M3, reasoning off',economical['minimax/minimax-m3'])]
    for n,s in entries:text+=f"| {n} | {s['successful_images']}/73 | {s['soft_match']['f1']:.3f} | {s['exact_match']['f1']:.3f} | {s['mean_seconds']:.1f} | {s['estimated_usd']:.3f} |\n"
    text+='''
These direct image-to-SMILES tests use the cost-optimized extraction prompt. They do not measure the models inside the original GitHub specialist framework. Kimi and MiniMax were much weaker on this route, despite their low price. Qwen Flash's weight availability was not verified.

## Scope and limitations

GT4 has 78 rows, but only 73 matching PNGs are available. Failed responses retain their ground truth in recall. Conditions, PDF segmentation and document-level extraction were not scored. The GitHub reference is a result supplied by Yufan, rather than a fresh run executed for this report.

USD figures reprice measured usage at the same 1 October OpenRouter reference rates, including reported reasoning tokens. They are estimates, not HKUST invoices, and exclude infrastructure/GPU costs. New inference requests used HKUST; OpenRouter supplied pricing only.

The selective-review policy was developed on a 12-image subset reused in the full benchmark. No independent held-out evaluation has been completed. F1 measures precision and recall, not the proportion of fully correct images.


'''
    if (ROOT/'benchmark-runs/model-only-fixed-sampling/summary.json').exists():
        from add_model_only_results import update
        text=update(text)
    (ROOT/'reports/cost_optimization_2026-10-01.md').write_text(text.rstrip()+"\n")

if __name__=='__main__':main()
