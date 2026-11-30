"""Append the completed paired experiment to the existing report."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]


def section():
    result = json.loads((ROOT / 'benchmark-runs/model-only-fixed-sampling/summary.json').read_text())
    scores = result['scores']
    if len(scores) != 9:
        raise SystemExit('All nine paired configurations must finish before publishing')
    text = '''## Controlled model and reasoning comparison

Nine configurations were tested on 1-2 October 2026 in a fresh paired experiment on the same 12-image development subset (156 labelled reactions). Compare settings within this block; the values are not directly comparable to the 73-image rows above. Every scored configuration received one fresh attempt per image. DeepSeek underwent availability checks only. The historical rows include unequal retries, so they are configuration measurements rather than a clean causal comparison.

**Pipeline.** Deterministic RGB PNG resizing to a maximum side of 1,800 pixels; the same chemistry system prompt and user instruction plus one high-detail image; one HKUST chat-completion request; the unchanged JSON parser; RDKit validity flags without correction; and unchanged GT4 scoring. Only the requested model and reasoning setting differ. Temperature 1.0, top-p 0.95, the 16,384-token completion cap, 300-second timeout and four-worker runner are fixed. Configuration order rotates across images. No cache reuse, seeded output, retry, OCR, specialist extraction, review or fallback model is used. Source, ground-truth, prompt and prepared-image hashes are saved in the control manifest. Ground truth is never sent to a model. Earlier default-sampling probes are excluded.

| Configuration, requested reasoning | Success | Overlap F1 | Exact F1 | Mean seconds/image | Reference USD |
|---|---:|---:|---:|---:|---:|
'''
    names = {'gemini-3.7-flash': 'Gemini 3.7 Flash', 'moonshotai/kimi-k3': 'Kimi K3',
             'minimax/minimax-m3': 'MiniMax M3', 'qwen/qwen3.8-flash': 'Qwen 3.8 Flash service'}
    for s in scores.values():
        assert s['images'] == 12 and s['soft_match']['n_gt'] == 156
        model = s['config']['model']
        effort = s['config']['reasoning'] or 'default'
        if effort == 'none':
            effort = 'off'
        cost = f"{s['estimated_usd']:.3f}"
        if s['unknown_usage_calls'] == s['images']:
            cost = 'Unavailable'
        elif s['unknown_usage_calls']:
            cost = 'at least ' + cost
        text += (f"| {names[model]}, {effort} | {s['successful_images']}/12 | "
                 f"{s['soft_match']['f1']:.3f} | {s['exact_match']['f1']:.3f} | "
                 f"{s['mean_seconds']:.1f} | {cost} |\n")
    text+='| DeepSeek V4.1 Flash, high requested | Unavailable | Not scored | Not scored | Not measured | Not measured |\n'
    mismatches=[]
    for p in (ROOT/'benchmark-runs/model-only-fixed-sampling').glob('*/aggregate.json'):
        d=json.loads(p.read_text())
        if d['config']['reasoning']!='none':
            continue
        for r in d['runs']:
            meta=r.get('result',{}).get('meta',r.get('meta',{}))
            tokens=meta.get('usage',{}).get('completion_tokens_details',{}).get('reasoning_tokens',0)
            if tokens:
                mismatches.append((d['config']['model'],r['image'],tokens))
    if mismatches:
        counts={m:sum(row[0]==m for row in mismatches) for m,_,_ in mismatches}
        text+='\n**Reasoning-control anomaly.** Despite explicitly disabling reasoning, the provider reported nonzero reasoning tokens on '+', '.join(f'{n} {names[m]} request(s)' for m,n in counts.items())+'. These rows describe requested settings; an off-versus-high comparison cannot be treated as a clean model reasoning ablation for an affected service.\n'
    text += '''
Success means a parseable response, not chemically correct extraction. Failed requests contribute empty predictions while retaining all their ground truth in recall. Latency includes failures and client timeouts. Cost is for 12 images, using the original 1 October reference prices; an "at least" value is a lower bound because some failed calls returned no usage. The account balance delta can include other account activity. Capability probes are excluded from this table. This subset was used for development and is not held out; single runs do not establish statistical significance.

Overlap F1 uses one-to-one reaction matching with at least 0.5 SMILES-multiset Jaccard agreement on each of the reactant and product sides. Exact F1 requires complete multiset agreement on both sides. Both canonicalize SMILES, strip stereochemistry and retain the largest salt fragment; conditions are excluded. The scoring rules are identical for every configuration.

Reasoning labels describe what was requested through HKUST. The slash-named model route receives `reasoning.enabled=false` for off and `reasoning.effort=high` for high; Gemini receives `reasoning_effort`. The gateway does not guarantee that all effort levels are distinct for every model, or expose an echo of all upstream sampling settings. Seed is omitted for every model because there is no universal seed support across the selected providers. Internal image encoding, quantization, caching, model revisions and server load are outside our control. This compares hosted services under a fixed client pipeline; it does not isolate raw model weights.

[Kimi K3](https://huggingface.co/moonshotai/Kimi-K3) and [MiniMax M3](https://huggingface.co/MiniMaxAI/MiniMax-M3) have published multimodal weights. MiniMax documents enabled, adaptive and disabled thinking modes rather than a native high effort tier; its high row is a generic gateway request. These tests use hosted endpoints; weights were not run locally. The Qwen Flash service remains labelled separately because its exact weights were not verified.

**DeepSeek availability checks.** The same image, prompt and budget were sent through HKUST to DeepSeek V4 Flash and Pro with off/high settings, and to dated variants with high requested. Flash returned HTTP 404; Pro returned HTTP 404/429; dated Flash-0731 and Pro-0813 returned HTTP 404. The current multimodal `deepseek/deepseek-v4.1-flash` returned HTTP 403. [DeepSeek V4.1 Flash has published vision weights](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash), but this account could not access that endpoint. These are routing/access failures, not F1 measurements. No OCR or another vision model was inserted. Request-level evidence is saved in the capability-probe artifact.

'''
    return text


def update(text):
    heading = '## Controlled model and reasoning comparison\n'
    boundary = '## Scope and limitations\n'
    if heading in text:
        start = text.index(heading)
        stop = text.index(boundary, start)
        text = text[:start] + text[stop:]
    assert text.count(boundary) == 1
    text=text.replace('| Configuration | Success | Overlap F1 |',
                      '| Configuration, requested settings | Success | Overlap F1 |',1)
    return text.replace(boundary, section() + boundary, 1)


def main():
    path = ROOT / 'reports/cost_optimization_2026-10-01.md'
    path.write_text(update(path.read_text()))


if __name__ == '__main__':
    main()
