"""Score the frozen predictions after both native checkpoint arms complete."""
from argparse import ArgumentParser
from collections import defaultdict
from pathlib import Path
import re

import numpy as np

from native_benchmark import ORIGINAL, ROOT, digest, read, save
from rxnim.data import ReactionImageData


def summarize(counts):
    gold, expected, exact, predicted = map(int, counts)
    precision, recall = exact / max(1, predicted), gold / max(1, expected)
    return {'annotated_reactions': expected, 'matched_annotations': gold, 'predicted_reactions': predicted,
            'matched_predictions': exact, 'precision': precision, 'recall': recall,
            'f1': 2*precision*recall/max(precision+recall, 1e-12)}


def read_arms(cohort):
    folder = ROOT / 'results' / cohort
    dirs = {name: folder / name for name in ('original', 'fine-tuned')}
    plans = {name: read(path / 'plan.json') for name, path in dirs.items()}
    assert plans['original']['fixed'] == plans['fine-tuned']['fixed']
    assert plans['original']['checkpoint'] == ORIGINAL
    fitted = read(ROOT / 'training/fit/receipt.json')
    assert fitted['checkpoint'] == plans['fine-tuned']['checkpoint'] != ORIGINAL
    assert digest(ROOT / 'models/selected/rxn.ckpt') == fitted['checkpoint']
    manifest = ROOT / 'inputs' / f'{cohort}.json'
    assert plans['original']['fixed']['cohort'] == digest(manifest)
    cases = read(manifest)['figures']
    frozen = {}
    for arm, path in dirs.items():
        stamp = path / 'receipt.json'
        proof = read(stamp)
        assert proof['plan'] == digest(path/'plan.json') and proof['figures'].keys() == cases.keys()
        result = {}
        for filename, value in cases.items():
            assert Path(filename).name == filename
            artifact = path / 'native' / (filename + '.json')
            assert digest(artifact) == proof['figures'][filename]
            item = read(artifact)
            assert (item['raster'], item['plan']) == (value['sha256'], proof['plan'])
            result[filename] = item['predictions']
        frozen[arm] = result
    return plans, manifest, frozen


def compare(cohort):
    plans, manifest, raw = read_arms(cohort)
    assert plans['original']['fixed']['source'] == digest(ROOT/'source-lock.json')
    reference = ROOT / 'inputs' / f'{cohort}-labels.json'
    assert digest(reference) == read(manifest)['reference_sha256']
    gold = read(reference)
    assert gold.keys() == raw['original'].keys() == raw['fine-tuned'].keys()
    families = defaultdict(lambda: np.zeros((2, 4), dtype=np.int64))
    all_rows = {}
    recovered = lost = unchanged = 0
    for name, label in gold.items():
        family = re.split(r'-(?:scheme|table|figure|chart|equation|graphic)-', name.lower())[0]
        flags = []
        for index, arm in enumerate(raw):
            image = ReactionImageData(data=label, predictions=raw[arm][name])
            gt, pred = image.evaluate()
            flags.append(gt)
            families[family][index] += (sum(gt), len(gt), sum(pred), len(pred))
        base, tuned = flags
        recovered += sum(not a and b for a, b in zip(base, tuned, strict=True))
        lost += sum(a and not b for a, b in zip(base, tuned, strict=True))
        unchanged += raw['original'][name] == raw['fine-tuned'][name]
        all_rows[name] = {'original': base, 'fine-tuned': tuned}
    counts = np.stack(list(families.values()))
    totals = counts.sum(axis=0)
    baseline, challenger = map(summarize, totals)
    assert challenger['matched_annotations'] - baseline['matched_annotations'] == recovered-lost
    draws = np.random.default_rng(49821).integers(len(counts), size=(4000, len(counts)))
    samples = counts[draws].sum(axis=1)
    precision = samples[:, :, 2] / samples[:, :, 3].clip(min=1)
    recall = samples[:, :, 0] / samples[:, :, 1].clip(min=1)
    f1 = 2*precision*recall/(precision+recall).clip(min=1e-12)
    report = {'cohort': cohort, 'figures': len(gold), 'paired_original': baseline, 'paired_fine_tuned': challenger,
              'recovered': recovered, 'lost': lost, 'identical_native_output_figures': unchanged,
              'delta_f1': challenger['f1']-baseline['f1'], 'delta_f1_95': np.quantile(f1[:, 1]-f1[:, 0], [.025, .975]).tolist(),
              'resampling_groups': len(families), 'settings': plans['original']['fixed'],
              'checkpoints': {key: p['checkpoint'] for key, p in plans.items()}, 'reference': digest(reference)}
    out = ROOT / 'results' / cohort
    save(out/'paired-flags.json', all_rows)
    save(out/'paired.json', {**report, 'paired_flags': digest(out/'paired-flags.json')})
    print(cohort, baseline['f1'], challenger['f1'], 'gained', recovered, 'lost', lost, flush=True)


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('cohort', choices=('rxnscribe', 'reserve', 'external'))
    compare(cli.parse_args().cohort)
