# Historical source variants

The root is the current PDF and specialist extraction snapshot. Historical folders preserve the relevant source as it was run, so use the notes and dependency versions in each folder. Model identifiers in the register identify provider aliases and may resolve to different snapshots over time.

| Variant | Source revision or run | How to use |
| --- | --- | --- |
| [Upstream specialist hybrid](upstream-specialist) | `479e812` | Original `main.py` and `main_pdf.py` baseline for November. |
| [Legacy Azure hybrid](legacy-azure) | `54276de` | Original split-model specialist source. |
| [Azure Sol](azure-sol) and [Azure Luna](azure-luna) | `763e47c` and `c36ba73` | Single-deployment Azure and local vLLM configurations. Each includes its image benchmark harness. |
| [Gemini molecular repair fork](gemini-molecular-repair) | `1b8b909` | Shared-client specialist fork and molecular repair regression tests. |
| [Two-pass cloud image](cloud-image-two-pass/cloud_worker) | `88ebf7a` | Worker extraction and review for image input. |
| [Cloud PDF context](cloud-pdf-context/cloud_worker) | `df18625` | Worker context, validation and source grounding. |
| [Initial cloud row linkage](cloud-pdf-row-linkage-initial/cloud_worker) and [review revision](cloud-pdf-row-linkage/cloud_worker) | `65162f9` and `3dc82dc` | Earlier and later stages of the experimental compact-catalog and row-review workflow. |
| [Cloud image experiments](cloud-image-experiments) | `784ed69` | Standalone extraction, selective and forced review, scaffold assembly, source-faithful extraction and ensemble scripts with reports. |
| [Row-preservation paired test](pr16/benchmarks/full_pipeline/PR16_PAIRED_RESULTS_2026-11-23.md) | `1bd9f02` | Paired test reference and scorer. The active row-preserving pipeline is the root `main.ChemEagle(..., preserve_entries=True)`. |
| [PDF November 29 import](pdf-nov29-import) | November 29 Cascade import | Historical PDF source overlay. |
| [PDF research import](pdf-research-import) | 100-PDF Research import | Historical PDF source overlay. |
| [PDF research model matrix](pdf-research-model-matrix) | November 29 ten article/SI pairs | Historical PDF source overlay for Sol, Terra and Luna model comparisons. |
| [PDF research SI repair](pdf-research-si-repair) | November 29 ten article/SI pairs | Historical PDF source overlay for the SI repair score. |

Selected [local table and vision pilot scripts](local-pdf-tables-and-vision) and [native RxnIM training and scoring scripts](rxnim-native-experiments) are included as research references. The original datasets and model weights are required to replay those experiments.

To run a PDF overlay, copy its Python modules into a disposable copy of the root checkout and run that copy's `main_pdf.py` with the matching flags and model aliases. Worker snapshots include backend source for review and local testing. Configure your own bindings and apply your own deployment settings if you deploy one. The [register](../benchmarks/full_pipeline/PIPELINE_REGISTER.md) has model-level results and the evidence boundary for each benchmark.
