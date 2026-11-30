"""Shared Azure OpenAI runtime configuration for ChemEAGLE.

The value passed as ``model`` to Azure OpenAI is the deployment name.  Keeping
it in a context variable lets one ChemEAGLE run select a deployment once while
all nested agents inherit the same choice.
"""

from __future__ import annotations

import os
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from typing import Any, Iterator, Optional
from urllib.parse import urlparse

from openai import AzureOpenAI, OpenAI


DEFAULT_AZURE_MODEL = "gpt-5.6-sol"

_deployment_override: ContextVar[Optional[str]] = ContextVar(
    "chemeagle_azure_deployment", default=None
)
_model_id_override: ContextVar[Optional[str]] = ContextVar(
    "chemeagle_azure_model_id", default=None
)


def get_azure_deployment() -> str:
    """Return the Azure deployment used by the current ChemEAGLE run."""
    return (
        _deployment_override.get()
        or os.getenv("AZURE_OPENAI_DEPLOYMENT")
        or os.getenv("AZURE_OPENAI_MODEL")
        or DEFAULT_AZURE_MODEL
    )


def get_azure_model_id() -> str:
    """Return the underlying model ID used for capability compatibility."""
    configured = _model_id_override.get() or os.getenv("AZURE_OPENAI_MODEL_ID")
    if configured:
        return configured
    deployment_name = get_azure_deployment()
    if deployment_name.lower().startswith("gpt-"):
        return deployment_name
    return DEFAULT_AZURE_MODEL


@contextmanager
def use_azure_deployment(
    deployment_name: Optional[str] = None,
    model_id: Optional[str] = None,
) -> Iterator[str]:
    """Apply one deployment name to the complete nested agent execution."""
    selected = deployment_name or get_azure_deployment()
    selected_model_id = model_id or os.getenv("AZURE_OPENAI_MODEL_ID")
    if not selected_model_id:
        selected_model_id = (
            selected if selected.lower().startswith("gpt-") else DEFAULT_AZURE_MODEL
        )
    deployment_token = _deployment_override.set(selected)
    model_token = _model_id_override.set(selected_model_id)
    try:
        yield selected
    finally:
        _model_id_override.reset(model_token)
        _deployment_override.reset(deployment_token)


@lru_cache(maxsize=8)
def _build_azure_client(
    api_key: str,
    endpoint: str,
    explicit_base_url: Optional[str],
    api_version: str,
) -> OpenAI:
    hostname = (urlparse(endpoint).hostname or "").lower()
    if hostname == "hkust.azure-api.net":
        base_url = explicit_base_url or f"{endpoint.rstrip('/')}/hkust-genai/v1/"
        return OpenAI(
            api_key=api_key,
            base_url=base_url,
            default_headers={"api-key": api_key},
        )
    if explicit_base_url or hostname.endswith(".openai.azure.com"):
        base_url = explicit_base_url or f"{endpoint.rstrip('/')}/openai/v1/"
        return OpenAI(api_key=api_key, base_url=base_url)

    return AzureOpenAI(
        api_key=api_key,
        api_version=api_version,
        azure_endpoint=endpoint,
    )


def get_azure_client() -> OpenAI:
    """Return a shared Azure client with legacy-gateway compatibility.

    Native ``*.openai.azure.com`` resources use Azure's current v1 endpoint.
    Custom gateways keep the legacy ``AzureOpenAI`` URL shape because many
    gateways still route by the ``api-version`` query parameter.
    """
    api_key = (
        os.getenv("NEW_API_KEY")
        or os.getenv("AZURE_OPENAI_API_KEY")
        or os.getenv("API_KEY")
    )
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT") or os.getenv("AZURE_ENDPOINT")
    if not api_key or not endpoint:
        raise ValueError(
            "Set AZURE_OPENAI_API_KEY and AZURE_OPENAI_ENDPOINT "
            "(legacy API_KEY/AZURE_ENDPOINT are also supported)."
        )

    explicit_base_url = os.getenv("AZURE_OPENAI_BASE_URL")
    api_version = (
        os.getenv("AZURE_OPENAI_API_VERSION")
        or os.getenv("API_VERSION")
        or "2024-10-21"
    )
    return _build_azure_client(api_key, endpoint, explicit_base_url, api_version)


def _is_current_reasoning_model(deployment_name: str) -> bool:
    normalized = deployment_name.lower()
    return normalized.startswith(
        (
            "gpt-6",
            "gpt-5.6",
            "gpt-5.5",
            "gpt-5.4",
            "gpt-5.2",
            "gpt-5.1",
        )
    )


def create_azure_chat_completion(client: OpenAI, **kwargs: Any) -> Any:
    """Call Chat Completions with current Azure reasoning-model parameters."""
    deployment_name = get_azure_deployment()
    kwargs["model"] = deployment_name

    if _is_current_reasoning_model(get_azure_model_id()):
        for unsupported in (
            "temperature",
            "top_p",
            "presence_penalty",
            "frequency_penalty",
            "logit_bias",
            "max_tokens",
        ):
            kwargs.pop(unsupported, None)

        # GPT-5.6+ Chat Completions can combine reasoning or function tools,
        # but not both.  The existing ChemEAGLE agents use function tools, so
        # default to no reasoning for those calls.  Non-tool calls may opt in.
        # This pipeline represents tool calls in Chat Completions history, so
        # use no reasoning throughout the run. Azure requires this for GPT-5.6+
        # Chat Completions with function tools. A future Responses API pipeline
        # can safely expose higher reasoning levels.
        kwargs["reasoning_effort"] = "none"

    return client.chat.completions.create(**kwargs)
