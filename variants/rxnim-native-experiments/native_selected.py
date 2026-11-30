"""Benchmark the validation-selected drop-in checkpoint using the sealed settings."""
from argparse import ArgumentParser

from native_benchmark import ROOT, benchmark, read


if __name__ == '__main__':
    cli = ArgumentParser(description=__doc__)
    cli.add_argument('cohort', choices=('rxnscribe', 'reserve', 'external'))
    checkpoint = read(ROOT / 'training/fit/receipt.json')
    benchmark(cli.parse_args().cohort, 'fine-tuned', ROOT / 'models/selected/rxn.ckpt', checkpoint['checkpoint'])
