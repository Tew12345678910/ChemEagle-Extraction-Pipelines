# Verification of all earlier CPA PDFs

The inventory accounts for **210/210 original physical PDFs**. This pass completed 173 source reviews; 37 earlier source reviews are inherited. The files have 210 distinct SHA256 hashes. A further 9 supplementary source files are inherited in the combined source manifest. A file is not necessarily a distinct experimental paper: this collection contains combined main/SI files, corrections, reviews, methodological accounts, analytical/materials studies and original synthesis papers.

The source review now covers all **2,083 original extracted row identifiers**. The primary isolated-yield dataset has grown from **614 to 736 full molecular records** (122 added in this pass), across 27 publication groups and 18 saved broad reaction-family labels. The structured all-bases set has 913 rows; it preserves secondary measurement and endpoint types separately.

**These are source and molecular checks by AI agents, not human expert acceptance. No model was retrained and no new accuracy result is claimed.** Physical-file coverage means each file has an explicit review decision and stated review scope; it does not mean every chemical graph or every supplemental source available elsewhere has been resolved.

## Deliverables

- PDF-by-PDF coverage: all 210 supplied files, hashes, physical page counts, source category, review links and limitations.
- Primary isolated-yield CSV and lossless JSONL: complete saved molecular inputs and intended target, measured isolated yield, source evidence and missing-condition flags.
- Structured all-bases dataset: primary plus explicitly retained secondary endpoints.
- New source observations CSV: 7,216 source-review reports in this pass, including 6,702 identifiers absent from the previous master.
- Full review ledger: 8,793 current decisions, with original reviewer fields and earlier decisions preserved.
- Expanded master corpus: 8,793 reports; original 2,091 master rows are retained, with new review/eligibility fields in a separate namespace.
- Optional targeted SI exports: further recovery leads; none are required to finish accounting for the supplied 210 PDFs.
- Validation receipt, machine-readable counts and publication aliases.

Counts above describe **reports/endpoints, not independent experiments**. A combined-isomer total, its separately isolated products, an assay yield and an isolated yield can share one experiment. Repetitions are marked; unresolved identities are held. A publication alias map groups a retracted/replaced article with its corrected replacement for future evaluation.

## Newly admitted primary records

| DOI | Saved reaction family | New records |
|---|---|---:|
| 10.1021/acs.joc.3c01929 | intramolecular oxetane aminolysis | 23 |
| 10.1038/s41467-024-49435-2 | epoxidation | 15 |
| 10.1039/c9ra04768a | Friedel Crafts | 19 |
| 10.1039/d3sc01656k | hydantoin formation | 22 |
| 10.1039/d6sc04100k | CPA enantioconvergent amination of sulfonium salts | 26 |
| 10.3390/molecules30142928 | three component Mannich | 17 |

Each new admitted row has a numerical isolated-yield label, complete source-checked constitutional reactant/catalyst/product graphs, and available planned recipe context. Missing fields remain null. Required co-catalysts, salts, reagents and conditions are retained when specified. Catalyst axial descriptors remain separate where the source supplies them; an unsupported stereochemical SMILES tag is not invented. Intended products pool isolated enantiomers; measured ee is not a prediction input.

The original 614 primary rows and 791 all-bases rows are inherited unchanged. Primary does not mean all planned fields are known; documented unknowns remain. Full graph parser checks support the source comparison but do not establish source identity by themselves.

## What the wider review caught

- Main-plus-SI files can contain substantial experimental sections after spectral pages. They were inspected as combined documents rather than classified from titles or the first page.
- Conversion, NMR/GC/HPLC assay yields, recovered starting material, crystallization recovery, selectivity, quantum yields, combined products and multistep yields remain distinct. NR, trace, missing and censored bounds are never silently replaced with point zeros.
- Explicitly separated products retain their own isolated endpoints; a crude diastereomer ratio is never multiplied by a combined yield to manufacture a product yield.
- Photo/reagent addition followed by a deliberate second treatment is preserved as a staged endpoint. A spontaneous cascade under one defined recipe is a different case.
- Figure/prose, isolated mass/scale and recipe conflicts are retained. Four benzoxazepine rows with complete graphs were held when their printed mass, scale and yield disagreed. Examples include the benzoxazepine catalyst-screen value 81 versus 85, cardenolide alpha-13a 11 versus 8, heteracalixarene competing-product 49 versus 55, and isotope-annulation 16 versus 24-hour instructions.
- The supplied correction restores omitted product drawings in the earlier atroposelective arylpyrrole paper. The indolizine retract/republication corrects product attachment position; the notice is not a new experiment. Their linkage is saved in the publication notice records.

## Current-pass review decisions

| Source decision | Reports |
|---|---:|
| accepted_primary | 122 |
| duplicate | 156 |
| duplicate_source_report | 55 |
| non_target_endpoint | 19 |
| source_yield_conflict_hold | 1 |
| unresolved | 27 |
| unresolved_source_conflict | 5 |
| verified_label_graph_hold | 1,384 |
| verified_label_structure_held | 4,243 |
| verified_literature_repeat | 1 |
| verified_missing_yield_hold | 1 |
| verified_non_target | 1,176 |
| verified_source_repeat | 26 |

Status labels retain differences in the original review schemas. In particular, a label/graph hold is **not** an admitted training record. A held row may have a clearly printed yield while still lacking a reliable graph, isolation basis, complete catalyst formulation, recipe assignment or resolved source conflict. Non-CPA comparator chemistry remains available in the catalog.

## Verification and reproducibility

Independent AI-agent peer checks were completed for the new molecular batches; see root cross-checks and the linked batch peer reviews. Five low-resolution draft benzoxazepine substituent readings were corrected against a 300 dpi enlargement and Methods before final release. These were draft transcription errors, not publication errors.

The integration script checks all original PDF hashes, unique identifiers, metadata/ledger counts, physical page bounds, evidence-file existence, new graph validity and eligibility gates. The prior release hash manifest is checked unchanged. The final validation also checks original master fields remain identical and every original row has a source decision. Source images were visually compared by the assigned agents at the pages listed in their paper reviews; rendering a page is not itself claimed as inspection.



No train/test split or fitted model from the previous work is replaced. Future fitting must freeze publication/duplicate groups and respect measurement basis, staged endpoints, intended-product origin and planned-input constraints in the copied model-input contract. More source observations alone are not evidence of improved held-out prediction.
