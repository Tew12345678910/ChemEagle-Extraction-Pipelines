# ChemEagle Luna model comparison

Each arm used the same ten full article–SI pairs and hash-verified layouts. Luna ran in a later window using the same optimized research route. The text stages include the SI yield fallback. All scores use the frozen source audit.

| Setup | Median extraction time | Median text time | Exact SI yields | After offline normalization |
|---|---:|---:|---:|---:|
| Sol 6.2 across the pipeline | 3m 53s | 1m 18s | 48/66 | 48/66 |
| Sol 6.2 figures, Terra 6.1 text | 2m 57s | 0m 34s | 45/66 | 48/66 |
| Sol 6.2 figures, GPT-6 Luna text | 3m 11s | 0m 48s | 47/66 | 48/66 |

Luna text passed 4/4 negative controls and 9/11 other SI checks. It was faster than Sol throughout on 9/10 papers and faster than Terra text on 0/10.

| DOI | Sol throughout¹ | Terra text | Luna text | Luna exact SI yields |
|---|---:|---:|---:|---:|
| 10.1021/ol0707620 | 4m 02s | 2m 57s | 3m 25s | 4/4 |
| 10.1039/d5ra07245j | 3m 00s | 2m 42s | 2m 47s | — |
| 10.1039/d5ra09500j | 4m 22s | 3m 05s | 3m 15s | 24/24 |
| 10.1039/d5ra08010j | 4m 02s | 2m 53s | 3m 07s | 0/11 |
| 10.1039/d5ra05436b | 3m 24s | 2m 57s | 3m 31s | 7/7 |
| 10.1039/d6ra01853j | 7m 01s | 6m 24s | 6m 25s | 6/6 |
| 10.3762/bjoc.13.3 | 3m 43s | 2m 41s | 2m 58s | 3/3 |
| 10.3762/bjoc.13.26 | 3m 14s | 3m 03s | 3m 06s | 0/6 |
| 10.1039/d4ra09026h | 2m 39s | 2m 13s | 2m 22s | — |
| 10.1039/d3ra07750k | 6m 44s | 5m 28s | 5m 36s | 3/5 |

¹ Per-paper times are total extraction wall times. All three columns use Sol 6.2 for figures.

## All-Luna vision probe

On the original article and its publisher SI, the all-Luna run took 2m 07s. It matched 13/30 article yields, 0/2 exact structures with stereochemistry, and 4/4 SI yields. Reading explicit product identifiers from the free-text basis improves article yield binding to 30/30.
