# ChemEagle Extraction Pipelines

Source code, historical variants, and benchmark comparisons for extracting reaction data from chemical images, research articles, and supporting information (SI). This archive preserves the original ChemEagle MIT notice and identifies the source revision used by each historical variant.

## Which pipeline performed best?

| Use case | Best measured configuration | Result |
| --- | --- | --- |
| Full PDFs with printed table rows and linked outcomes | **PDF Evidence Cascade with GPT-6.2 Sol** | The current candidate matched 18/22 strict records in 399.1 s on two fresh article/SI pairs. A separate offline SI replay brought those outputs to 22/22. The shared-table/SI-context build scored 25/25 on a two-pair regression. [Fresh comparison](results/2026-11-29-100-paper-import/FRESH-PDF-COMPARISON.md) · [Regression](results/2026-11-29-100-paper-import/FULL-PDF-COMPARISON.md) |
| Supporting information and paragraph-level research details | **PDF Research Extraction with the SI repair, Sol 6.2 figures and Terra 6.1 text** | On ten previously benchmarked article/SI pairs, the repaired run scored 65/66 under the original rule and 66/66 under the source-aware rule. Cached-layout median was 3m 15s per paper. [Paired SI repair](results/2026-11-29-ten-paper-si-repair/RESULTS.md) |
| Cloud image extraction on the 73-image R-group cohort | **Gemini 3.7 Flash with selective GPT-5.6 Sol review** | 81.8% exact F1, 73/73 successful images, and 39.4 s/image. [73-image benchmark](variants/cloud-image-experiments/reports/cost_optimization_2026-10-01.md) |
| Experimental cloud image accuracy | **Gemini–Sol source-faithful ensemble** | 89.25% exact F1 on eight previously evaluated images after a saved row-label replay. [Eight-image benchmark](variants/cloud-image-experiments/reports/accuracy_search_2026-10-02.md) |
| Original Hybrid AI on the six-page model comparison | **GPT-6.1 Terra** | 12/22 exact outcome values and 6/11 target rows, the highest of the three model arms on this selected cohort. [Paired comparison](benchmarks/full_pipeline/EXPANDED_COMPARISON.md) |

Yufan reported 90% F1 for the Gemini Hybrid AI on the 73-image cohort. The original predictions and complete scoring rules were unavailable for a direct comparison. Exact PDF records, image reaction F1, and RxnIM component scores use different units and answer different questions. [Reported Gemini benchmark](variants/cloud-image-experiments/reports/cost_optimization_2026-10-01.md)

## Run a PDF extraction

Use Python 3.10 and install the requirements, Poppler, and the model assets described in the [setup guide](GUIDE.md#setup-all-options). Configure an OpenAI-compatible endpoint with the environment variables in the guide.

```bash
python main_pdf.py article.pdf --si supporting-info.pdf --model gpt-6.2-sol \
  --out run --profile run/profile.json
```

The Sol command above selects the tuned Evidence Cascade. The Research route adds source-linked detail candidates. Use `--figure-route research --text-model gpt-6.1-terra --model gpt-6.2-sol` for the split configuration. See the [variant archive](variants/README.md) for the source snapshot used in the measured SI repair.

## Browse the evidence and source

- [Pipeline register](benchmarks/full_pipeline/PIPELINE_REGISTER.md) lists model aliases, configurations, and historical tests.
- [Historical source variants](variants/README.md) maps implementation snapshots and PDF overlays to their original revisions.
- [Aggregate benchmark reports](results/README.md) provide the comparison tables and evaluation caveats.
- [Benchmark runner and scoring guide](benchmarks/full_pipeline/OPTIMIZATION.md) covers matched PDF runs and profiles.

The public archive includes pipeline source and aggregate reports. The original lab PDFs, model checkpoints, private run directories, raw provider responses and deployment settings stay with their original owners.
