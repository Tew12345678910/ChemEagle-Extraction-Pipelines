import os
import unittest
from unittest.mock import patch

from chemiener.interface import ChemNER


class TextModelStartupTests(unittest.TestCase):
    def test_biobert_uses_valid_upstream_model_id(self):
        instance = ChemNER.__new__(ChemNER)
        with patch.dict(os.environ, {}, clear=True):
            args = instance._get_args(cache_dir=None)
        self.assertEqual(
            args.roberta_checkpoint,
            "dmis-lab/biobert-large-cased-v1.1",
        )

    def test_text_agent_does_not_eagerly_load_chemner(self):
        import get_text_agent

        self.assertIsNone(get_text_agent._chemner_model)


if __name__ == "__main__":
    unittest.main()
