"""Select a blend of two trained native checkpoints on the frozen validation sets."""
from contextlib import ExitStack
from pathlib import Path
from zipfile import ZipFile

import torch

from native_benchmark import ORIGINAL, ROOT, digest, read, save, source_lock
from native_train import ORIGIN, initialize, validate
from rxnim.dataset import make_transforms


def main():
    torch.set_num_threads(4)
    torch.set_float32_matmul_precision('highest')
    torch.backends.cudnn.allow_tf32 = False
    model, tokenizer, keys = initialize()
    original = {name: value.detach().clone() for name, value in model.state_dict().items()}
    parents = {'mixed': ROOT.parent/'mixed/models/selected/rxn.ckpt',
               'scribe': ROOT.parent/'extended/models/selected/rxn.ckpt'}
    expected = {'mixed': '85c9695793bd4d9bedea8bc79503cb3be6c6043b217d1ec4396d38ccaacb227c',
                'scribe': '4079354ac54e9905b255c4165021f0c66e482659d1adea6802dc2064a6a0e0ca'}
    assert all(digest(path) == expected[arm] for arm, path in parents.items())
    states = {arm: torch.load(path, map_location='cpu', weights_only=True)['state_dict']
              for arm, path in parents.items()}
    assert all(state.keys() == set(keys.values()) for state in states.values())
    changes = {name for name, value in original.items()
               if not torch.equal(states['mixed'][keys[name]], value.cpu())
               or not torch.equal(states['scribe'][keys[name]], value.cpu())}
    assert len(changes) == 58
    data = read(ROOT/'inputs/training.json')['validation']
    transform = make_transforms('test', augment=False, debug=False)
    output = ROOT/'training/fit'
    output.mkdir(parents=True, exist_ok=True)
    plan = {'source': source_lock(), 'original': ORIGINAL, 'parents': expected,
            'validation': digest(ROOT/'inputs/training.json'), 'worker': digest(__file__),
            'scribe_weights': [0., .25, .5, .75, 1.]}
    save(output/'plan.json', plan)
    results = {}
    with ExitStack() as stack:
        zips = {n: stack.enter_context(ZipFile(ROOT/'inputs'/file))
                for n,file in (('scribe','rxnscribe.zip'),('modern','modern-validation.zip'))}
        for weight in plan['scribe_weights']:
            with torch.no_grad():
                state = model.state_dict()
                for name in changes:
                    left = states['mixed'][keys[name]].to('cuda')
                    right = states['scribe'][keys[name]].to('cuda')
                    state[name].copy_(left.lerp(right, weight))
            results[str(weight)] = {name: validate(model, tokenizer, transform, zips[name], data[name]) for name in data}
            save(output/'validation-progress.json', results)
            print(weight, {name: result['f1'] for name, result in results[str(weight)].items()}, flush=True)
    baseline = results['0.0']
    def rank(weight):
        gains = [value['f1'] - baseline[name]['f1'] for name, value in results[weight].items()]
        return min(gains), sum(gains), -float(weight)
    choice = max(results, key=rank)
    if choice == '0.0':
        target = ROOT/'models/selected/rxn.ckpt'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.symlink_to(parents['mixed'])
        save(output/'receipt.json', {'plan': digest(output/'plan.json'), 'selected': choice,
                                     'validation': results, 'checkpoint': expected['mixed'], 'original': ORIGINAL})
        print('Selected existing mixed checkpoint', flush=True)
        return
    weight = float(choice)
    with torch.no_grad():
        state = model.state_dict()
        for name in changes:
            state[name].copy_(states['mixed'][keys[name]].to('cuda').lerp(states['scribe'][keys[name]].to('cuda'), weight))
    target = ROOT/'models/selected/rxn.ckpt'
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix('.tmp')
    torch.save({'state_dict': {keys[n]: t.cpu() for n,t in model.state_dict().items()}}, temporary)
    temporary.replace(target)
    save(output/'receipt.json', {'plan': digest(output/'plan.json'), 'selected': choice,
                                 'validation': results, 'checkpoint': digest(target), 'original': ORIGINAL})
    print('Selected blend', choice, digest(target), flush=True)


if __name__ == '__main__':
    main()
