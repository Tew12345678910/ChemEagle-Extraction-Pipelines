"""Validate the exact benchmark using ChemEagle's packaged reaction specialist."""
from native_benchmark import ROOT, digest, read, save
from paired_score import read_arms


ROLES = ('reactants', 'conditions', 'products')


def grouping(predictions):
    return [tuple(tuple((item['category_id'], tuple(item['bbox'])) for item in call[role])
                  for role in ROLES) for call in predictions]


def verify():
    plans, manifest, direct = read_arms('rxnscribe')
    figures = read(manifest)['figures']
    target = ROOT/'results/drop-in'
    proof = {}
    same = {}
    for arm, diagrams in direct.items():
        result = target/arm
        receipt = result/'receipt.json'
        artifact = read(receipt)
        assert artifact['checkpoint'] == plans[arm]['checkpoint']
        assert artifact['manifest'] == digest(manifest) and artifact['loaded_path'] == './rxn.ckpt'
        assert artifact['native_source'] == plans[arm]['fixed']['source']
        assert artifact['source'] == digest(ROOT/'specialist-source.json')
        assert artifact['script'] == digest(ROOT/'specialist_dropin.py')
        assert artifact['figures'].keys() == diagrams.keys()
        same[arm] = 0
        for name, native in diagrams.items():
            predictions = result/(name+'.json')
            rec = artifact['figures'][name]
            assert rec['prediction'] == digest(predictions)
            assert rec['input'] == figures[name]['sha256']
            raw = read(predictions)
            assert grouping(raw) == grouping(native), (arm,name)
            same[arm] += 1
        proof[arm] = digest(receipt)
    paired = ROOT/'results/rxnscribe/paired.json'
    assert same == {'original': 138, 'fine-tuned': 138}
    save(target/'paired-verification.json', {'specialist_match_figures': same, 'receipts': proof,
         'paired_exact_score': digest(paired), 'checkpoint_path': './rxn.ckpt', 'program': digest(__file__)})
    print('Existing reaction specialist reproduced the exact grouping on all 138 figures in both arms.', flush=True)


if __name__ == '__main__':
    verify()
