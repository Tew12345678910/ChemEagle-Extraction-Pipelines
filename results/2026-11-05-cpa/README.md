# Asymmetric CPA catalysis extraction

Current workflow: **standard ChemEAGLE molecular models on HKUST HPC, guided by GPT-6.1 Terra**. Terra does not generate molecular strings. All 210 PDFs and 2,405 physical pages, including embedded supporting information, are selected. The extraction uses cached VisualHeist, corefdet, RxnIM and MolNexTR weights without HKUST API requests. Four 16-CPU Slurm workers are used because GPU queue estimates are delayed.

## Current outputs

- `molecular_tools/full-corpus/guide-manifest.jsonl`: active210-PDF inventory, guide hashes and all-page selections.
- `molecular-vision/{paper_id}/`: page layout checkpoints, original crops, raw standard model outputs, figure summaries and provenance.
- `molecular-vision/exports/`: combined molecular candidate table and coverage report, when generated. A candidate is not an accepted whole molecule or experiment.
- `terra-extraction/`: earlier direct source readings, condition notes and review guidance. These do not replace the standard molecular output.
- `run-metadata.json`: workflow, source/model revisions, job IDs and progress.

The CPU crop and selected-page layout tests passed. Full-corpus completion must be read from the active-manifest coverage report; preparing source text or guides is not molecular extraction. Empty figure detections do not establish absence of experiments. Model SMILES may be fragments, R-group templates, incomplete or chemically incorrect even when RDKit accepts them. Connectivity, stereochemistry, catalyst identity and reaction association need review against the source.

## Execution and provenance

Official source snapshot: `CYF2000127/ChemEagle` commit `479e81232ded6bd11dbcbc934fec27a7b9e19e1b`. Standard molecular checkpoints: `CYF200127/ChemEAGLEModel` revision `cb7ab57a651a8305e64565b91176a8bc2c8ce259`. The source snapshot is unchanged; orchestration wrappers are in `molecular_tools/`.



## Earlier workflows

`README-legacy-workflows.md` preserves the earlier workflow description. The prior hybrid HKUST pipeline produced three complete PDFs,94 upstream reaction candidates and72 specific condition rows. The later Terra source-reading notes are separate guidance. The old API-dependent pending jobs were cancelled when this workflow replaced them. API credit remains exhausted; no old resume instruction should be acted on automatically.

Use `read_log.py` for bounded, redacted Slurm log tails. Keep all candidates marked as unreviewed until source and molecular validation are complete.

## Conversion safeguard

Remaining array tasks use the original MolNexTR graph converter in a reused, freshly spawned chemistry worker, with a 90-second bound per graph. A Slurm replay of 59 saved model graphs matched all original conversion tuples exactly. The molecular decoder and weights are unchanged. Every conversion retains a graph audit; unresolved results are explicitly flagged. This validates implementation behavior on the checked graphs, not chemical correctness across the corpus.
