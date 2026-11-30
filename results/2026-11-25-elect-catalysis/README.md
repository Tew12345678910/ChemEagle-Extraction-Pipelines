# Electrocatalysis image extraction

This run uses ChemEagle commit `b72eee5daf1ea9115da0c0c936cd09ea20a97416` and CLI Proxy model alias `gpt-6.2-sol`. The manifest records each original archive path, the extracted image filename, and its SHA-256 hash. The proxy alias is not a pinned upstream model snapshot.

`results/<image_id>/final.json` contains the ChemEagle result. `artifacts.json` contains agent logs and failure information, and `status.json` records the run state. `image_status.csv` is a summary by image; `reactions.jsonl` collects reactions with their source image. Re-run `python3 summarize.py` after refreshing the `results` directory to update these two exports.

A completed status means the pipeline returned a result; it does not certify the reaction chemistry. Review `failed_agents`, unresolved structures, and `inventory_disagreements` against the source images. Not-started and failed images must not be treated as negative results. The specialist pipeline had network-based chemical-name resolution disabled and row preservation enabled.

The run was resumed after a proxy HTTP 408; the affected first attempt is retained separately as `results_attempt1/0395`, and subsequent requests use bounded retries. An isolated fallback experiment on image `0008` is stored separately as `results_retry/0008`. It avoids a missing-SMILES agent error but loses some structured detail, so the first-pass result remains primary.

Two full-image runs stalled in molecular recognition and were retried as sections. Image 0209 has eight sections and all 39 visually identified product labels appear across them; image 0233 has seven sections and all 34 visually identified product labels appear. `completed_sectioned` denotes section coverage only. The section entries include overlaps and repeated template or product labels; do not count them as distinct reactions without reconciliation. Their raw section outputs and crop manifests are preserved under `results_crops/` and `crop_manifest_*.json`.

## Final run status

All 578 source images have results: 576 full-image results and two sectioned results. The aggregate contains 14,204 raw entries, including overlapping section entries. Across all image summaries, 30 images have failed-agent flags and 149 have inventory-disagreement flags; 11,858 entries are marked unresolved. These counts are automated signals, not a chemistry validation. Review results against the source images before use.

The delivery ZIP contains the manifest, aggregate exports, per-image final results and diagnostics, and the section manifests and section outputs. Source images remain in the original archive and the local images directory.
