# Optimized PDF extraction test set

Use two sets for changes to the cascade route. The regression set covers known
failures and stays available during development. The release set uses unseen
article and supporting information (SI) pairs. Freeze the PDFs, reference
answers, and scoring rules before running either route on the release set.

## Regression cases

Run the repository checks with `python -m pytest -q`. The examples below also
identify published source cases to replay. Page numbers count from the start of
each PDF.

| Case | Source or fixture | Pass criterion |
| --- | --- | --- |
| Inline SI yield | `test_inline_si_yields_bind_bold_compound_labels_and_allow_wrapped_yield` | Keep the printed label and exact value when the heading or yield wraps. Retain an inequality or an explicit isolation basis. |
| SI yield in characterization prose | D5RA05436B, SI p. 4 | Find **3a 76%, 3b 63%, and 3c 66%**, each with an SI page and a quote. A yield observation can stand alone when the source does not identify all reaction participants. |
| SI product amount followed by an unlabeled percentage | 10.3762/bjoc.10.102, SI file 1, p. 2 | Read **8, 99%** from the same product clause as the mass and amount. Retain the nearby purification text as evidence for the isolated basis. Exclude ee and hypothetical outcomes. |
| Nearby prose that does not establish a yield | `test_si_prose_binds_label_yield_and_page_without_creating_a_reaction` | Reject ee, hypothetical outcomes, and unrelated percentages. A line wrap can link adjacent text in the same clause. |
| SI heading and mixture | `test_collect_si_yields_keeps_explicit_mixtures_and_requires_source_labels` | Keep the yield and heading page when they span a page break. A joint yield for 3a/3b remains a single observation with both labels. |
| SI yield under a cross-referenced heading | 10.3762/bjoc.13.3, SI p. 4–5 | Match compound identifiers exactly. Keep 3b at 30% isolated and 3c at 70% isolated. Keep the 5b 37% NMR and 62% isolated yields with their different source pages and conditions. Link unambiguous product structures with their provenance. |
| SI yield stated with mass and amount | D5RA07248D, SI p. 9, and 10.3762/bjoc.21.43, SI p. 4 | Recover product labels 11, 12, 13, and 7e from adjacent headings or procedure text. Preserve the printed amounts and isolation basis without inventing a basis for 7e. |
| SI combined yields and article recovery | 10.3762/bjoc.9.256, article p. 3 and SI p. 2–5 | Keep one observation for each combined product yield. Distinguish printed zero, unreported yield, and recovered starting material in the article table. |
| Repeated recovery and SI measurements | 10.3762/bjoc.9.256, article p. 3 and SI p. 2 | Keep the single printed recovery when one table row yields separate product records. Attach a repeated SI yield to its matching text reaction only when the source occurrence is unambiguous. |
| Image-only SI procedure | Raster copy of 10.3762/bjoc.13.3, SI p. 4 | With `--scan-page-fallback`, route an image-only page with no detected crop to the vision model and preserve the original physical page and product labels. |
| NMR mentioned in a reaction table | `test_table_with_yield_header_stays_eligible_even_when_caption_mentions_nmr` | Route the outcome table to extraction and retain the row, value, and measurement basis. |
| Spectral-only region and mixed page | `test_si_spectrum_screen_requires_a_heading_and_checks_the_whole_page` and `test_si_plot_axis_screen_keeps_mixed_pages_and_uses_crop_evidence` | Skip pure spectra without suppressing the reaction evidence on mixed pages. |
| Outcome header used as a label | D4RA09026H, Table 4 | Clear all 13 copied headers and preserve each yield and structure. Preserve genuine compound identifiers. |
| Recovered starting material | D6RA01853J, Table 2, article p. 3 | Record all five recoveries of **6** under `role: recovery` and keep **6** out of products. Entry 2 has trace product **7** and 89% recovery. Entry 5 has 90% NMR yield and 79% isolated yield for **7**, with zero recovery. A product yield based on recovered starting material stays a product yield. |
| Row and column binding | D5RA05436B, Table 1, and table-binding fixtures in `tests/test_pdf_targeted.py` | Match entry and row variant, reactant and product roles, individual versus combined yields, and printed conditions. Keep zero, trace, inequalities, ranges and no reaction distinct. Resolve footnote markers against the source. |
| Shared table reactants | 10.3762/bjoc.13.3, Table 1, article p. 3 | Carry the shared coupling partners into all 14 rows, preserving salt forms and stereochemistry. Encode activating agents as conditions and preserve the absence of an additive in entry 1. |
| Evidence and failure handling | PDF layout and targeted extraction tests | Match each fact to its PDF, page, and region or quote. Reject stale layout bundles or mismatched PDF hashes. Mark unusable model responses as failures after the bounded retry. |

The frozen two-pair audit measures 24 article outcomes, 4 SI outcomes, 10
product-connectivity checks, and 18 article rows against their annotated fields.
A replay of the existing outputs with new parsing and normalization is
regression evidence. A new request for an already inspected crop also belongs
to the regression set.

Use `--si-procedure-quantities` to test the extended native SI parser and
`--si-text-fallback` to test source-validated model extraction from remaining
yield lines. Record the extra text-model calls separately from crop extraction.

## Release gate on unseen PDFs

- [ ] Include article and SI pairs with native text, scans, wrapped procedures,
  dense and mixed-product tables, NMR yields, recovery columns, and pages with
  both spectra and reaction content. Record the coverage before extraction.
- [ ] Verify the reference inventory against each full source. Include every
  outcome in the audited regions and audit all emitted records in those regions
  for duplicates, unsupported records, and wrong source links.
- [ ] Report exact-record matches and field counts. A full match requires the
  source location, row and variant, labels and roles, outcomes and bases,
  conditions, and expected identities. Score connectivity and stereochemistry
  separately when both are available. Mark unresolved fields for review.
- [ ] Replay the original ChemEagle PDF route, the previous tuned cascade, and
  the candidate on the same source pairs. Use the same layout inputs where
  supported. Record model, settings, worker counts, completion and failure
  counts, calls, input and output tokens, and total wall time. Break out layout,
  transfer and extraction time so shared preparation and caching are visible.
- [ ] Pass every known regression and every checked release record. Any missing,
  extra, duplicated, misattributed or incorrect audited record blocks promotion.
  Report denominators and unresolved fields with the results. Use the matched
  speed and token measurements to decide whether to promote the candidate.
- [ ] Before importing a batch, confirm the run completed, dry-run the database
  mapping, and verify that import and readback preserve the typed recovery and
  source evidence without duplicate rows when repeated.
