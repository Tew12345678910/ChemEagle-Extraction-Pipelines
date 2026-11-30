"""Replicate on HPC4 the previously screened mixed-data native decoder update."""
from contextlib import ExitStack
from pathlib import Path
from zipfile import ZipFile

import torch
from torch.nn import functional as F

from native_benchmark import ORIGINAL, ROOT, digest, read, save, source_lock
from native_train import BATCH, ORIGIN, SEED, encode, initialize, score_tokens, transformed_batch, validate
from rxnim.dataset import make_transforms


PREVIOUS = ROOT.parent
BLENDS = (.15, .35, 1.)
LR = 7e-6


def train():
    assert torch.cuda.is_available()
    torch.manual_seed(SEED)
    torch.set_float32_matmul_precision('highest')
    torch.backends.cudnn.allow_tf32 = False
    manifest = ROOT/'inputs/mixed-training.json'
    spec = read(manifest)
    fit = spec['ordered_fit']
    assert len(fit) == len({row['sha256'] for row in fit}) == 512
    source = ROOT/'inputs/training.json'
    validation = read(source)['validation']
    expected = read(PREVIOUS/'training/fit/receipt.json')['validation']['0-0']
    benchmark = {row['sha256'] for label in ('rxnscribe', 'external', 'reserve')
                 for row in read(ROOT/'inputs'/f'{label}.json')['figures'].values()}
    excluded = benchmark | {r['sha256'] for subset in validation.values() for r in subset.values()}
    assert excluded.isdisjoint(r['sha256'] for r in fit)
    modern = ROOT/'inputs/modern-training.zip'
    staged = read(ROOT/'inputs/modern-training-receipt.json')
    assert staged['manifest'] == digest(manifest) and staged['archive'] == digest(modern)

    model, tokenizer, keys = initialize()
    tr = model.transformer
    tr.decoder.layers[-3:].requires_grad_(True)
    tr.decoder.norm.requires_grad_(True)
    tr.vocal_classifier.requires_grad_(True)
    learned = {n: p for n, p in model.named_parameters() if p.requires_grad}
    assert len(learned) == 58
    original = {n: p.detach().clone() for n, p in learned.items()}
    optimizer = torch.optim.AdamW(learned.values(), lr=LR, weight_decay=.01)
    processor = make_transforms('test', augment=False, debug=False)
    out = ROOT/'training/fit'
    out.mkdir(parents=True, exist_ok=True)
    plan = out/'plan.json'
    recipe = {'original': ORIGINAL, 'source': source_lock(), 'worker': digest(__file__),
              'training': digest(manifest), 'validation': digest(source), 'seed': SEED, 'batch_size': BATCH,
              'learning_rate': LR, 'weights': [1.2, .45], 'blend_coefficients': list(BLENDS)}
    if plan.exists():
        assert read(plan) == recipe
    else:
        save(plan, recipe)
    updates_file, stamp = out/'updates.pt', out/'updates-receipt.json'

    with ExitStack() as resources:
        archives = {name: resources.enter_context(ZipFile(ROOT/'inputs'/name))
                    for name in ('rxnscribe.zip', 'modern-training.zip', 'modern-validation.zip')}
        if stamp.exists():
            assert read(stamp) == {'plan': digest(plan), 'delta': digest(updates_file), 'updates': 128}
            updates = torch.load(updates_file, map_location='cuda', weights_only=True)
        else:
            for layer in tr.decoder.layers:
                layer.self_attn.training = True
            for start in range(0, len(fit), BATCH):
                photos, targets = transformed_batch(fit[start:start+BATCH], archives, processor, tokenizer)
                logits = score_tokens(tr, encode(model, photos), targets)
                costs = F.cross_entropy(logits.flatten(0, 1), targets.flatten(), ignore_index=-100,
                                        reduction='none').reshape_as(targets)
                weight = torch.where(targets >= 2000, 1.2, .45) * (targets != -100)
                loss = (costs * weight).sum()/weight.sum()
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                norm = torch.nn.utils.clip_grad_norm_(learned.values(), 1., error_if_nonfinite=True)
                assert float(norm) > 0 and torch.isfinite(loss)
                optimizer.step()
                step = start//BATCH + 1
                if step == 1 or step % 32 == 0:
                    print('Updates', step, 'loss', float(loss.detach()), flush=True)
            updates = {name: (param - original[name]).detach() for name, param in learned.items()}
            pending = updates_file.with_suffix('.tmp')
            torch.save({name: value.cpu() for name, value in updates.items()}, pending)
            pending.replace(updates_file)
            save(stamp, {'plan': digest(plan), 'delta': digest(updates_file), 'updates': step})

        progress = out/'validation-progress.json'
        cases = read(progress) if progress.exists() else {}
        for amount in BLENDS:
            if str(amount) in cases:
                continue
            with torch.no_grad():
                for name, p in learned.items():
                    p.copy_(original[name]).add_(updates[name], alpha=amount)
            cases[str(amount)] = {name: validate(model, tokenizer, processor, archives[file], validation[name])
                                  for name, file in (('scribe','rxnscribe.zip'),('modern','modern-validation.zip'))}
            save(progress, cases)
            print(amount, {key: val['f1'] for key, val in cases[str(amount)].items()}, flush=True)

    def rank(value):
        gains = [result['f1'] - expected[key]['f1'] for key, result in cases[value].items()]
        return min(gains), sum(gains), -float(value)

    chosen = max(cases, key=rank)
    with torch.no_grad():
        for name, p in learned.items():
            p.copy_(original[name]).add_(updates[name], alpha=float(chosen))
    export = ROOT/'models/selected/rxn.ckpt'
    export.parent.mkdir(parents=True, exist_ok=True)
    memory = {keys[n]: p.detach().cpu() for n, p in model.state_dict().items()}
    assert all(torch.isfinite(p).all() for p in memory.values())
    pending = export.with_suffix('.tmp')
    torch.save({'state_dict': memory}, pending)
    pending.replace(export)
    previous = torch.load(ORIGIN, map_location='cpu', weights_only=False)['state_dict']
    assert previous.keys() == memory.keys()
    assert {name for name in previous if not torch.equal(previous[name], memory[name])} == {keys[n] for n in learned}
    save(out/'receipt.json', {'plan': digest(plan), 'update_receipt': digest(stamp), 'checkpoint': digest(export),
          'original': ORIGINAL, 'selected': chosen, 'validation': {'original': expected, **cases}, 'updates': 128})
    print('Selected', chosen, digest(export), flush=True)


if __name__ == '__main__':
    train()
