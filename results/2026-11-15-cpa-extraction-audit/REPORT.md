# CPA extraction audit and held-out paper evaluation

15 November 2026

The audit identified **305 usable CPA enantioselectivity records from 11 papers** among the 2,083 extracted rows. These brought the model dataset from 403 to **708 records across 29 literature references and 27 publication families**. Across all held-out families, adding the records changed the mean absolute error from 25.10 to 23.90 ee percentage points. The overall improvement remains uncertain. The largest observed gain was on the newly curated publications.

## Extraction audit

Every input row received a disposition. Initial screening recognized 1,634 point ee candidates and 278 exact enantiomeric-ratio candidates across the entire mixed extraction, before source, catalyst and chemistry checks. Candidate counts include repeats and out-of-scope rows. The 305 admissions are source-checked records for the existing model and a lower bound on what a fuller primary-source review might recover.

| Row disposition | Count |
|---|---:|
| Admitted with checked reaction inputs, catalyst and source ee | 305 |
| Numeric candidates still awaiting primary structure or row checks | 650 |
| Source scope or model representation unresolved, including dual and immobilized catalysis | 870 |
| Controls or unresolved catalyst identity | 109 |
| Downstream application needs step-level source checking | 64 |
| Other missing, ambiguous or censored outcomes | 55 |
| Unresolved graph or condition in source-reviewed candidates | 10 |
| Repeated or probably repeated results | 9 |
| Rows from the MATEO compilation already represented in the original model sources | 11 |
| **Total** | **2,083** |

The scope policy covers 54 extraction papers. The current learner represents molecular CPA with up to two input graphs and a solvent graph. It can accommodate intramolecular reactions using an empty second role and has limited support for multistage conditions. I held dual catalyst or immobilized systems that lack an adequate representation for this model. The ledger distinguishes these from the 650 numeric candidates within the modeled scope whose source or structure links remain unresolved.

Admission used source table/scheme entries and footnotes, ChemEAGLE graphs, and deterministic substitutions where the paper explicitly defines the variable groups. I checked original source PDFs for accepted table blocks and spot-checked rendered canonical structures from each accepted paper. Numeric labels included 64 points that were missing from the original normalized numeric ee column. As examples, 30 values in the allenamide paper were recovered by reading the source field against the primary tables and schemes, and repeated optimized conditions in the cycloaddition tables were counted once. Explicitly reported zero ee was retained when the target product was measured. Bounds, mixed endpoints and rereported values stayed out of point regression.

The catalyst graph describes connectivity. Handedness is retained when the source specifies it. The existing model uses magnitude of ee and does not predict absolute product configuration. Temperature ranges and multistage programs are kept as source text rather than assigning an unreported scalar. Some photographed structures were fragments or disconnected artifacts. Supported connected graph inputs came from visually checked ChemEAGLE identifiers or deterministic source-specified reconstruction. PubChem supplied the parent SPINOL and 1-bromopyrene connectivity used to check two scaffold constructions. [SPINOL](https://pubchem.ncbi.nlm.nih.gov/compound/11379759) · [1-Bromopyrene](https://pubchem.ncbi.nlm.nih.gov/compound/159627)

## Cross-paper validation

Each comparison predicts exactly the same rows in the before and after columns. Errors average within publication family and then across families. All models see zero outcomes from the held-out families. The original strict 305-query benchmark reproduced prior predictions exactly before the new training data were added. In the expanded test I used the previously fixed fingerprint SVR and the existing 403-record family's fold assignments, assigning each new paper wholly to one fold. The 403-record input is the preserved version with the earlier Mannich source corrections.

| Held-out set | Queries / families | Before | With extraction | Median with extraction | 95% resampling interval for change |
|---|---:|---:|---:|---:|---:|
| Original strict benchmark | 305 / 8 | 26.17 | 24.45 | 24.38 | −4.61 to +0.78 |
| Previous 403-record benchmark | 403 / 16 | 24.74 | 25.91 | 30.01 | −1.81 to +3.40 |
| Newly admitted extraction papers | 305 / 11 | 25.64 | 20.98 | 23.79 | −9.47 to −0.37 |
| Expanded benchmark | 708 / 27 | 25.10 | 23.90 | 27.48 | −3.99 to +1.25 |

All scores are mean absolute errors in ee percentage points. The before and after comparison in each row uses the same modeling method. The strict benchmark uses the original saved per-fold configuration. The expanded benchmark uses the fixed legacy SVR. Intervals resample entire held-out publication families and condition on these retrospective predictions. Neither the extraction subset nor the full-data fit has an independent prospective test. The improvement in the new-paper slice is specific to the set of source-resolved papers in this batch. No evidence of broad improvement against the median on the strict historical benchmark emerged.

The new 708-row model is saved as an additional research candidate. The 403-record dataset is reproduced exactly as the unchanged prefix of the expanded dataset.

## Reproduce or inspect

- Row dispositions in CSV, numerical summary, and admitted rows.
- Expanded 708 records, new model, held-out metrics, and row predictions.
- Structure provenance and example structures checked against the source.
- Preparation, held-out evaluation and model fit, and verification. The existing environment is `../2026-11-08-ee-alternatives/.venv/bin/python`. The standard library can run `verify.py`.

Validation reconciled every raw row with one audit disposition, reproduced the historical 305 predictions, checked fold assignments and target values, independently recomputed the reported means, and reloaded the serialized model. It establishes the counts and test results for the admitted records. It does not certify the unresolved remainder.
