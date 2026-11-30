"""Check alternate disable signals with every non-reasoning control fixed."""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import requests
import run_efficient
from efficient import ExtractionError, atomic_json
from report_efficient import describe
from legacy_score import ground_truth_by_image
from run_model_only import SAMPLING


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--env-file', required=True)
    p.add_argument('--native', action='store_true')
    p.add_argument('--full', action='store_true')
    a = p.parse_args()
    tag = 'thinking-disabled' if a.native else 'explicit-none'
    out = ROOT / 'benchmark-runs' / ('minimax-' + tag + ('-paired' if a.full else '-probe'))
    if out.exists():
        raise SystemExit('Use saved results; no repeated attempts in this check')
    source = Path('/Users/mathus/Downloads/r_group_resolution_diagrams')
    images = json.loads((ROOT / 'benchmark-runs/extension-paired-images.json').read_text())
    selected = images if a.full else [images[4]]
    manifest = ROOT / 'benchmark-runs' / ('minimax-' + tag + '-images.json')
    atomic_json(manifest, selected)
    original_post = requests.post
    original_extract = run_efficient.extract
    reasoning = {'enabled': False, 'effort': 'none'}
    def post(*args, **kwargs):
        payload = kwargs['json']
        payload.update(SAMPLING)
        payload['reasoning'] = reasoning
        if a.native:
            payload['thinking'] = {'type': 'disabled'}
        return original_post(*args, **kwargs)
    def extract(*args, **kwargs):
        try:
            result, meta = original_extract(*args, **kwargs)
        except ExtractionError as e:
            e.metadata.update(requested_sampling=SAMPLING, requested_reasoning=reasoning,
                              native_thinking_disabled=a.native)
            raise
        meta.update(requested_sampling=SAMPLING, requested_reasoning=reasoning,
                    native_thinking_disabled=a.native)
        return result, meta
    sys.argv = ['run_efficient', '--input-dir', str(source), '--env-file', a.env_file,
                '--output-dir', str(out), '--models', 'minimax/minimax-m3', '--reasoning', 'none',
                '--manifest', str(manifest), '--workers', '4', '--max-spend-hkd', '10']
    with patch.object(requests, 'post', post), patch.object(run_efficient, 'extract', extract):
        run_efficient.main()
    data = json.loads((out / 'minimax__minimax-m3/aggregate.json').read_text())
    if any(r.get('error') == 'not_attempted' for r in data['runs']):
        raise SystemExit('Incomplete control check; do not publish a paired score')
    catalog = json.loads((ROOT / 'reports/openrouter_catalog_2026-10-01.json').read_text())
    summary = describe(data['runs'], ground_truth_by_image(source / 'GT4.json'),
                       catalog['minimax/minimax-m3']['pricing'], catalog)
    summary.update(config=data['config'], requested_sampling=SAMPLING,
                   requested_reasoning=reasoning, native_thinking_disabled=a.native)
    atomic_json(out / 'controlled_score.json', summary)
    for run in data['runs']:
        meta = run.get('result', {}).get('meta', run.get('meta', {}))
        print(run['image'], run.get('error', 'ok'), meta.get('usage'), flush=True)


if __name__ == '__main__':
    main()
