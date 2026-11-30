# Fresh full-PDF comparison

All measured arms used GPT-6.2 Sol through CLIProxyAPI. Times below are extraction profile wall time. The tuned runs share the detected page regions. The original run rebuilds its crops from the same saved detections. Shared layout preparation and separate deterministic evidence replays are reported independently.

| Paper pair | Workflow | Extraction time | Input tokens | Output tokens | Full annotated records |
| --- | --- | ---: | ---: | ---: | ---: |
| d5ra07248d | Original ChemEagle | 1291.8s | 395,064 | 44,471 | 0/8 |
| d5ra07248d | Previous tuned cascade replay | 177.3s | 29,935 | 26,931 | 5/8 |
| d5ra07248d | Current Sol candidate | 167.1s | 29,794 | 25,891 | 5/8 |
| bjoc.21.43 | Original ChemEagle | 2456.4s | 703,631 | 83,420 | 0/14 |
| bjoc.21.43 | Previous tuned cascade replay | 397.4s | 215,762 | 31,948 | 13/14 |
| bjoc.21.43 | Current Sol candidate | 232.0s | 218,724 | 28,133 | 13/14 |

The deterministic SI evidence replay brought the original Sol candidate outputs to 22/22 on these already inspected pairs. These scores verify the SI fix against frozen references. The replay adds no provider tokens and is separate from the measured extraction rows.

The original route produced extraction output, but its records did not satisfy the strict printed row and product binding used by this audit. Its record score does not measure standalone yield transcription.

### Table-value alignment

An independent crop-and-condition alignment links all five original table records to their printed rows using coil volume, temperature, and residence time. Original ChemEagle copied **5/5 numerical yields** for the correct product and encoded **0/5 isolated-yield bases** and **0/5 printed row identifiers**. Both tuned runs copied the five numerical values, isolated bases and row identifiers. Alignment audit

Original ChemEagle's archived Table 1 crop for bjoc.21.43 contains **13/13** correct product/yield values in printed order, **0/13** typed NMR yield bases, and **0/13** explicit entry IDs. The full-document timing appears above. Second table alignment

### Matched totals

| Workflow | Extraction time | Input tokens | Output tokens | Full annotated records |
| --- | ---: | ---: | ---: | ---: |
| Original ChemEagle | 3748.2s | 1,098,695 | 127,891 | 0/22 |
| Previous tuned cascade replay | 574.7s | 245,697 | 58,879 | 18/22 |
| Current Sol candidate | 399.1s | 248,518 | 54,024 | 18/22 |

[Original and all tuned versions on the separate matched regression cohort](FULL-PDF-COMPARISON.md)
