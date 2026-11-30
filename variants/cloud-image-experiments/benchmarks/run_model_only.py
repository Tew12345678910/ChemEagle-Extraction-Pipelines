"""Fresh paired model/effort comparison: fixed inputs, no retries or review."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict
from pathlib import Path
import hashlib
import json
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import dotenv_values
import requests
from efficient import BASE_URL, Config, ExtractionError, PROMPT, atomic_json, extract
from legacy_score import ground_truth_by_image
from report_efficient import describe

SAMPLING = {'temperature': 1.0, 'top_p': 0.95}


def main():
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--env-file', type=Path, required=True)
    p.add_argument('--max-spend-hkd', type=float, default=40)
    a = p.parse_args()
    if a.max_spend_hkd <= 0:
        raise SystemExit('Spend checkpoint must be positive')
    env = dotenv_values(a.env_file)
    key = env.get('NEW_API_KEY') or env.get('API_KEY')
    if not key:
        raise SystemExit('No HKUST key configured')
    source = Path('/Users/mathus/Downloads/r_group_resolution_diagrams')
    output = ROOT / 'benchmark-runs/model-only-fixed-sampling'
    output.mkdir(parents=True, exist_ok=True)
    images = json.loads((ROOT / 'benchmark-runs/extension-paired-images.json').read_text())
    controls = json.loads((ROOT / 'reports/model_only_controls_2026-10-01.json').read_text())
    assert controls['prompt_sha256'] == hashlib.sha256(PROMPT.encode()).hexdigest()
    assert controls['ground_truth_sha256'] == hashlib.sha256((source / 'GT4.json').read_bytes()).hexdigest()
    for name in images:
        assert controls['image_sha256'][name] == hashlib.sha256((source / name).read_bytes()).hexdigest()
    for name, digest in controls['source_sha256'].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest
    configs = {}
    for model, efforts in [('gemini-3.7-flash', ['low', None, 'high']),
                          ('moonshotai/kimi-k3', ['none', 'high']),
                          ('minimax/minimax-m3', ['none', 'high']),
                          ('qwen/qwen3.8-flash', ['none', 'high'])]:
        for effort in efforts:
            label = model + '__' + (effort or 'default')
            configs[label] = Config(model=model, reasoning=effort)
    def balance():
        r = requests.get(BASE_URL + '/balance', headers={'api-key': key}, timeout=30)
        r.raise_for_status()
        return float(r.json()['credit'])
    start_credit = balance()
    catalog = json.loads((ROOT / 'reports/openrouter_catalog_2026-10-01.json').read_text())
    gt = ground_truth_by_image(source / 'GT4.json')
    aggregates = {}
    for label, config in configs.items():
        path = output / label.replace('/', '__') / 'aggregate.json'
        if path.exists():
            data = json.loads(path.read_text())
            assert data['config'] == asdict(config) and data['images'] == images
            assert data['prompt_sha256'] == controls['prompt_sha256']
        else:
            data = {'backend': label, 'config': asdict(config), 'images': images,
                    'expected_images': len(images), 'prompt_sha256': controls['prompt_sha256'],
                    'runs': [], 'status': 'pending', 'started_at': time.time()}
        aggregates[label] = data
    atomic_json(output / 'manifest.json', {**controls, 'images': images,
        'configs': {k: asdict(v) for k, v in configs.items()}, 'workers': 4,
        'sampling': SAMPLING, 'seed': None,
        'seed_note': 'No universal seed support across selected providers; omitted for every model.',
        'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        'attempts_per_image': 1, 'design': 'Rotate configuration order per image; no seeded predictions.'})
    original_post = requests.post
    def fixed_post(*args, **kwargs):
        payload = kwargs['json']
        payload.update(SAMPLING)
        return original_post(*args, **kwargs)
    def one(label, image):
        started = time.monotonic()
        run = {'image': image, 'exit_code': 1}
        try:
            result, meta = extract(source / image, key, configs[label])
            meta['requested_sampling'] = SAMPLING
            run.update(exit_code=0, result={'results': [result], 'meta': meta})
        except ExtractionError as e:
            run.update(error=str(e), meta=e.metadata)
            run['meta']['requested_sampling'] = SAMPLING
        except Exception as e:
            run.update(error=type(e).__name__)
        run['wall_seconds'] = time.monotonic() - started
        return label, run
    jobs = []
    labels = list(configs)
    for index, image in enumerate(images):
        ordered = labels[index % len(labels):] + labels[:index % len(labels)]
        for label in ordered:
            if image not in {r['image'] for r in aggregates[label]['runs']}:
                jobs.append((label, image))
    with patch.object(requests, 'post', fixed_post), ThreadPoolExecutor(max_workers=4) as pool:
        for offset in range(0, len(jobs), 4):
            if start_credit - balance() >= a.max_spend_hkd:
                print('spend checkpoint reached', flush=True)
                break
            futures = [pool.submit(one, *j) for j in jobs[offset:offset + 4]]
            for f in as_completed(futures):
                label, run = f.result()
                data = aggregates[label]
                data['runs'].append(run)
                data['runs'].sort(key=lambda r: images.index(r['image']))
                data['status'] = 'running'
                atomic_json(output / label.replace('/', '__') / 'aggregate.json', data)
                meta = run.get('result', {}).get('meta', run.get('meta', {}))
                print(label, len(data['runs']), '/', len(images), run.get('error', 'ok'),
                      round(run['wall_seconds'], 1), 'reasoning_tokens',
                      meta.get('usage', {}).get('completion_tokens_details', {}).get('reasoning_tokens'), flush=True)
    scores = {}
    for label, data in aggregates.items():
        data['status'] = 'completed' if len(data['runs']) == len(images) else 'partial'
        atomic_json(output / label.replace('/', '__') / 'aggregate.json', data)
        if data['status'] != 'completed':
            continue  # Never score unattempted images as model failures.
        model = configs[label].model
        price_id = 'google/' + model if model.startswith('gemini-') else model
        summary = describe(data['runs'], gt, catalog[price_id]['pricing'], catalog)
        summary['config'] = data['config']
        summary['errors'] = {code: sum(r.get('error') == code for r in data['runs'])
                             for code in sorted({r['error'] for r in data['runs'] if 'error' in r})}
        summary['returned_models'] = sorted({str(r.get('result', {}).get('meta', r.get('meta', {})).get('returned_model')) for r in data['runs']})
        atomic_json(output / label.replace('/', '__') / 'score.json', summary)
        scores[label] = summary
    atomic_json(output / 'summary.json', {'scores': scores, 'balance_before_hkd': start_credit,
        'balance_after_hkd': balance(), 'pricing_basis': 'Original 1 October catalog rates, same as historical table',
        'scope': 'Fresh paired 12-image development subset; 156 labelled reactions; one attempt per image.'})


if __name__ == '__main__':
    main()
