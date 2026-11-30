import unittest

from benchmark_models import _run_once


class BenchmarkRunnerTests(unittest.TestCase):
    def test_successful_run_returns_metrics_and_result(self):
        run = _run_once(
            "azure",
            "example.png",
            lambda _: {"reactions": [{"reaction_id": "1"}]},
            2,
        )

        self.assertTrue(run["ok"])
        self.assertEqual(run["backend"], "azure")
        self.assertEqual(run["repeat"], 2)
        self.assertEqual(run["reaction_count"], 1)
        self.assertIn("result", run)

    def test_failed_run_returns_error_and_log_tail(self):
        def fail(_):
            print("agent diagnostic")
            raise RuntimeError("failure")

        run = _run_once("local", "example.png", fail, 1)

        self.assertFalse(run["ok"])
        self.assertEqual(run["error"], "RuntimeError: failure")
        self.assertEqual(run["diagnostic_log_tail"], "agent diagnostic")


if __name__ == "__main__":
    unittest.main()
