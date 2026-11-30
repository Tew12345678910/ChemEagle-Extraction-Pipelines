import unittest

from pipeline_resilience import (
    fallback_agent_names,
    parse_json_object,
    valid_coref_group,
    valid_graph_payload,
)


class PipelineResilienceTests(unittest.TestCase):
    def test_valid_graph_payload_requires_consistent_dimensions(self):
        self.assertTrue(
            valid_graph_payload(
                ["C", "O"],
                [[0.0, 0.0], [1.0, 0.0]],
                [[0, 1], [1, 0]],
            )
        )
        self.assertFalse(
            valid_graph_payload(
                ["C", "O", "N"],
                [[0.0, 0.0], [1.0, 0.0]],
                [[0, 1], [1, 0]],
            )
        )
        self.assertFalse(
            valid_graph_payload(
                ["C", "O"],
                [[0.0, 0.0], [1.0, 0.0]],
                [[0], [1, 0]],
            )
        )

    def test_parse_json_object_tolerates_wrappers_but_rejects_truncation(self):
        self.assertEqual(parse_json_object('```json\n{"reactions": []}\n```'), {"reactions": []})
        self.assertIsNone(parse_json_object('{"reactions": ["unfinished"'))

    def test_valid_coref_group_rejects_empty_and_out_of_range_groups(self):
        self.assertTrue(valid_coref_group([0, 2], 3))
        self.assertFalse(valid_coref_group([], 3))
        self.assertFalse(valid_coref_group([0], 3))
        self.assertFalse(valid_coref_group([0, 3], 3))

    def test_fallback_agents_are_simpler_and_not_repeated(self):
        self.assertEqual(
            fallback_agent_names(["process_reaction_image_with_product_variant_R_group"]),
            ["get_full_reaction_template", "get_multi_molecular_full"],
        )
        self.assertEqual(
            fallback_agent_names(["get_full_reaction_template"]),
            ["get_multi_molecular_full"],
        )


if __name__ == "__main__":
    unittest.main()
