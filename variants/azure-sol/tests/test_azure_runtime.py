import os
import unittest
from unittest.mock import patch

from azure_runtime import (
    DEFAULT_AZURE_MODEL,
    _build_azure_client,
    create_azure_chat_completion,
    get_azure_deployment,
    get_azure_model_id,
    use_azure_deployment,
)


class _FakeCompletions:
    def __init__(self):
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return kwargs


class _FakeClient:
    def __init__(self):
        self.chat = type("Chat", (), {})()
        self.chat.completions = _FakeCompletions()


class AzureRuntimeTests(unittest.TestCase):
    def test_sol_is_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(get_azure_deployment(), DEFAULT_AZURE_MODEL)
            self.assertEqual(get_azure_model_id(), DEFAULT_AZURE_MODEL)
            self.assertEqual(DEFAULT_AZURE_MODEL, "gpt-5.6-sol")

    def test_context_deployment_reaches_nested_calls(self):
        with patch.dict(os.environ, {"AZURE_OPENAI_DEPLOYMENT": "environment"}, clear=True):
            self.assertEqual(get_azure_deployment(), "environment")
            with use_azure_deployment("benchmark-deployment"):
                self.assertEqual(get_azure_deployment(), "benchmark-deployment")
            self.assertEqual(get_azure_deployment(), "environment")

    def test_gpt6_removes_unsupported_sampling_parameters(self):
        client = _FakeClient()
        with use_azure_deployment("gpt-6-astra"):
            result = create_azure_chat_completion(
                client,
                model="old-model",
                messages=[],
                tools=[{"type": "function"}],
                temperature=0,
                top_p=1,
            )

        self.assertEqual(result["model"], "gpt-6-astra")
        self.assertEqual(result["reasoning_effort"], "none")
        self.assertNotIn("temperature", result)
        self.assertNotIn("top_p", result)

    def test_custom_deployment_can_declare_gpt6_model_id(self):
        client = _FakeClient()
        with use_azure_deployment("chemeagle-production", "gpt-6-astra"):
            result = create_azure_chat_completion(
                client, model="old-model", messages=[], temperature=0
            )

        self.assertEqual(result["model"], "chemeagle-production")
        self.assertEqual(result["reasoning_effort"], "none")
        self.assertNotIn("temperature", result)

    def test_legacy_deployment_keeps_existing_parameters(self):
        client = _FakeClient()
        with use_azure_deployment("gpt-5-mini"):
            result = create_azure_chat_completion(
                client, model="old-model", messages=[], temperature=0
            )

        self.assertEqual(result["model"], "gpt-5-mini")
        self.assertEqual(result["temperature"], 0)
        self.assertNotIn("reasoning_effort", result)

    @patch("azure_runtime.OpenAI")
    def test_hkust_gateway_uses_openai_compatible_base_and_api_key_header(
        self, openai
    ):
        _build_azure_client.cache_clear()
        _build_azure_client(
            "secret",
            "https://hkust.azure-api.net",
            None,
            "2024-10-21",
        )

        openai.assert_called_once_with(
            api_key="secret",
            base_url="https://hkust.azure-api.net/hkust-genai/v1/",
            default_headers={"api-key": "secret"},
        )


if __name__ == "__main__":
    unittest.main()
