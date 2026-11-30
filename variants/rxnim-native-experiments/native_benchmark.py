"""Run the unchanged ChemEagle reaction vision path with one checkpoint."""
from argparse import ArgumentParser
from contextlib import ExitStack
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
from pathlib import Path
import time
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / 'source'
SETTINGS = {'entry_point': 'rxnim.RxnIM.predict_image', 'device': 'cuda', 'max_len': 512,
            'molnextr': True, 'ocr': True, 'torch_matmul_precision': 'highest'}
ORIGINAL = 'b0020634f13fb3e1f588bddca97f68fd6483f0cdecd83e2ca31c2434ea4340fe'


def digest(path):
    result = sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(4194304), b''):
            result.update(block)
    return result.hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2, default=lambda v: v.tolist(), allow_nan=False) + '\n')
    temporary.replace(path)


def source_lock():
    lock = ROOT / 'source-lock.json'
    manifest = read(lock)
    assert all(digest(SOURCE / name) == code for name, code in manifest['files'].items())
    return digest(lock)


def picture(archive, spec):
    from PIL import Image

    raw = archive.read(spec['file'])
    assert sha256(raw).hexdigest() == spec['sha256']
    with Image.open(BytesIO(raw)) as image:
        return image.convert('RGB')


def benchmark(cohort, arm, checkpoint, expected_sha):
    from huggingface_hub import hf_hub_download
    from rdkit import rdBase
    import torch
    from rxnim import RxnIM

    assert torch.cuda.is_available() and digest(checkpoint) == expected_sha
    torch.set_num_threads(4)
    torch.set_float32_matmul_precision(SETTINGS['torch_matmul_precision'])
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.allow_tf32 = False
    manifest = ROOT / 'inputs' / f'{cohort}.json'
    spec = read(manifest)
    output = ROOT / 'results' / cohort / arm
    auxiliary = Path(hf_hub_download('CYF200127/ChemEAGLEModel', 'molnextr.pth', local_files_only=True))
    import easyocr
    ocr_cache = Path(easyocr.config.MODULE_PATH) / 'model'
    assets = {name: digest(path) for name, path in (('molnextr', auxiliary),
              ('ocr-detector', ocr_cache / 'craft_mlt_25k.pth'), ('ocr-reader', ocr_cache / 'english_g2.pth'))}
    fixed = {'settings': SETTINGS, 'source': source_lock(), 'cohort': digest(manifest),
             'script': digest(__file__), 'gpu': torch.cuda.get_device_name(), 'auxiliary_weights': assets,
             'runtime': {'rdkit': rdBase.rdkitVersion, **{name: version(name)
                         for name in ('torch', 'torchvision', 'easyocr', 'Pillow')}}}
    protocol = {'fixed': fixed, 'checkpoint': expected_sha}
    lock = output / 'plan.json'
    if lock.exists():
        assert read(lock) == protocol
    else:
        save(lock, protocol)

    parser = RxnIM(str(checkpoint), device=torch.device(SETTINGS['device']))
    assert parser.inference_max_len == SETTINGS['max_len']
    source = spec['figures']
    checkpoint_receipts = {}
    started = time.monotonic()
    with ExitStack() as stack:
        archives = {name: stack.enter_context(ZipFile(ROOT / 'inputs' / name))
                    for name in {row['archive'] for row in source.values()}}
        for index, (name, row) in enumerate(source.items(), 1):
            assert Path(name).name == name
            target = output / 'native' / (name + '.json')
            if target.exists():
                saved = read(target)
                assert (saved['plan'], saved['raster']) == (digest(lock), row['sha256'])
            else:
                image = picture(archives[row['archive']], row)
                predictions = parser.predict_image(image, molnextr=SETTINGS['molnextr'], ocr=SETTINGS['ocr'])
                save(target, {'plan': digest(lock), 'raster': row['sha256'], 'predictions': predictions})
            checkpoint_receipts[name] = digest(target)
            if index == 1 or index % 10 == 0 or index == len(source):
                print(f'{cohort} {arm} {index}/{len(source)} in {time.monotonic()-started:.1f}s', flush=True)
    save(output / 'receipt.json', {'plan': digest(lock), 'figures': checkpoint_receipts})


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('cohort')
    parser.add_argument('arm')
    parser.add_argument('checkpoint', type=Path)
    parser.add_argument('sha256')
    args = parser.parse_args()
    benchmark(args.cohort, args.arm, args.checkpoint, args.sha256)
