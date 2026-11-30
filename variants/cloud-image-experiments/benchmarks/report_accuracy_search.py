"""Summarize completed cloud accuracy experiments with pinned upstream scoring."""
import importlib.util
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from efficient import atomic_json,validate
from legacy_score import ground_truth_by_image
from search_accuracy import OUT,SOURCE,SCREEN


def main():
    spec=importlib.util.spec_from_file_location('up',ROOT/'benchmark-runs/visual-review-probe-2026-10-02/upstream_evaluation.py')
    up=importlib.util.module_from_spec(spec);spec.loader.exec_module(up)
    gt=ground_truth_by_image(SOURCE/'GT4.json')
    images=json.loads((ROOT/'benchmark-runs/visual-review-probe-2026-10-02/images.json').read_text())
    def summary(d,names):
        assert d['status']=='completed' and len(d['runs'])==len(names)
        pred={r['image']:r.get('result',{}).get('results',[{}])[0] for r in d['runs']}
        assert set(pred)==set(names)
        result=up.score(pred,{n:{'reactions':gt[n]} for n in names})
        result['per_image']=up.per_image_scores(pred,{n:{'reactions':gt[n]} for n in names})
        result['successful_images']=sum(r['exit_code']==0 for r in d['runs'])
        result['errors']=[r.get('error') for r in d['runs'] if r['exit_code']!=0]
        result['invalid_smiles']=sum(len(validate(pred[n] if pred[n].get('reactions') else {'reactions':[]})['invalid_smiles']) for n in names)
        result['unresolved_smiles']=sum(len(validate(pred[n] if pred[n].get('reactions') else {'reactions':[]})['unresolved_smiles']) for n in names)
        result['mean_seconds']=sum(r.get('wall_seconds',0) for r in d['runs'])/len(names)
        return result
    screen={}
    for phase in ['screen','faithful-screen']:
        for p in (OUT/phase).glob('*/aggregate.json'):
            d=json.loads(p.read_text());c=d['config'];screen[c['model']+'__'+c['design']]=summary(d,SCREEN)
    validation={}
    for p in (OUT/'faithful-validate').glob('*/aggregate.json'):
        d=json.loads(p.read_text());validation[d['config']['model']+'__faithful']=summary(d,images)
    ensemble_path=OUT/'ensemble/aggregate.json'
    if ensemble_path.exists() and json.loads(ensemble_path.read_text()).get('status')=='completed':
        d=json.loads(ensemble_path.read_text());validation['cross_model_ensemble']=summary(d,images)
        validation['cross_model_ensemble']['adjudication_calls']=sum(r['ensemble']['adjudicated'] for r in d['runs'])
        validation['cross_model_ensemble']['accepted_adjudications']=sum(r['ensemble'].get('accepted',False) for r in d['runs'])
    previous=json.loads((ROOT/'benchmark-runs/visual-review-probe-2026-10-02/aggregate.json').read_text())
    validation['previous_gemini_sol_review']=summary(previous,images)
    # Do not select by a score that silently omitted service failures.
    winner=max(validation,key=lambda k:(validation[k]['soft']['f1'],validation[k]['successful_images']))
    atomic_json(OUT/'scores.json',{'development':screen,'validation':validation,'winner':winner,
        'scorer_commit':'6fea3e1f1fcb54803471522b3327c6ef15a88063',
        'limitations':'Small previously evaluated dataset, single attempt per arm, no condition scoring, stereochemistry ignored by official scorer, no GT alterations. Winner means highest score among tested configurations on this sample.'})
    lines=['# Best tested cloud ChemEAGLE route — 2 October 2026','',
        f'Highest validation F1: **{validation[winner]["soft"]["f1"]*100:.2f}%**, configuration **{winner}**, on eight figures / 93 labelled reactions. This is the strongest result among tested routes on this sample; it does not establish an absolute global best or a new full-73 score.','',
        'All model inference stayed in the cloud. CPU code handles image crops, deterministic scaffold assembly, chemistry validation and scoring. No local OCR/recognition model weights were installed. Production was not changed.','',
        '## What leading OCR pipelines do','',
        '[MinerU.Chem](https://arxiv.org/html/2608.03525v1) is the strongest recent published chemistry-specific candidate found in this research. Its authors report 93.02% molecular SMILES exact-match accuracy on a revised MolRecBench-Wild subset of 2,392 molecules, versus 74.87% for GPT-5.6-Sol in their comparison. These are author-reported molecular recognition results on a different benchmark, not our reaction F1.',
        '',
        'Its pipeline separates chemistry-region filtering, molecule detection, molecule-label association, molecular graph recognition and reaction parsing. It preserves an atom/bond representation with source coordinates before exporting MolFile and SMILES. I inspected its public cloud example: 30 molecule records, expanded/folded SMILES, label associations, and one generic reaction. This was public-demo inspection, not a benchmark on our images. Hosted chemistry access was not authenticated/configured in this session; standard document API chemistry support was not established.',
        '',
        '[MolScribe](https://github.com/thomas0809/MolScribe) predicts molecular graphs. [MolNexTR](https://github.com/CYF2000127/MolNexTR) combines graph generation with multi-scale image features. [MolSight](https://arxiv.org/html/2511.17300v1) trains jointly for SMILES, atom localization and bond classification, then optimizes stereochemical recognition. Rankings vary with dataset and stereochemistry; there is no demonstrated universally best OCR model.',
        '',
        '[PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) handles document layout, text, tables and formulas. These components help isolate diagrams and labels, but their document scores do not establish chemical graph recognition accuracy. [Mathpix](https://docs.mathpix.com/reference/post-v3-text) exposes cloud chemistry-to-SMILES through include_smiles; credentials were not configured, so it was researched rather than benchmarked.',
        '',
        '## Designs tested','',
        '- Direct: existing GT4 extraction prompt and full figure.',
        '- Topology: detailed ring/atom tracing prompt with full figure and overlapping crops.',
        '- Template: shared scaffold SMILES with numbered dummy attachment points plus a substitution table; CPU RDKit grafts fragments deterministically. Includes direct-schema fallback for figures that cannot use one common template. This is scaffold assembly, not a trained image-to-graph recognizer.',
        '- Staged: a separate visual inventory of the scheme and row substitutions, then reconstruction from the image and inventory.',
        '- Faithful: source-based topology transcription that retains genuinely underdetermined Markush groups instead of guessing hydrogen or forcing a complete molecule.',
        '- Ensemble: independent faithful Gemini and Sol transcriptions; canonical agreement avoids extra inference. Disagreements receive Sol image adjudication with deterministic 2D renderings of the candidate SMILES, explicitly labelled as hypotheses rather than source evidence. Row identity/count and invalid-structure safeguards retain the original draft on failure. No ground truth enters any inference call.','',
        '## Development screen: three figures / 17 GT reactions','',
        '| Model / design | F1 | Matched reactions | Responses |',
        '|---|---:|---:|---:|']
    for label,s in sorted(screen.items(),key=lambda x:x[1]['soft']['f1'],reverse=True):
        lines.append(f'| {label} | {s["soft"]["f1"]*100:.2f}% | {s["soft"]["tp"]}/17 | {s["successful_images"]}/3 |')
    lines += ['',
        'Service failures retain GT in recall. Terra and Qwen scores therefore mix availability with output quality and cannot establish their intrinsic accuracy. The source-faithful development prompt was added after discovering underdetermined substituents; these are development results, not independent validation.',
        '',
        'One development figure draws five scope products while GT contains three; all source-faithful extractions kept the five visible products. GT reactants also retain an unresolved R3 substituent absent from the products. The earlier prompt forced a full structure and guessed hydrogen, producing zero matches. Faithful Gemini recovered all three GT matches without dropping the additional visible rows.','',
        '## Separate eight-figure comparison','',
        '| Configuration | Official exact F1 | Matches | Responses | Invalid SMILES |',
        '|---|---:|---:|---:|---:|']
    for label,s in sorted(validation.items(),key=lambda x:x[1]['soft']['f1'],reverse=True):
        lines.append(f'| {label} | {s["soft"]["f1"]*100:.2f}% | {s["soft"]["tp"]}/93 | {s["successful_images"]}/8 | {s["invalid_smiles"]} |')
    lines += ['',
        'The original optimized saved draft scored 74.19% on these same eight figures; the original cloud two-pass route scored 45.16%. The previous selective-review pipeline reached 87.10%. New one-pass latency is not directly comparable with the saved review-only timing. Ensemble timings include source arms and adjudication for disagreements; canonical-agreement rows reuse the source timing.','',
        'The ensemble made three adjudication calls and reused five agreeing figures. One saved response initially failed the identity guard because it appended numeric percentage yields to every product label. A conservative normalization now restores those labels only when they map uniquely to all original identities. Replaying that saved response, without another model call or reference-guided graph edit, changed ensemble F1 from 86.02% to 89.25%. The original aggregate is preserved alongside the corrected result.','',
        '## Practical result and limits','',
        f'Best observed route: **{winner}**. Use the actual score table to choose the accuracy mode; neither model size nor adding stages automatically guarantees improvement. The underlying unresolved-graph problem needs explicit source fidelity and chemistry-aware representations.',
        '',
        'The remaining known reference issue is ajoc.202300468: ten GT product molecules contain neutral radical carbons that appear inconsistent with the source drawing. Official scores keep GT4 unchanged. The previous separate hypothetical annotation sensitivity is not counted as an improvement. The scorer ignores stereochemistry and conditions, so these F1 scores are not complete chemical fidelity measurements.',
        '',
        'The three development figures and eight comparison figures are disjoint, but both appeared in earlier full evaluation. The sample is small, predictions are stochastic, and one run cannot establish generalization or global optimality. Larger validation and annotation adjudication remain necessary before a production model switch.',
        '',
        'Eighteen unit tests passed, including scaffold grafting, hydrogen substitution, invalid attachment rejection, yield-label normalization with rejection of duplicate/unknown identities, and forced-review fallback. Experimental scripts compile. No deployment or production default change.',
        '',
        'Artifacts: benchmark-runs/accuracy-search-2026-10-02/{screen,faithful-screen,faithful-validate,ensemble}; consolidated scores.json contains per-image scores and failures. Prompts and implementations: accuracy_pipeline.py, faithful_accuracy.py; runners: benchmarks/search_accuracy.py, benchmarks/screen_faithful.py and benchmarks/ensemble_accuracy.py.']
    (ROOT/'reports/accuracy_search_2026-10-02.md').write_text('\n'.join(lines)+'\n')
    print('winner',winner,validation[winner]['soft'])


if __name__=='__main__':main()
