"""Rescore saved predictions using the pinned upstream scorer, no inference."""
import importlib.util
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from efficient import atomic_json


def main():
    out = ROOT / 'benchmark-runs/visual-review-probe-2026-10-02'
    spec = importlib.util.spec_from_file_location('latest_upstream', out / 'upstream_evaluation.py')
    upstream = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(upstream)
    rows = json.loads(Path('/Users/mathus/Downloads/r_group_resolution_diagrams/GT4.json').read_text())
    gt = {r['file_name'].replace('10.1002:anie.202313578', '10.1002_anie.202313578'):
          {'reactions': list(r['detailed_reactions'].values())} for r in rows}
    images = json.loads((out / 'images.json').read_text())
    scores = {}
    paths = {'cloud': ROOT / 'benchmark-runs/cloud-current/aggregate.json',
             'optimized': ROOT / 'benchmark-runs/selective-review/gemini-selective/aggregate.json',
             'visual_review': out / 'aggregate.json'}
    for label, path in paths.items():
        if not path.exists():
            continue
        data = json.loads(path.read_text())
        if label == 'visual_review' and data.get('status') != 'completed':
            continue
        pred = {r['image']: r.get('result', {}).get('results', [{}])[0] for r in data['runs']}
        scores[label] = {'probe': upstream.score(pred, {n: gt[n] for n in images})}
        if label != 'visual_review':
            # Exactly the 73 attempted PNGs, retaining failed requests in recall.
            assert len(pred) == 73
            scores[label]['full_73'] = upstream.score(pred, {n: gt[n] for n in pred})
    atomic_json(out / 'upstream_scores.json', {
        'upstream_commit': '6fea3e1f1fcb54803471522b3327c6ef15a88063',
        'scorer_path': 'evaluation.py', 'scores': scores,
        'scope': 'Detailed GT4 reactions only; no generic template row. Uses current upstream exact reactant/product matching and role reconciliation. Does not prove these were the rules in Yufan email.',
    })
    for label, value in scores.items():
        for scope, s in value.items():
            print(label, scope, s['soft'])


if __name__ == '__main__':
    main()
