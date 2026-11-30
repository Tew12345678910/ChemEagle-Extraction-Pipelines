# ChemEagle product-label and record validation

**Decision: Hold the 100-paper run and database import.** Three source-linked SI yields are still missing, and recovered starting material is exported in the product field for five audited rows.

## Product-label fix

A recognized table outcome header is cleared from the compound label before registry reconciliation. The original model string is preserved in `label_rejected` for review. Replaying the original D4RA09026H Table 4 records cleared all 13 invalid labels and preserved all 13 yields and structures. The replay used identical stored records and made no model calls.

## Same two fresh article and supporting-PDF pairs

Both runs processed the same four PDFs covering 80 pages using GPT-6.2 Sol through CLIProxyAPI, four figure workers, four text workers and the same HPC4 layout bundles. The control restored the prior prompt and table logic. Trial order was reversed on the second pair. Reference answers were frozen before inference. Extraction wall time excludes the shared GPU layout and file transfer.

| Version | Extraction time | Model calls | Input tokens | Output tokens | Article outcomes | SI yields | Product connectivity | Checked article records | Figure errors |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Previous tuned cascade | 10m 33s | 53 | 97,868 | 82,001 | 19/24 | 1/4 | 10/10 | 13/18 | 0 |
| Label-corrected cascade | 10m 28s | 53 | 98,884 | 84,490 | 24/24 | 1/4 | 10/10 | 13/18 | 0 |

### What the full-record audit found

- D5RA05436B Table 1, page 2. The audited conditions include solvent, additive, catalyst, light, temperature and time. Identity checks include the printed product label and drawn connectivities. Rows marked no reaction are scored separately from a numeric zero. The audited supporting-info page lists 76%, 63%, and 66% for 3a, 3b and 3c. The corrected run did not return those three page-linked outcomes. [Published paper](https://pubs.rsc.org/en/content/articlehtml/2025/ra/d5ra05436b)
- D6RA01853J Table 2, page 3. The corrected run distinguished NMR and isolated yield values. It stored recovered starting material 6 as a product for each of the five rows. For example, 89% in entry 2 describes recovery of compound 6. The source gives the actual product 7 as trace. [Published paper](https://pubs.rsc.org/en/content/articlehtml/2026/ra/d6ra01853j)

Article outcomes score values with their source row and printed outcome column when applicable. Full-record checks also require the expected basis, conditions, identity and role fields where annotated. The role audit uses the frozen recovery-column references. Printed superscripts and the corresponding two ASCII footnote spellings in D5RA05436B were linked to their source rows. The source answers were unchanged. Only the selected rows and fields were scored. Connectivity excludes stereochemistry.

Historical version comparisons · Per-paper CSV · Frozen reference · Field-level audit · Original label regression
