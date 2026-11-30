"""Fine-tune the original RxnIM decoder on screened, annotated diagrams."""
from argparse import ArgumentParser
from contextlib import ExitStack
from copy import deepcopy
from gzip import decompress
import json
from pathlib import Path
from random import Random
from zipfile import ZipFile

import torch
from torch.nn import functional as F

from native_benchmark import ORIGINAL, ROOT, digest, picture, read, save, source_lock
from rxnim import RxnIM
from rxnim.data import ReactionImageData, postprocess_reactions
from rxnim.dataset import make_transforms
from rxnim.pix2seq import build_pix2seq_model
from rxnim.pix2seq.misc import nested_tensor_from_tensor_list
from rxnim.tokenizer import get_tokenizer


ROLES = ('reactants', 'conditions', 'products')
MARKERS = ('[Rct]', '[Cnd]', '[Prd]')
ORIGIN = ROOT / 'models' / 'original-rxn.ckpt'
OUT = ROOT / 'training'
BATCH = 4
SEED = 279511
LR = 2e-6
EARLY = (32, 64, 128)
BLENDS = ((32, .25), (64, .25), (64, .5), (128, .25), (128, .5), (128, 1.))


def initialize():
    assert digest(ORIGIN) == ORIGINAL
    checkpoint = torch.load(ORIGIN, map_location='cpu', weights_only=False)['state_dict']
    args = RxnIM._get_args(None)
    tokenizer = get_tokenizer(args)['reaction']
    model = build_pix2seq_model(args, tokenizer)
    keys = {key.replace('model.', ''): key for key in checkpoint}
    assert len(keys) == len(checkpoint) and keys.keys() == model.state_dict().keys()
    model.load_state_dict({live: checkpoint[saved] for live, saved in keys.items()}, strict=True)
    return model.to('cuda').eval().requires_grad_(False), tokenizer, keys


def membership():
    split = ROOT / 'inputs' / 'training.json'
    protocol = read(split)
    sealed = json.loads(decompress((ROOT / 'inputs' / 'rxnscribe-fit-only.json.gz').read_bytes()))['figures']
    validation = json.loads(decompress((ROOT / 'inputs' / 'rxnscribe-validation-only.json.gz').read_bytes()))['figures']
    fit = protocol['fit']
    assert len(fit) == 512 and len(validation) == 129
    fit_papers = set()
    for name, row in fit.items():
        original = sealed[name]
        assert row['sha256'] == original['raster'] and row['label'] == original['annotation']
        fit_papers.add(original['paper'])
    assert fit_papers.isdisjoint(row['paper'] for row in validation.values())
    holdout = {p['sha256'] for label in ('rxnscribe', 'reserve', 'external')
               for p in read(ROOT / 'inputs' / f'{label}.json')['figures'].values()}
    subsets = {'scribe': protocol['validation']['scribe'], 'modern': protocol['validation']['modern']}
    assert len(subsets['scribe']) == 129 and len(subsets['modern']) == 128
    for name, case in subsets['scribe'].items():
        assert case['sha256'] == validation[name]['raster'] and case['label'] == validation[name]['annotation']
    groups = [set(row['sha256'] for row in group.values()) for group in (fit, *subsets.values())]
    assert all(group.isdisjoint(holdout) for group in groups)
    assert len(set.union(*groups)) == sum(map(len, groups))
    return split, fit, subsets


def groups(annotation):
    width, height = annotation['width'], annotation['height']
    reactions = []
    for reaction in annotation['reactions']:
        graph = {}
        for role in ROLES:
            regions = []
            for index in reaction[role]:
                item = annotation['bboxes'][index]
                x, y, w, h = item['bbox']
                box = [min(1., max(0., a)) for a in (x/width, y/height, (x+w)/width, (y+h)/height)]
                if box[0] < box[2] and box[1] < box[3]:
                    regions.append((box, item['category_id']))
            graph[role] = regions
        if graph['reactants'] and graph['products']:
            reactions.append(graph)
    return reactions


def tokens(tokenizer, graphs, scale):
    seq = [tokenizer.SOS_ID]
    for graph in graphs:
        for role, marker in zip(ROLES, MARKERS, strict=True):
            for box, category in graph[role]:
                scaled = [min(1., max(0., value * s)) for value, s in zip(box, tuple(scale)*2, strict=True)]
                seq.extend(tokenizer.bbox_to_sequence(scaled, category))
            seq.append(tokenizer.stoi[marker])
        seq.append(tokenizer.stoi['[Rxn]'])
    seq.append(tokenizer.EOS_ID)
    return seq


def encode(model, photos):
    batch = torch.stack([image for image, _ in photos]).to('cuda')
    with torch.no_grad():
        features, positions = model.backbone(nested_tensor_from_tensor_list(batch))
        pixels, mask = features[-1].decompose()
        src = model.input_proj(pixels).flatten(2).permute(2, 0, 1)
        pos = positions[-1].flatten(2).permute(2, 0, 1)
        mask = torch.zeros_like(mask).flatten(1)
        memory = model.transformer.encoder(src, src_key_padding_mask=mask, pos=pos)
    return memory, pos, mask


def score_tokens(transformer, encoded, targets):
    memory, pos, mask = encoded
    length, batch = targets.shape[1], targets.shape[0]
    prompt = targets[:, :-1].T.clamp(0, transformer.num_vocal-3)
    prefix = transformer.det_embed.weight.unsqueeze(1).expand(-1, batch, -1)
    embed = torch.cat((prefix, transformer.vocal_embed(prompt)), dim=0)
    causal = torch.ones((length, length), dtype=torch.bool, device='cuda').triu(1)
    empty = [torch.empty((2, 0), device='cuda') for _ in transformer.decoder.layers]
    decoded, _ = transformer.decoder(embed, memory, memory_key_padding_mask=mask, pos=pos,
                                      pre_kv_list=empty, self_attn_mask=causal)
    return transformer.vocal_classifier(decoded.transpose(0, 1))


def loss_for(transformer, original, tokenizer, encoded, targets):
    actual = score_tokens(transformer, encoded, targets)
    with torch.no_grad():
        reference = score_tokens(original, encoded, targets).log_softmax(-1)
    probability = actual.log_softmax(-1)
    valid = targets != -100
    expected = targets.clamp(min=0)
    coordinate = valid & (targets < 2000)
    offsets = torch.arange(-3, 4, device='cuda')
    neighborhood = expected.unsqueeze(-1) + offsets
    same_axis = (neighborhood >= 0) & ((neighborhood // 1000) == (expected.unsqueeze(-1) // 1000))
    nearby = probability.gather(-1, neighborhood.clamp(0, actual.shape[-1]-1)).masked_fill(~same_axis, -torch.inf)
    hard = -probability.gather(-1, expected.unsqueeze(-1)).squeeze(-1)
    tolerant = .35 * hard - .65 * nearby.logsumexp(-1)
    weights = torch.where(coordinate, .65, 1.3)
    after_reaction = F.pad(targets[:, :-1] == tokenizer.stoi['[Rxn]'], (1, 0), value=False)
    weights = torch.where(after_reaction, 1.8, weights) * valid
    supervised = (torch.where(coordinate, tolerant, hard) * weights).sum() / weights.sum()
    distance = F.kl_div(probability, reference, log_target=True, reduction='none').sum(-1)
    adherence = (distance * valid).sum() / valid.sum()
    return supervised + .65 * adherence


def transformed_batch(rows, archives, transform, tokenizer):
    photos, seqs = [], []
    for row in rows:
        image = picture(archives[row['archive']], row)
        photo = transform(image)
        sequence = tokens(tokenizer, groups(row['label']), photo[1]['scale'])
        assert 2 < len(sequence) <= 513
        photos.append(photo)
        seqs.append(torch.tensor(sequence[1:], dtype=torch.long))
    targets = torch.nn.utils.rnn.pad_sequence(seqs, batch_first=True, padding_value=-100).to('cuda')
    return photos, targets


@torch.inference_mode()
def validate(model, tokenizer, transform, archive, rows):
    matched_gold = matched_predictions = references = predictions = 0
    values = list(rows.values())
    model.eval()
    for start in range(0, len(values), BATCH):
        batch = values[start:start+BATCH]
        photos = [picture(archive, row) for row in batch]
        tensors, refs = zip(*(transform(image) for image in photos), strict=True)
        flat = torch.stack(tensors).to('cuda')
        for row, image, ref, sequence, scores in zip(batch, photos, refs, *model(flat, max_len=512), strict=True):
            reactions = tokenizer.sequence_to_data(sequence.tolist(), scores.tolist(), scale=ref['scale'])
            decorated = postprocess_reactions(reactions, image=image)
            label = {'file_name': Path(row['file']).name, **row['label']}
            hit, predicted_hit = ReactionImageData(data=label, predictions=decorated).evaluate()
            matched_gold += sum(hit)
            matched_predictions += sum(predicted_hit)
            references += len(hit)
            predictions += len(predicted_hit)
    precision, recall = matched_predictions/max(1, predictions), matched_gold/max(1, references)
    return {'figures': len(rows), 'counts': [matched_gold, references, matched_predictions, predictions],
            'f1': 2*precision*recall/max(precision+recall, 1e-12), 'precision': precision, 'recall': recall}


def train(smoke):
    assert torch.cuda.is_available()
    torch.manual_seed(SEED)
    torch.set_float32_matmul_precision('highest')
    torch.backends.cudnn.allow_tf32 = False
    train_manifest, fit, validation = membership()
    model, tokenizer, saved_keys = initialize()
    transform = make_transforms('test', augment=False, debug=False)
    tr = model.transformer
    teacher = deepcopy(tr).eval().requires_grad_(False)
    tr.decoder.layers[-3:].requires_grad_(True)
    tr.decoder.norm.requires_grad_(True)
    tr.vocal_classifier.requires_grad_(True)
    params = {name: value for name, value in model.named_parameters() if value.requires_grad}
    assert len(params) == 58 and sum(p.numel() for p in params.values()) == 3698990
    original = {name: value.detach().clone() for name, value in params.items()}
    optimizer = torch.optim.AdamW(params.values(), lr=LR, weight_decay=.01)
    work = OUT / ('smoke' if smoke else 'fit')
    work.mkdir(parents=True, exist_ok=True)
    protocol = {'source': source_lock(), 'training_manifest': digest(train_manifest), 'checkpoint': ORIGINAL,
                'script': digest(__file__), 'seed': SEED, 'learning_rate': LR, 'batch_size': BATCH,
                'supervised': 'role-aware CE with a 7-bin coordinate tolerance', 'teacher_kl': .65,
                'stages': EARLY, 'blends': BLENDS, 'smoke': smoke}
    plan = work/'plan.json'
    if plan.exists():
        assert read(plan) == json.loads(json.dumps(protocol))
    else:
        save(plan, protocol)
    assert not (work / 'receipt.json').exists()
    names = list(fit)
    Random(SEED).shuffle(names)
    if smoke:
        names = names[:BATCH]
    deltas = {}
    losses = []
    progress = work/'updates-receipt.json'
    weights = work/'updates.pt'
    resumed = progress.exists()
    step = 0
    if resumed:
        done = read(progress)
        assert not smoke and done == {'plan': digest(plan), 'weights': digest(weights), 'updates': len(names)//BATCH}
        deltas = torch.load(weights, map_location='cuda', weights_only=True)
        assert tuple(deltas) == EARLY and all(v.keys()==params.keys() for v in deltas.values())
        step = done['updates']
    receipt = read(ROOT/'inputs/modern-validation-receipt.json')
    assert receipt['archive'] == digest(ROOT/'inputs/modern-validation.zip') and receipt['training'] == digest(train_manifest)
    controls = {'scribe': 'rxnscribe.zip', 'modern': 'modern-validation.zip'}
    with ExitStack() as stack:
        archives = {name: stack.enter_context(ZipFile(ROOT / 'inputs' / name))
                    for name in controls.values()}
        for start in range(0, len(names) if not resumed else 0, BATCH):
            model.eval()
            tr.training = True
            for layer in tr.decoder.layers:
                layer.self_attn.training = True
            batch = [fit[n] for n in names[start:start+BATCH]]
            photos, targets = transformed_batch(batch, archives, transform, tokenizer)
            encoded = encode(model, photos)
            if start == 0:
                with torch.no_grad():
                    direct = model(torch.stack([item[0] for item in photos]).cuda(),
                                   targets=(F.pad(targets.clamp(min=0), (1, 0), value=tokenizer.SOS_ID), None))
                    cached = score_tokens(tr, encoded, targets)
                    delta = float((cached-direct).abs().max())
                    assert delta < .003, delta
            optimizer.zero_grad(set_to_none=True)
            loss = loss_for(tr, teacher, tokenizer, encoded, targets)
            assert torch.isfinite(loss)
            loss.backward()
            gradient = torch.nn.utils.clip_grad_norm_(params.values(), 1., error_if_nonfinite=True)
            assert float(gradient) > 0
            optimizer.step()
            step = start//BATCH + 1
            losses.append(float(loss.detach()))
            if step == 1 or step % 16 == 0:
                print('Updates', step, 'mean recent loss', sum(losses[-16:])/len(losses[-16:]), flush=True)
            if step in EARLY or smoke:
                deltas[step] = {name: (value - original[name]).detach().clone() for name, value in params.items()}
                assert all(torch.isfinite(value).all() and torch.count_nonzero(value) for value in deltas[step].values())

        if smoke:
            lookup = {k: validate(model, tokenizer, transform, archives[file], dict(list(validation[k].items())[:2]))
                      for k, file in controls.items()}
            save(work / 'receipt.json', {'plan': digest(work/'plan.json'), 'loss': losses[0], 'gradient': float(gradient),
                                        'parameter_tensors': len(params), 'cached_logit_delta': delta,
                                        'validation_smoke': lookup})
            return

        if not resumed:
            pending = weights.with_suffix('.tmp')
            torch.save({s: {k: v.cpu() for k,v in row.items()} for s,row in deltas.items()}, pending)
            pending.replace(weights)
            save(progress, {'plan': digest(plan), 'weights': digest(weights), 'updates': step})
        assert step == EARLY[-1]
        validation_progress = work/'validation-progress.json'
        candidates = read(validation_progress) if validation_progress.exists() else {}
        for stage, amount in ((0, 0.), *BLENDS):
            candidate = f'{stage}-{amount:g}'
            if candidate in candidates:
                continue
            with torch.no_grad():
                for name, value in params.items():
                    value.copy_(original[name])
                    if stage:
                        value.add_(deltas[stage][name], alpha=amount)
            candidates[candidate] = {k: validate(model, tokenizer, transform, archives[filename], validation[k])
                                     for k, filename in controls.items()}
            save(validation_progress, candidates)
            print(candidate, {k: v['f1'] for k, v in candidates[candidate].items()}, flush=True)

    prior = candidates['0-0']
    def rank(candidate):
        delta = [site['f1'] - prior[name]['f1'] for name, site in candidates[candidate].items()]
        return min(delta), sum(delta), -float(candidate.split('-')[1])

    selected = max((name for name in candidates if name != '0-0'), key=rank)
    stage, amount = selected.split('-')
    with torch.no_grad():
        for name, value in params.items():
            value.copy_(original[name]).add_(deltas[int(stage)][name], alpha=float(amount))
    export = ROOT / 'models' / 'selected' / 'rxn.ckpt'
    export.parent.mkdir(parents=True, exist_ok=True)
    state = {saved_keys[name]: value.detach().cpu() for name, value in model.state_dict().items()}
    assert all(torch.isfinite(value).all() for value in state.values())
    temporary = export.with_suffix('.tmp')
    torch.save({'state_dict': state}, temporary)
    temporary.replace(export)
    old = torch.load(ORIGIN, map_location='cpu', weights_only=False)['state_dict']
    new = torch.load(export, map_location='cpu', weights_only=True)['state_dict']
    assert old.keys() == new.keys()
    changed = {name for name in old if not torch.equal(old[name], new[name])}
    assert changed == {saved_keys[name] for name in params}
    save(work / 'receipt.json', {'plan': digest(work/'plan.json'), 'selected': selected, 'validation': candidates,
          'updates': step, 'update_receipt': digest(progress), 'changed_tensors': len(changed),
          'checkpoint': digest(export), 'original': ORIGINAL})
    print('Selected', selected, 'drop-in SHA-256', digest(export), flush=True)


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('--smoke', action='store_true')
    train(cli.parse_args().smoke)
