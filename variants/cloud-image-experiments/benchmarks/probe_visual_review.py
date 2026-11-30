"""Paired review ablation on eight fixed figures outside the earlier dev probe.

Reuse saved drafts to isolate review; never send ground truth to the provider.
Syntax-valid structures can still contradict the drawing, so review every draft.
"""
import argparse
import copy
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import dotenv_values
import requests
from efficient import BASE_URL, atomic_json, validate
from efficient_review import refine, REVIEW_PROMPT
from legacy_score import ground_truth_by_image
from report_efficient import describe


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--env-file', type=Path, required=True)
    p.add_argument('--max-spend-hkd', type=float, default=15)
    a = p.parse_args()
    if a.max_spend_hkd <= 0:
        raise SystemExit('Positive spend checkpoint required')
    key = dotenv_values(a.env_file).get('NEW_API_KEY') or dotenv_values(a.env_file).get('API_KEY')
    if not key:
        raise SystemExit('No HKUST key configured')
    output = ROOT / 'benchmark-runs/visual-review-probe-2026-10-02'
    images = json.loads((output / 'images.json').read_text())
    old = json.loads((ROOT / 'reports/probe_manifest.json').read_text())
    assert len(images) == 8 and not set(images).intersection(old)
    source = Path('/Users/mathus/Downloads/r_group_resolution_diagrams')
    baseline_path = ROOT / 'benchmark-runs/selective-review/gemini-selective/aggregate.json'
    baseline = json.loads(baseline_path.read_text())
    drafts = {r['image']: r for r in baseline['runs']}
    assert all(drafts[n]['exit_code'] == 0 for n in images)
    def balance():
        r = requests.get(BASE_URL + '/balance', headers={'api-key': key}, timeout=30)
        if not r.ok:
            raise SystemExit(f'Balance request failed: HTTP {r.status_code}')
        return float(r.json()['credit'])
    start_credit = balance()
    atomic_json(output / 'manifest.json', {
        'selection': 'Uniform random sample, seed 20261002, excluding earlier 12-image dev set; selected before new inference and scoring.',
        'images': images, 'draft_source': str(baseline_path),
        'draft_sha256': hashlib.sha256(baseline_path.read_bytes()).hexdigest(),
        'image_sha256': {n: hashlib.sha256((source / n).read_bytes()).hexdigest() for n in images},
        'review_prompt_sha256': hashlib.sha256(REVIEW_PROMPT.encode()).hexdigest(),
        'model': 'gpt-5.6-sol', 'reasoning_effort': 'high', 'max_completion_tokens': 30000,
        'ground_truth_in_provider_payload': False, 'fresh_extraction': False,
        'scope': 'All inference remote; RDKit on CPU only validates and scores. Not a Worker deployment.',
        'max_spend_hkd': a.max_spend_hkd, 'workers': 2,
    })
    path = output / 'aggregate.json'
    data = json.loads(path.read_text()) if path.exists() else {'backend': 'all-draft-visual-review', 'runs': [], 'images': images, 'status': 'running'}
    done = {r['image'] for r in data['runs']}
    def one(name):
        run = copy.deepcopy(drafts[name])
        draft = run['result']['results'][0]
        result, meta = refine(source / name, draft, key, force=True)
        run['result']['results'] = [result]
        # Incremental accounting is separate from the saved extraction/review.
        run['result']['meta'] = {'review': meta, 'validation': validate(result)}
        run['wall_seconds'] = meta['wall_seconds']
        return run
    pending = [n for n in images if n not in done]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for offset in range(0, len(pending), 2):
            if start_credit - balance() >= a.max_spend_hkd:
                print('Spend checkpoint reached', flush=True)
                break
            for future in as_completed([pool.submit(one, n) for n in pending[offset:offset + 2]]):
                run = future.result()
                data['runs'].append(run)
                data['runs'].sort(key=lambda r: images.index(r['image']))
                atomic_json(path, data)
                meta = run['result']['meta']['review']
                print(run['image'], 'accepted', meta['accepted'], meta.get('error', ''), round(run['wall_seconds'], 1), flush=True)
    data['status'] = 'completed' if len(data['runs']) == len(images) else 'partial'
    atomic_json(path, data)
    if data['status'] != 'completed':
        print('Partial probe; do not interpret as complete sample', flush=True)
        return
    gt = ground_truth_by_image(source / 'GT4.json')
    catalog = json.loads((ROOT / 'reports/openrouter_catalog_2026-10-01.json').read_text())
    pricing = catalog['google/gemini-3.7-flash']['pricing']
    comparisons = {}
    for label, runs in [('optimized_saved', [drafts[n] for n in images]), ('visual_review', data['runs'])]:
        comparisons[label] = describe(runs, gt, pricing, catalog)
    cloud = json.loads((ROOT / 'benchmark-runs/cloud-current/aggregate.json').read_text())
    comparisons['cloud_saved'] = describe([r for r in cloud['runs'] if r['image'] in images], gt, pricing, catalog)
    summary = {'scores': comparisons, 'balance_before_hkd': start_credit, 'balance_after_hkd': balance(),
               'fresh_review_calls': len(data['runs']),
               'review_accepted': sum(r['result']['meta']['review']['accepted'] for r in data['runs']),
               'limitations': 'Eight-image review ablation using historical paired drafts. Review cost/time incremental only. Outside earlier development sample but previously present in full evaluation. Yufan scorer not reconciled.'}
    atomic_json(output / 'summary.json', summary)
    for label, score in comparisons.items():
        print(label, 'F1', round(score['soft_match']['f1'], 4), 'exact', round(score['exact_match']['f1'], 4), flush=True)


if __name__ == '__main__':
    main()
