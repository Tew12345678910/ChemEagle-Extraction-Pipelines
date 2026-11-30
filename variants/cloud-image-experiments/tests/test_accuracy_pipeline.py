import unittest
from rdkit import Chem
from accuracy_pipeline import substitute, compile_templates
from efficient import ExtractionError
from reaction_identity import restore_review_ids


class TemplateTests(unittest.TestCase):
    def test_review_yields_do_not_change_identity(self):
        draft={'reactions':[{'reaction_id':'2a'},{'reaction_id':'2b'}]}
        reviewed={'reactions':[{'reaction_id':'2b, 72%'},{'reaction_id':'2a, 82%'}]}
        self.assertEqual([r['reaction_id'] for r in restore_review_ids(draft,reviewed)['reactions']],['2b','2a'])

    def test_review_identity_rejects_duplicates_and_unknown_labels(self):
        draft={'reactions':[{'reaction_id':'2a'},{'reaction_id':'2b'}]}
        for labels in [('2a, 82%','2a, 72%'),('2a','2c, 72%')]:
            with self.assertRaises(ExtractionError):
                restore_review_ids(draft,{'reactions':[{'reaction_id':label} for label in labels]})

    def same(self,a,b):
        self.assertEqual(Chem.MolToSmiles(Chem.MolFromSmiles(a)),Chem.MolToSmiles(Chem.MolFromSmiles(b)))

    def test_grafting_preserves_ring_and_two_attachment_positions(self):
        self.same(substitute('[*:1]c1ccc([*:2])cc1',{'1':'[*]OC','2':'[*]Cl'}),'COc1ccc(Cl)cc1')

    def test_hydrogen_removes_variable_without_creating_radical(self):
        result=substitute('[*:1]C=O',{'1':'[H]'})
        self.same(result,'C=O')
        self.assertFalse(any(a.GetNumRadicalElectrons() for a in Chem.MolFromSmiles(result).GetAtoms()))

    def test_missing_and_multiple_anchors_fail_instead_of_guessing(self):
        for group in ['C','[*]CC[*]',None]:
            with self.assertRaises(ExtractionError):substitute('[*:1]CC',{'1':group})

    def test_compilation_retains_row_identity_and_expands_every_side(self):
        data={'templates':{'reactants':['[*:1]C=O'],'products':['[*:1]CO']},
              'rows':[{'reaction_id':'2a','substitutions':{'1':'[*]c1ccccc1'}}]}
        result=compile_templates(data)
        self.assertEqual(result['reactions'][0]['reaction_id'],'2a')
        self.same(result['reactions'][0]['products'][0]['smiles'],'OCc1ccccc1')


if __name__=='__main__':unittest.main()
