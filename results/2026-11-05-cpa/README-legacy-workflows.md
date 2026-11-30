# Asymmetric CPA catalysis extraction

Current work: **direct GPT-6.1 Terra subagent extraction**, requested as an alternative to the HKUST API. See `terra-extraction/combined/rows.csv` and `terra-extraction/combined/summary.json` for live results. The sections below document the earlier ChemEAGLE run; its Slurm arrays and GPU pilot remain held for insufficient HKUST credit. See `run-metadata.json` for both workflows.

## Saved outputs

- `exports/reaction-candidates.csv` and `.jsonl`: 94 unreviewed upstream ChemEAGLE reaction candidates from three complete CPU pilot papers.
- `exports/experimental-conditions.csv` and `.jsonl`: 72 specific condition rows from a separate conditions-only pass. Generic templates are excluded from this file.
- `exports/condition-candidates.csv`: 75 rows including three generic templates.
- `exports/pilot-condition-checks.json`: all selected fields match in six manually inspected development cases. The screening table has entries 1–10 separately. This is not a molecular benchmark or a corpus-wide accuracy estimate.
- `exports/mechanical-audit.json`: structure syntax, missing-value and confidence flags; parseable SMILES can still be chemically wrong.
- `exports/pilot-review.json`: expected conditions alongside the original upstream reactions for review.

All records remain **unreviewed machine extractions**. Use `effective_conditions_json` for the resolved condition list; `raw_conditions_json` preserves the model's pre-resolution text. The raw upstream iodination result omits some scope entries and encodes some table halogen sources incorrectly as product fragments. Its built-in plan/action observers did not resolve those problems. The separate condition pass recovered the selected condition cases using enlarged figure tiles, full article text, explicit template inheritance and row overrides. It does not generate SMILES. Drawn-label SMILES may describe R-group fragments rather than whole products; the CSV names this explicitly. Model-reported drawing type is not verified structural ground truth.

## Inputs and software

The deduplicated available collection contains **210 PDFs, 2,405 pages**, with 209 distinct matched DOIs and one unmatched file. All 210 HPC copies were checked against local SHA-256 hashes. `corpus.jsonl` preserves source filenames, DOI metadata, hashes and original paths. Supporting information was not systematically collected. The collection includes reviews and mechanistic papers; it is not a set of 210 experimental scope papers.

`source/` is the unmodified official CYF2000127/ChemEagle snapshot at commit `479e81232ded6bd11dbcbc934fec27a7b9e19e1b`. The original local Cloud-fork checkout and scraped PDFs are unchanged. Wrappers and the separate condition extractor live outside `source/`.

Model: **GPT-5-mini through HKUST** (`https://hkust.azure-api.net/hkust-genai/v1`). It was the highest-scoring model from the paper's Table 1 available in the verified HKUST catalogue. Claude 4.5 Sonnet and GPT-5 were not listed. The paper reports 76.27 hard-match F1 for GPT-5-mini, but the current prompts/code differ and this run does not reproduce or establish that score.

The VisualHeist, RxnIM and MolNexTR tools run on Slurm compute nodes. CPU full-paper pilots completed. CUDA, core-model initialization and HKUST streaming API access passed on `hpc3gpu09`; a complete GPU paper remains held pending credit. `hpc3gpu10` is excluded because its NVIDIA diagnostic failed. Checkpoint revisions/checksums and environment details are saved on HPC.

## HPC locations and workflow





- `results-cpu/` and `results/`: raw upstream document JSON, crops, per-figure cache and provenance.
- `condition-candidates/` and `condition-candidates-tiled/`: separate condition outputs; enlarged-image versions take precedence in exports.

The production manifests are disjoint: **141 CPU papers** (including the three already processed pilots, which resume from their cache) and **69 GPU papers**. CPU concurrency is two 16-CPU tasks; GPU concurrency is one GPU. Each task has a six-hour limit, resumes cached successful figures, and retains failures for review. The GPU array waits for the full GPU pilot to succeed. Hard credit/credential failures set a stop file and hold the owning array before further work.

After credit is restored: verify a small API request, clear `BULK_STOP.json`, and release the held jobs recorded in `run-metadata.json`. Do not release unrelated user jobs. Failed initial bulk indices are represented by a separate held retry array. The dependent export job rebuilds combined exports and writes `exports/completion-report.json` with missing papers, figure failures and row counts; completion of jobs does not certify chemical accuracy.

Use `read_log.py` for bounded, credential-redacted log tails. Raw EasyOCR progress logs can contain very long carriage-return lines; avoid dumping them directly.

HKUST's official credit/top-up instructions: https://itso.hkust.edu.hk/services/general-it-services/generative-ai-tools/genai/pricing
Payment portal: https://pmt2.ust.hk/openai/
