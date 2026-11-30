# ChemEagle PDF extraction optimization

## Objective

Reduce time and model tokens per complete paper family while improving or preserving extraction quality. A paper family includes its article, supporting information and alternate copies. Track discovery, row extraction and chemical correctness separately so a faster route cannot look better by missing pages, variants or difficult structures.

## Baselines and first results

| Comparison | Evidence | Scope |
| --- | --- | --- |
| Whole-PDF pilot | The original hybrid workflow spent 83m 06s of 90m 53s summed worker time waiting for model responses and the relay. Focused Sol with three targeted page reads recovered 153/153 exact yields and 129/134 product connectivities on 13 requests. The all-page replay matched those scores with 30 requests. | Ten papers and one annotated region per paper. Times in the pilot are summed request or worker durations. Whole-paper recall, stereo and other reaction fields still need measurement. |
| RxnIM | The original scored 73.23% diagram F1 on 138 figures. The broad multiview verifier reached 76.71% with 9–13 views per figure. The screenshot's single-pass retraining reached 73.02%. A later two-layer teacher-training experiment tied the original at 73.23%. | Figure grouping and roles. The screenshot's 69-figure confirmation interval included zero. Keep these already-inspected figures in development. |
| Poppler batching | Median render and decode time fell from 9.67 s to 5.21 s (46.1%) for batches of four. Render times across three paired repeats were 9.67, 9.20, 10.32 s and 5.21, 5.07, 5.79 s. | Same 66 pages at 200 DPI, with byte-for-byte identical decoded pixels. This measures the render stage on macOS 27.0.1 with Poppler 26.04.0. |
| Compact reaction evidence | Estimated tokens fell from 26,077 to 21,751 (16.6%) across 217 saved reaction rows. Every JSON value was preserved. | Reaction JSON block in the text-context prompt, using `o200k_base`. Actual provider token use and model output quality require a paired live run. The flag is opt-in. |

The historical sources live under the local `ChemEagle-runs` directory. See `2026-11-26-ten-pdf-pilot/PILOT_REPORT.md`, `2026-11-25-rxnim-error-fix/README.md` and `2026-11-25-rxnim-vision-teacher/README.md`.

## Run a paired comparison

Use the existing configured endpoint, the same pinned model and reasoning settings, and distinct output directories for each run. Supply the same SI arguments to both arms. Fresh output directories isolate detector and figure caches across model or rendering configurations. Repeat separate warm-cache runs when throughput on warm workers is the question.

```sh
python main_pdf.py "$pdf" --out "$baseline" --no-resume \
  --render-batch-pages 1 --profile "$baseline/profile.json"
python main_pdf.py "$pdf" --out "$batched" --no-resume \
  --render-batch-pages 4 --profile "$batched/profile.json"
python main_pdf.py "$pdf" --out "$compact" --no-resume \
  --render-batch-pages 4 --compact-context-prompt --profile "$compact/profile.json"
```

The profile records wall time, named stage durations and logical model call durations. Prompt, completion, cached prompt and reasoning counts come from provider usage. Missing usage appears as `null`. The profile requests usage on explicitly streamed JSON calls. Check that the endpoint supports `stream_options.include_usage` before using it for a comparison. A call can contain retries and backoff. SDK attempt counts, relay queue wait, GPU time, and provider billing need their own measurements. `returned` means the entry point returned, so also check reported figure and text errors.

To reproduce the offline measurements with the saved pilot:

```sh
python benchmarks/full_pipeline/render_benchmark.py "$pilot/manifest.json"
# The token replay requires tiktoken in the benchmark environment.
python benchmarks/full_pipeline/token_benchmark.py "$pilot"/hybrid/*/final.json
```

## Fresh article and supporting-information benchmark

The experimental `cascade` route splits the work into native PDF text and GPU layout, strong-model reading of reaction-bearing or ambiguous crops, and evidence reconciliation. A layout bundle can move native paragraphs, geometry and crops from a CUDA worker to the host that has access to CLIProxyAPI. The bundle is tied to the source PDFs and layout settings. It permits model experiments without rerendering the PDF.

The routing rule uses a printed NMR axis and consecutive tick labels from the same SI crop. Reaction or procedure evidence on the page and recognized schemes or tables keep the crop eligible. The crop and its position remain in the output for review. Explicit SI yields are read separately from the original native text and retain their printed evidence. Crop requests default to four concurrent calls, and `--text-workers` can independently parallelize document-text requests. Both stages apply their outputs in source order.

The benchmark runner exposes `optimized-sol` and `cascade-sol` with the same model, rendering batch size, and four crop workers. Compare both with the same detections and inspect source-level differences before using the cascade for production extraction.

The runner accepts a `cohort.json` with one article and one or more SI sources per family. Every source has a role, local PDF path, SHA-256 and physical page count. The scoring reference uses the published location and printed entry or compound identifier. Supporting information is scored separately from article tables. Product connectivity uses an independently transcribed subset. Unannotated pages are still processed and their wall time and token usage are included.

```sh
python benchmarks/full_pipeline/run_fresh_pdf.py "$run/cohort.json" "$run" --arm baseline
python benchmarks/full_pipeline/run_fresh_pdf.py "$run/cohort.json" "$run" \
  --shared-baseline-detections --arm targeted-sol --arm targeted-luna --arm targeted-luna-56
python benchmarks/full_pipeline/score_fresh_pdf.py "$run/gold.json" "$run" \
  --arm baseline --arm targeted-sol --arm targeted-luna --arm targeted-luna-56 \
  --region-bounds "$run/region-bounds.json" --details "$run/row-scores.json" \
  --row-links "$run/audited-row-links.json" \
  --summary "$run/paired-summary.json"
```

The baseline uses the original hybrid planner and specialists. The targeted arms make one request per routed crop and include its caption, footnotes, visible crop text, and citing sentences. They retain the document-level text extraction pass. `--shared-baseline-detections` reuses geometric detections from the paired baseline. It keeps discovery consistent and avoids repeated detector inference. Compare post-parse time directly and account for detector time separately when estimating cold throughput.

The strict article score requires the pipeline's printed region label. The optional geometry score links detected crops to independently annotated regions and helps identify caption-linking failures. The paired summary reports timing, token coverage and accuracy over exactly the families that finished in both arms and explicitly records when the comparison is incomplete.

The optional audited score also accepts native reaction IDs when their source rows can be matched using non-yield evidence. IDs generated by position require independent source checks. In the first condition-screening table, the original and targeted Sol each recovered all 11 reported yields after the original IDs were matched by printed conditions. Crop extraction took 156.3 and 81.9 seconds respectively. This comparison excludes the document-wide passes.

An experimental `--screen-si-spectra` flag on the targeted route can skip supporting-information crops with native isotope NMR headings. Pages with printed yield, conversion, or experimental entry markers stay eligible for extraction. The initial Sol replay flagged 42 zero-output crops accounting for 74,172 reported input tokens and 138.2 seconds of observed model-call time. This is a replay on one family. The live matched benchmark keeps this flag off.

The `optimized` route combines targeted crop extraction, native NMR screening, caption linking, and local SI yield evidence. Sol is the recommended model when product connectivity matters. Run it with the same model alias used in the benchmark on a compatible endpoint:

```sh
python main_pdf.py "$article" --si "$supporting_info" --out "$output" \
  --figure-route optimized --model gpt-6.2-sol --profile "$output/profile.json"
```

The model choice remains configurable. Run with `--no-skip-spectra` to retain spectrum crops. Grounded SI outcomes appear in `reported_si_yields` with product labels, original values, physical page numbers, and source quotes. This records measured outcomes that do not state all the components needed for a complete reaction.

## Experiment backlog

| Order | Experiment | How to decide |
| --- | --- | --- |
| 1 | Reproduce the current full-PDF route and the pilot's focused route on a shared development cohort. Measure cold and warm wall time, queue wait, requests, p50/p95 latency, failure rate and tokens by stage. | Use matched inputs and pin the commit, runtime, checkpoints, prompts and provider settings. Keep timing and accuracy receipts per family. |
| 2 | Run local text, tables and OCR once, reuse results by source hash and configuration, and send padded crops plus relevant text. Escalate ambiguous labels, missing rows or graphs, bounds, stereo and weak discovery to a page or SI read. Test evidence deduplication, smaller models for narrower tasks, and one structured request per region. | Score regions absent from the fast pass as well as escalated regions. Measure calls and tokens by stage before combining successful ablations. Preserve page/region citations, printed values and uncertainty. |
| 3 | Benchmark warm detector and recognizer workers, cacheable rendering, bounded request concurrency and checkpointed region retries. Test resolution and detector size on development. | Measure throughput under stable concurrency and repeated overloads. Use paper/SI byte hashes and configuration fingerprints for cache reuse, and retain failures in both accuracy and latency denominators. |
| 4 | Replay original RxnIM predictions and saved rotated/cropped views on development. Route easy figures through one native pass and use targeted rotations or crops for missing arrows, empty roles or low coverage. Compare against single pass and broad multiview. | Compare diagram F1, missed reactions by orientation, false positives, mean and tail views per figure, and measured CPU/GPU time. Freeze the routing thresholds before opening the test cohort. |
| 5 | Compare a local detector and arrow/role graph pipeline, a single-call vision language model and original RxnIM. If mining shows a repeatable single-pass failure, train on independently labeled leftward, vertical and multipanel diagrams. Ablate direction/scale augmentation, decoder-only tuning and a student distilled from checked multiview labels. | Use new paper families for validation, monitor role and omission errors, and verify that cold latency and steady-state throughput improve at comparable quality before switching checkpoints. |

## Quality and release gates

1. Group sources by article/SI family and deduplicate exact bytes and known alternate copies. Mark the ten pilot PDFs and inspected RxnIM figures as development. Freeze a fresh test cohort spanning clean digital PDFs, scans, dense schemes, tables, several publishers and SI. The existing `manage.py freeze` records source hashes. Keep test annotations outside tuning and training inputs.
2. Annotate complete families for region recall, row precision and recall, complete-record exact match, product connectivity and stereo, reaction roles, conditions and yield value/basis/bounds. Count unresolved records, missed regions, duplicates and review minutes explicitly. Audit score deltas on scans, SI and dense schemes.
3. Report paired differences by family with uncertainty, and show baseline and candidate on a speed, token and quality frontier. Initial project targets are at least 2× throughput and 30% fewer provider-reported input tokens per paper family at comparable quality. Set numerical non-inferiority bounds from development coverage and annotation agreement before opening test results. Treat every target as unverified until the full test passes.
