"""Exercise the existing reaction specialist's ./rxn.ckpt loader on HPC4."""
from argparse import ArgumentParser
from contextlib import ExitStack, redirect_stdout
from hashlib import sha256
import os
from pathlib import Path
import sys
from zipfile import ZipFile

from native_benchmark import ORIGINAL, ROOT, digest, read, save, source_lock


def run(arm):
    import torch

    torch.set_num_threads(4)
    torch.set_float32_matmul_precision('highest')
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.allow_tf32 = False
    lock = ROOT/'specialist-source.json'
    modules = ROOT/'specialist-source'
    assert all(digest(modules/name) == value for name, value in read(lock)['files'].items())
    native_source = source_lock()
    if arm == 'original':
        path, stamp = ROOT/'models/original-rxn.ckpt', ORIGINAL
    else:
        fit = read(ROOT/'training/fit/receipt.json')
        path, stamp = ROOT/'models/selected/rxn.ckpt', fit['checkpoint']
    assert digest(path) == stamp
    directory = ROOT/'results/drop-in'/arm
    directory.mkdir(parents=True, exist_ok=True)
    link = directory/'rxn.ckpt'
    if not link.exists():
        link.symlink_to(path)
    assert link.is_symlink() and digest(link) == stamp
    os.chdir(directory)
    os.environ['API_KEY'] = 'unused-offline-native-specialist'
    os.environ['CHEMEAGLE_NETWORK'] = '0'
    sys.path.insert(0, str(modules))
    import get_reaction_agent as specialist

    assert Path(specialist.__file__).resolve() == modules/'get_reaction_agent.py'
    manifest = ROOT/'inputs/rxnscribe.json'
    figures = read(manifest)['figures']
    outputs = {}
    with ExitStack() as stack:
        quiet = stack.enter_context(open(os.devnull, 'w'))
        archives = {name: stack.enter_context(ZipFile(ROOT/'inputs'/name))
                    for name in {row['archive'] for row in figures.values()}}
        for index, (name, row) in enumerate(figures.items(), 1):
            blob = archives[row['archive']].read(row['file'])
            assert sha256(blob).hexdigest() == row['sha256']
            source = directory/name
            source.write_bytes(blob)
            try:
                with redirect_stdout(quiet):
                    predictions = specialist.get_reaction_withatoms_raw(str(source))
            finally:
                source.unlink()
            output = directory/(name+'.json')
            save(output, predictions)
            outputs[name] = {'prediction': digest(output), 'reactions': len(predictions), 'input': row['sha256']}
            if index == 1 or index % 20 == 0:
                print(arm, index, '/', len(figures), flush=True)
    save(directory/'receipt.json', {'module': 'get_reaction_agent.get_reaction_withatoms_raw',
         'source': digest(lock), 'native_source': native_source, 'script': digest(__file__), 'figures': outputs,
         'manifest': digest(manifest), 'checkpoint': stamp, 'loaded_path': './rxn.ckpt'})
    print('Verified', arm, len(outputs), 'figures using the existing ./rxn.ckpt loader', flush=True)


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('arm', choices=('original', 'fine-tuned'))
    run(cli.parse_args().arm)
