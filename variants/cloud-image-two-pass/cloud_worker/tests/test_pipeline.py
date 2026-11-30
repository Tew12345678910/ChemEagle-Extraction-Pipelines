import base64
import json

import pytest

from pipeline import (
    RequestError,
    chat_completions_url,
    extraction_payload,
    normalize_result,
    parse_model_json,
    provider_headers,
    validate_request,
)


def valid_body():
    return {
        "provider": {
            "base_url": "https://example.com/v1",
            "api_key": "secret",
            "model": "vision-model",
        },
        "source": {
            "mime_type": "image/png",
            "base64": base64.b64encode(b"png").decode(),
        },
    }


def test_validate_request_accepts_public_https_image():
    job = validate_request(valid_body(), max_image_bytes=10)
    assert job["options"]["validate"] is True
    assert job["provider"]["base_url"] == "https://example.com/v1"


@pytest.mark.parametrize(
    "url",
    ["http://example.com/v1", "https://localhost/v1", "https://127.0.0.1/v1"],
)
def test_validate_request_rejects_unsafe_provider_urls(url):
    body = valid_body()
    body["provider"]["base_url"] = url
    with pytest.raises(RequestError):
        validate_request(body)


def test_validate_request_rejects_oversized_image():
    with pytest.raises(RequestError, match="exceeds"):
        validate_request(valid_body(), max_image_bytes=2)


def test_openai_compatible_url_and_headers():
    assert chat_completions_url("https://example.com/v1") == "https://example.com/v1/chat/completions"
    provider = {"api_key": "abc", "api_key_header": "authorization"}
    assert provider_headers(provider)["authorization"] == "Bearer abc"
    provider["api_key_header"] = "api-key"
    assert provider_headers(provider)["api-key"] == "abc"


def test_payload_embeds_image_without_mutating_key():
    body = valid_body()
    job = validate_request(body)
    payload = extraction_payload("vision-model", job["source"])
    image = payload["messages"][1]["content"][1]["image_url"]["url"]
    assert image.startswith("data:image/png;base64,")
    assert "secret" not in json.dumps(payload)


def test_parse_fenced_json_and_normalize_fields():
    result = parse_model_json(
        '```json\n{"reactions":[{"reactants":"bad","products":[],"confidence":2}]}\n```'
    )
    assert result["reactions"][0]["reaction_id"] == "r1"
    assert result["reactions"][0]["reactants"] == []
    assert result["reactions"][0]["confidence"] == 1.0


def test_normalize_ignores_non_object_reactions():
    assert normalize_result({"reactions": [None, "bad"]}) == {"reactions": []}
