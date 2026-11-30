# ChemEagle on HKUST HPC4

The benchmark used the same 8-page article and 59-page supporting PDF, d5ra09500j, as the Mac optimized-route run. Both uploads passed SHA-256 verification. The GPU extraction ran through a loopback service in Slurm job 2389661, with no laptop relay and no hosted inference.

| Metric | Mac with hosted GPT‑6.2 Sol | HPC4 RTX 5880 with local Qwen2-VL-2B-Instruct |
|---|---:|---:|
| Fresh layout, detector already loaded | 15m 44s | 1m 08s |
| Extract with cached detections | 16m 07s | 52m 20s |
| Fresh-input pipeline time estimated from measured stages | 31m 07s | 52m 54s |
| Annotated article yields recovered | 33/33 | 0/33 |
| Annotated supporting-info yields recovered | 24/24 | 24/24 |
| Figure errors | 0/89 | 27/89 |
| Model calls | 97 | 97 |

The fresh-input estimate replaces the cached PDF preparation stage with the independently measured fresh GPU or CPU layout stage. It includes 17.5s of GPU detector initialization and excludes model setup, upload, queue time, and manual gaps. The two HPC4 jobs spent 54m 04s combined in Slurm, including both jobs' setup and duplicated cached PDF preparation. The layout job queued for 15s and the completed extraction job for 27s. Raw detection boxes and labels exactly matched the Mac on all 67 pages.

The local model generated 229,425 output tokens. Twenty-five calls reached its 8,192-token output cap and consumed 45m 35s combined, about 87% of measured extraction time. Those generated responses exceeded the parser limit. Two other crops produced invalid JSON. The local text parser already recovered all 24 annotated supporting-info yields before model inference. Article coverage was 0/33 under both the printed-region and geometry-based scoring rules. This paper's annotations measure source-matched yields. Molecular structure and stereochemistry were outside the score.

The GPU compute node reached HKUST GenAI, which returned insufficient credit for a completion. Its model list omitted GPT‑6.2 Sol. Direct OpenAI access returned an unsupported-region response. The extraction comparison therefore changes the model as well as the execution setup. The layout comparison uses the same detector and source files.

Machine-readable score · Scored claims · Layout comparison · Local model log · Run receipt
