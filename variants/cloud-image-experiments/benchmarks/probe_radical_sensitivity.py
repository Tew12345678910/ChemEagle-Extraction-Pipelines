"""Diagnostic only: quantify sensitivity to radical carbons in one GT figure.

Never modifies GT4 or official scores. Saturating neutral radical carbons is a
hypothetical annotation correction, requiring source review before adoption.
"""
import copy
import importlib.util
import json
from pathlib import Path
import sys
from rdkit import Chem
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from efficient import atomic_json


def main():
    out = ROOT / 'benchmark-runs/visual-review-probe-2026-10-02'
    spec = importlib.util.spec_from_file_location('latest_upstream', out / 'upstream_evaluation.py')
    scorer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scorer)
    name = 'ajoc.202300468 example 1.png'
    raw = json.loads(Path('/Users/mathus/Downloads/r_group_resolution_diagrams/GT4.json').read_text())
    rows = next(r['detailed_reactions'] for r in raw if r['file_name'] == name)
    hypothetical = copy.deepcopy(rows)
    edits = []
    for label, rx in hypothetical.items():
        for side in ('reactants', 'products'):
            for i, smi in enumerate(rx[side]):
                mol = Chem.MolFromSmiles(smi)
                changed = []
                for atom in mol.GetAtoms():
                    electrons = atom.GetNumRadicalElectrons()
                    if electrons and atom.GetAtomicNum() == 6 and atom.GetFormalCharge() == 0:
                        changed.append({'atom': atom.GetIdx(), 'radical_electrons': electrons})
                        atom.SetNumExplicitHs(atom.GetNumExplicitHs() + electrons)
                        atom.SetNumRadicalElectrons(0)
                if changed:
                    Chem.SanitizeMol(mol)
                    rx[side][i] = Chem.MolToSmiles(mol, isomericSmiles=False)
                    edits.append({'label': label, 'side': side, 'original': smi,
                                  'hypothetical': rx[side][i], 'atoms': changed})
    reviewed = json.loads((out / 'aggregate.json').read_text())
    prediction = next(r['result']['results'][0] for r in reviewed['runs'] if r['image'] == name)
    official = scorer.score({name: prediction}, {name: {'reactions': list(rows.values())}})
    sensitivity = scorer.score({name: prediction}, {name: {'reactions': list(hypothetical.values())}})
    atomic_json(out / 'radical_sensitivity.json', {
        'image': name, 'official': official, 'hypothetical_saturated_gt': sensitivity,
        'edits': edits,
        'interpretation': 'Sensitivity analysis only. Drawing inspected; GT radical carbons appear inconsistent with saturated substituents. Not an official score or automatic GT correction. No ground truth sent to model.',
    })
    print('official', official['soft'], 'hypothetical', sensitivity['soft'], 'GT molecules affected', len(edits))


if __name__ == '__main__':
    main()
