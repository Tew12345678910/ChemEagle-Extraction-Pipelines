"""Exercise Worker provider calls with the edge runtime's redirect restrictions."""

import asyncio
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from pipeline import ProviderError


@pytest.mark.parametrize("statuses", [[200], [400, 200], [302]])
def test_provider_redirects_are_never_followed(monkeypatch, statuses):
    calls = []
    responses = iter(statuses)

    async def fetch(url, **options):
        # Cloudflare rejects Request construction with redirect="error".
        assert options["redirect"] in ("follow", "manual")
        assert options["redirect"] == "manual"
        calls.append((url, options))
        status = next(responses)
        return SimpleNamespace(status=status, body=None)

    monkeypatch.setitem(
        sys.modules,
        "workers",
        SimpleNamespace(
            Response=object,
            WorkerEntrypoint=object,
            fetch=fetch,
        ),
    )
    monkeypatch.setitem(sys.modules, "storage", SimpleNamespace(DocumentStore=object, StorageError=Exception))
    monkeypatch.setitem(
        sys.modules, "js", SimpleNamespace(AbortSignal=SimpleNamespace(timeout=lambda ms: ms))
    )
    spec = importlib.util.spec_from_file_location(
        "provider_entry", Path(__file__).parents[1] / "src/entry.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    async def body(response, maximum):
        return json.dumps({"choices": [{"message": {"content": '{"reactions":[]}'}}]}).encode()

    monkeypatch.setattr(module, "bounded_bytes", body)
    provider = {
        "base_url": "https://hkust.azure-api.net/v1",
        "api_key": "test-key",
        "api_key_header": "api-key",
    }
    payload = {"model": "qwen-vl", "response_format": {"type": "json_object"}}
    call = module.Default()._complete(provider, payload)
    if statuses == [302]:
        with pytest.raises(ProviderError) as error:
            asyncio.run(call)
        assert error.value.status_code == 502
        assert len(calls) == 1
    else:
        assert asyncio.run(call) == {"reactions": []}
        assert len(calls) == len(statuses)
        if len(statuses) == 2:
            assert "response_format" not in json.loads(calls[1][1]["body"])
