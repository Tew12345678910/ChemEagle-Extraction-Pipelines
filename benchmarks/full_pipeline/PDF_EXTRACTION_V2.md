# ChemEagle PDF extraction v2

Design and implementation plan · 29 November 2026 · Proposed

## Goal

Convert a complete article and its supporting information (SI) into a traceable inventory of reported experiments, measurements, compounds, and procedures. Export datasets for product prediction, condition recommendation, yield and selectivity prediction, and route search. A run succeeds when it accounts for the full input, preserves source-linked partial observations, and reports which records meet each export's requirements.

Use the local `main_pdf.py` workflow as the implementation target. Keep the existing `document.json` contract and CLI routes available during rollout. Add a versioned output and enable the new route explicitly until release qualification. The cloud workspace can later read the versioned output through an adapter.

## Baseline and first decision

The latest release candidate matched 22 of 25 audited records across two fresh article/SI families. All 22 audited article records matched. None of the three SI prose outcomes were exported. Two had been proposed and then rejected because reaction participants were missing from the cited paragraph. The third was absent from the outcome stream. A separate raster stress case detected the table and matched its 14 rows, but the SI prose page generated no crop and all three outcomes were missed.

The candidate spent 386.6 seconds in inference across both workflows. Shared HPC4 layout totaled 80.6 seconds and transfer totaled 299.1 seconds. These measurements describe different stages and do not establish end-to-end throughput. The existing release gate remains failed. The earliest work is to inventory SI prose independently of crop detection and preserve supported observations before attempting to construct complete experiments. Then measure candidate discovery, chemical accuracy, review effort, and end-to-end throughput together.

Evidence lives in the [release recheck](../../../../ChemEagle-runs/2026-11-28-release-recheck/RESULTS.md), [earlier field audit](../../../../ChemEagle-runs/2026-11-28-full-record/RESULTS.md), and [release checklist](RELEASE_CHECKLIST.md).

## Pipeline design

```mermaid
flowchart LR
    A[Article and SI manifest] --> B[Page inventory and layout]
    B --> C[Native text, tables and targeted OCR]
    B --> D[Scheme and figure crops]
    C --> E[Source-linked observations]
    D --> E
    E --> F[Compound, procedure and experiment resolution]
    F --> G[Validation and bounded recovery]
    G --> H[Versioned dataset and review queue]
    H --> I[Task-specific exports]
```

| Stage | Design | Existing entry points |
|---|---|---|
| Ingest | Assign the article and all supplied SI files to a paper family. Record DOI when known, source URL, file SHA-256, page count, document role, access or license metadata, and missing or unreadable attachments. Preserve physical page and printed page labels separately. | `main_pdf.py` input assembly and `pdf_layout_bundle.py` |
| Inventory | Create a manifest entry for every page. Link captions, tables, headings, footnotes, and cross-references. Run native text first. On pages without usable text or with suspect coverage, take an OCR path even when the detector produces zero crops. Allow mixed pages to contain both spectra and reaction evidence. Account for every page and region as processed, skipped with evidence, failed, or pending. | `parse_document`, layout bundles, and existing spectrum routing |
| Extract | Run separate readers for table rows, chemical diagrams, and prose. The prose reader emits supported outcomes, procedures, and characterization links independently of complete reaction extraction. Tables retain row, outcome column, shared cells, and footnote scope. Schemes retain compound labels, drawings, arrows, and step order. Keep candidate fragments and report actual coverage. | `pdf_si_yields.py`, `pdf_targeted.py`, `pdf_table_fields.py`, and `extract_text_reactions` |
| Resolve | Build a paper-family compound and procedure index. Resolve labels within scheme, section, or procedure scope. Attach SI measurements to an experiment only when the evidence supports that link. Keep disagreements and ambiguous links for review. Preserve alternate measurements with their own method and source. | Existing label registry and text reconciliation |
| Validate | Check source location, roles, literal values, unit conversions, table-cell binding, and the relationship between measurements and participants. Validate molecular syntax, connectivity, and stereochemistry independently. Escalate only the missing or conflicting fields with a bounded evidence packet. Record the recovery decision and remaining gaps. | Targeted repair, RDKit checks, profiling, and the existing scorer |
| Export | Write a versioned package and stable source-backed IDs. Keep raw extraction and provenance for replay. Build task-specific views from validated records and retain standalone observations in the main package. | Legacy `document.json` plus new schema, validation, and export modules |

### How evidence is assembled

- **Native SI prose.** Capture the subject, measurement, qualifier, and method from the same clause or an explicitly linked heading, adjoining paragraph, footnote, or named procedure. The current requirement that both reaction sides appear in one paragraph stays relevant to constructing a complete text-derived reaction. A source-backed outcome gets its own validation path.
- **Scanned or partially scanned pages.** Assess native-text coverage by page and region. Run OCR on the uncovered regions or on the full page when the page has no reliable text. Keep OCR text, confidence, coordinates, and the original render. Escalate unreadable numbers, chemical names, or symbols to a crop or page review. Compare rasterized counterparts against source-linked native references and add genuine published scans to the holdout.
- **Dense and cross-page tables.** Carry the column headers across a continuation only when the table identity is verified. Bind each outcome to a row and column, including multi-product and shared-cell measurements. Preserve row-specific footnotes and procedure overrides. Label recovered starting material with its input compound and its recovery measurement.
- **Procedures.** Resolve references to a published general procedure, then apply experiment-specific overrides. Preserve the source of each inherited value. Parameters such as concentration or reaction time can remain unresolved when a reference cannot be verified.
- **Compound and experiment identity.** Qualify labels with their source scope. A shared product label or molecular graph is evidence for a compound match. Resolve experiment matches using explicit references and available row, participant, condition, or procedure evidence. Keep repeats and variants distinct. Retain separate reports of a measurement and link them to the same run only when supported.

### Runtime and cost

1. Cache page inventory, layout, OCR, and rendered regions by source hash and stage configuration. Cache model responses by ordered evidence hashes, model and settings, prompt version, and output schema version. Keep normalization separately replayable so a rule change can reuse model responses. Reject stale bundles and preserve cache-hit telemetry.
2. Start with the current strong-model path for chemistry. Route work to local parsers, narrow OCR, or structure recognizers only where paired evidence establishes adequate accepted precision. Escalate unresolved structures, stereochemistry, contradictory roles, or missing outcomes to the strong model with the smallest sufficient source context. If the evidence remains ambiguous, queue it for review.
3. Reuse existing parser, renderer, and crop batching. Compare the current full bundle with a manifest-first bundle that transfers text and geometry first, then sends only the requested image regions. Measure caching, transfer, and local rerendering as separate choices. Materialize and hash the exact evidence used so both paths remain reproducible. Use an incremental transfer or a cache already on the extraction host where available.
4. Use a shared provider concurrency and rate budget across papers, crop requests, and text requests. Checkpoint each page, region, and prose unit. Retry transient errors with backoff and bounded attempts. Resume from successful checkpoints and merge outputs in source order. Record queue time, actual attempts, timeouts, and provider usage where reported.
5. Compare one optimization at a time against the pinned release candidate. Report cold and warm runs, p50/p95 family wall time including layout and transfer, provider calls and tokens, usable records per hour, and review minutes per 100 usable records. Track stage costs separately. Choose additional RxnIM work only if it improves whole-pipeline accuracy or replaces enough hosted calls at the same quality.

## Versioned data model

Use JSON Schema for interchange and a columnar export for analysis. The first version can be directory-based and validated locally before a database mapping is needed. Use stable per-family source anchors for record IDs, a run ID for execution metadata, and explicit links when review merges or supersedes records.

| Entity | Required shape and behavior |
|---|---|
| Paper family and source | Family ID, bibliographic identifiers when available, source version, document role, content hash, page manifest, access and license metadata. Source revisions keep independently verifiable anchors. |
| Evidence | Source ID, physical page, optional printed page, section, region or paragraph, row and column where applicable, original quote or image bounding box, extraction method, and optional confidence. |
| Compound | Scoped printed label or identifier, reported name, original structure, derived canonical isomeric structure, and separate connectivity and stereo verification status. Retain alternate candidates when identity is ambiguous. |
| Experiment and participant | Experiment kind, source anchors, optional procedure or route step, and typed participants. Roles distinguish reactant, product, by-product, catalyst, ligand, reagent, solvent, and other roles as supported. Store compound amounts, units, equivalents, and limiting status when known. Keep conditions with their units, order, and overrides. |
| Measurement | Measurement kind, subject compound or group, optional experiment link, method or basis, value or bounds, qualifier, units, original text, and evidence. Support reported, derived, and unresolved values explicitly. |
| Procedure and route step | Linked experimental text, ordered operations when supported, quantities, condition changes, workup, and purification. Route links distinguish isolated intermediates and material carried forward when the source says so. |
| Characterization | Compound link, measurement method, reported assignment or summary, and source or attachment reference. Add structured peaks and traces when a downstream task needs them. |
| Run and review | Schema and extractor version, model/settings and artifact fingerprints, disposition, validation checks, attempts, errors, candidate alternatives, and review history. |

Preserve missingness explicitly. A blank cell, an unavailable source, a failed extraction, an unmeasured result, and a measured zero represent different states. An isolated yield and an NMR yield can coexist for one product. A combined yield belongs to the reported group. Recovery belongs to the starting material. A procedure or proposed mechanism alone never qualifies as a performed training example.

Publish separate validated views for reaction structure prediction, condition recommendation, and outcome prediction. Generate canonical reaction SMILES, atom mapping, and derived reaction classes after validation, with tool version and status. Keep paper-family split assignments together and group verified cross-paper duplicates. Exclude answer-bearing fields such as product text or yields from product-prediction inputs. Use the [Open Reaction Database schema](https://docs.open-reaction-database.org/en/latest/schema.html) as the first interoperability mapping and retain source anchors in a sidecar where the target format lacks a corresponding field.

## Implementation sequence

| Phase | Work | Exit criterion |
|---|---|---|
| **0. Pin the comparison** | Identify the exact release-candidate code, prompts, layout settings, and saved artifacts. Freeze the known failure set and a baseline manifest. Add scorer support for standalone observations and missing page or region discovery. Have an independent chemistry reviewer annotate the release references before extraction. | Reproduce the scoped baseline and list the expected claims by source anchor. |
| **1. Recover native and scanned SI prose** | Separate outcome extraction from reaction assembly. Add paragraph and heading evidence windows, page-level OCR discovery, and typed diagnostics for skipped or failed pages. Extend `pdf_si_yields.py` and the document-text path using existing layout and evidence machinery. | Recover all three missing native SI observations and all three raster counterparts with correct source, value, subject, and reported basis. Preserve all 14 raster table rows. Pass existing prose, false-positive, recovery, and mixed-page regressions. |
| **2. Add the versioned data contract** | Implement the schema, evidence IDs, typed participant and outcome validation, and typed exports alongside `document.json`. Make unresolved fragments reviewable and make repeat normalization and export idempotent. | Round-trip the frozen fixtures, including combined yields, recovery, bounded values, and failed experiments. Match the legacy contract on unchanged routes. |
| **3. Complete experiment assembly** | Link source-backed SI procedures, quantities, conditions, and outcomes to schemes and rows. Extract ordered workup and route information where present. Add deterministic reconciliation and a review queue for ambiguous links. | Score exact experiment identity, typed roles, quantities, methods, and stereo separately. Audit duplicate mentions, variants, and multi-step links. |
| **4. Optimize throughput** | Compare manifest-first transfer, caching, request scheduling, crop routing, and conditional local recognition against the pinned candidate. Adopt optimizations with measured quality parity and better throughput or lower cost. | Publish paired stage timings and accepted-record throughput with identical source coverage. Test interruption, retries, stale caches, and resume on representative inputs. |
| **5. Qualify and pilot** | Run the frozen release evaluation. After it passes, process a small staging wave before expanding to the planned 100-document batch. Dry-run the import and confirm source-linked readback, stable IDs, and safe repeat import. | Pass the release checklist and staging readback. Report evidence coverage, record disposition, and the usable volume for each prediction task before promotion. |

Phases 2 and 3 can develop on fixtures while OCR and prose discovery are being verified. Keep release qualification downstream of both. Once the known failed cases guide development, count them as regressions and freeze a fresh holdout before evaluating promotion.

## Release and performance gates

- **Coverage.** Use whole article/SI families with native text, genuine scans, mixed image/text pages, different publisher layouts, multi-column SI, cross-page tables, and varied reaction classes. Independently annotate a complete subset of families for discovery and every claim in selected dense regions for exact-record audits. Document the sampling scope and count missing or skipped regions in the denominator.
- **Quality.** Follow the existing [release checklist](RELEASE_CHECKLIST.md). Pass every known regression and every audited release record under its frozen criteria. Audit extra claims, erroneous links, and duplicates in the same regions. Report discovery recall, accepted precision, exact source-linked record match, role and method accuracy, product connectivity, stereochemistry, and unresolved rate separately. Count accepted records, partial observations, and held records by task.
- **Performance.** Propose a gate of at least **25% lower cold end-to-end family wall time** or **30% fewer provider input tokens** versus the pinned current candidate, with quality gates passed and no regression in usable records per hour. Treat these as proposed targets. Use repeated paired runs under comparable proxy load, include layout and transfer, and report the workload and uncertainty. Report provider token counts as unknown where the provider omits usage.
- **Operational integrity.** Check that retries and interrupted runs yield the same source inventory and exported IDs, imports are idempotent, and stale artifacts are rejected. Preserve evidence and decision logs. Staging only until release checks and import readback pass.
- **Batch visibility.** Publish a per-family report with file/page coverage, accepted experiments, partial observations, conflicts, recovery attempts, task-specific usable counts, throughput, and sampled manual corrections.

The first implementation deliverable is the **SI outcome path**. A native or scanned source page should yield independently validated, page-linked measurements even when the experiment remains unresolved. That closes the current release failure and provides the evidence contract that later schema, reconciliation, and performance work will reuse.
