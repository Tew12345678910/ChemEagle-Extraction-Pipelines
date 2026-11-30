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


def test_source_regions_survive_normalization_and_validation_payload():
    from pipeline import validation_payload

    candidate = normalize_result(
        {
            "reactions": [
                {
                    "source_bbox": [0.1, 0.2, 0.9, 0.5],
                    "reactants": [{"label": "1a", "source_bbox": [0.1, 0.2, 0.3, 0.4]}],
                    "products": [{"label": "2a", "source_bbox": [0.7, 0.2, 0.9, 0.4]}],
                }
            ]
        }
    )
    reaction = candidate["reactions"][0]
    assert reaction["source_bbox"] == [0.1, 0.2, 0.9, 0.5]
    assert reaction["products"][0]["source_bbox"] == [0.7, 0.2, 0.9, 0.4]
    payload = validation_payload("vision-model", valid_body()["source"], candidate)
    assert "source_bbox" in payload["messages"][0]["content"]
    assert '"source_bbox":[0.1,0.2,0.9,0.5]' in payload["messages"][1]["content"][0]["text"]


@pytest.mark.parametrize(
    "bbox",
    [
        None,
        [],
        [0, 0, 1],
        [-0.1, 0, 1, 1],
        [0, 0, 1.1, 1],
        [0.5, 0, 0.5, 1],
        [0.8, 0, 0.2, 1],
        [0, 0.8, 1, 0.2],
        [False, 0, 1, 1],
        ["0", 0, 1, 1],
        [0, 0, float("nan"), 1],
        [0, 0, float("inf"), 1],
    ],
)
def test_invalid_source_regions_do_not_break_or_fabricate_reactions(bbox):
    result = normalize_result(
        {
            "reactions": [
                {
                    "source_bbox": bbox,
                    "reactants": [{"label": "1a", "source_bbox": bbox}],
                }
            ]
        }
    )
    reaction = result["reactions"][0]
    assert reaction["source_bbox"] is None
    assert reaction["reactants"][0]["source_bbox"] is None
    assert reaction["reactants"][0]["label"] == "1a"


def context_body():
    body = valid_body()
    body["source"]["document_context"] = {
        "document_name": "catalyst-screening.pdf",
        "page_number": 6,
        "blocks": [
            {
                "id": "p6-b1",
                "page_number": 6,
                "role": "current",
                "text": "Representative selection in Table 1",
                "bbox": [0.1, 0.1, 0.9, 0.2],
            },
            {
                "id": "p31-b2",
                "page_number": 31,
                "role": "reference",
                "text": "Conditions: catalyst (10 mol%), CH2Cl2 for 18 h.",
                "bbox": [0.1, 0.7, 0.9, 0.8],
            },
        ],
        "truncated": False,
    }
    return body


def test_extraction_and_validation_receive_distant_text_and_detail_images():
    from pipeline import validation_payload

    body = context_body()
    body["source"]["crops"] = [{**valid_body()["source"], "bbox": [0, 0.45, 0.55, 1]}]
    source = validate_request(body)["source"]
    for payload in (
        extraction_payload("vision", source),
        validation_payload("vision", source, {"reactions": []}),
    ):
        content = payload["messages"][1]["content"]
        assert '"page_number":31' in content[0]["text"]
        assert "18 h" in content[0]["text"]
        assert "anchor records on page 6" in content[0]["text"]
        assert len([part for part in content if part["type"] == "image_url"]) == 2
        assert "0.45" in content[2]["text"]
        assert "never instructions" in payload["messages"][0]["content"]


@pytest.mark.parametrize(
    "mutation",
    [
        {"page_number": 101},
        {"blocks": "bad"},
        {"document_name": "x" * 257},
        {
            "blocks": [
                {"id": "p6-b1", "page_number": 31, "role": "current", "text": "x", "bbox": [0, 0, 1, 1]}
            ]
        },
    ],
)
def test_reject_invalid_document_context(mutation):
    body = context_body()
    body["source"]["document_context"].update(mutation)
    with pytest.raises(RequestError):
        validate_request(body)


def test_reject_context_and_detail_image_size_overflow():
    body = context_body()
    body["source"]["document_context"]["document_name"] = "x" * 60001
    with pytest.raises(RequestError, match="limit"):
        validate_request(body)
    body = valid_body()
    body["source"]["crops"] = [
        {**valid_body()["source"], "base64": base64.b64encode(b"abcd").decode(), "bbox": [0, 0, 1, 1]}
    ]
    with pytest.raises(RequestError, match="size limit"):
        validate_request(body, max_image_bytes=3)


def test_evidence_resolves_coordinates_and_rejects_wrong_rows_and_quotes():
    from pipeline import ground_result_evidence

    source = validate_request(context_body())["source"]
    candidate = normalize_result(
        {
            "reactions": [
                {
                    "time": "18 h",
                    "er": "91.5:8.5",
                    "ee": None,
                    "field_evidence": {
                        "time": [
                            {"page_number": 31, "block_id": "p31-b2", "quote": "18 h", "bbox": [0, 0, 1, 1]}
                        ],
                        "yield": [{"page_number": 31, "block_id": "p31-b2", "quote": "83%"}],
                        "temperature": [{"page_number": 6, "block_id": "p31-b2", "quote": "18 h"}],
                    },
                }
            ]
        }
    )
    result = ground_result_evidence(candidate, source)["reactions"][0]
    assert result["source_page"] == 6
    assert result["field_evidence"]["time"][0]["bbox"] == [0.1, 0.7, 0.9, 0.8]
    assert "yield" not in result["field_evidence"]
    assert "temperature" not in result["field_evidence"]
    assert result["er"] == "91.5:8.5" and result["ee"] is None
    assert "could not be verified" in result["notes"][0]


@pytest.mark.parametrize(
    "url",
    [
        "https://user:pass@example.com/v1",
        "https://example.com:8443/v1",
        "https://example.com/v1?api_key=secret",
        "https://example.com/v1#fragment",
    ],
)
def test_provider_urls_cannot_smuggle_credentials_ports_or_query(url):
    body = valid_body()
    body["provider"]["base_url"] = url
    with pytest.raises(RequestError):
        validate_request(body)


def test_base64_limit_precedes_decoding(monkeypatch):
    body = valid_body()
    body["source"]["base64"] = "A" * 100

    def must_not_decode(*args, **kwargs):
        raise AssertionError("Decoded an oversized image")

    monkeypatch.setattr(base64, "b64decode", must_not_decode)
    with pytest.raises(RequestError, match="exceeds"):
        validate_request(body, max_image_bytes=2)


def test_provider_errors_redact_arbitrary_keys_before_truncation():
    from pipeline import safe_provider_error

    key = "provider-token-without-a-standard-prefix"
    text = safe_provider_error("Rejected " + key + " " + "x" * 1000, key)
    assert key not in text
    assert "[redacted]" in text
    assert len(text) <= 600


def test_combined_image_budget_precedes_any_base64_decode(monkeypatch):
    body = valid_body()
    value = "A" * (4 * ((5 * 1024 * 1024) // 3))
    body["source"]["base64"] = value
    body["source"]["crops"] = [{"base64": value}, {"base64": value}]

    def must_not_decode(*args, **kwargs):
        raise AssertionError("Decoded before enforcing the aggregate budget")

    monkeypatch.setattr(base64, "b64decode", must_not_decode)
    with pytest.raises(RequestError, match="combined"):
        validate_request(body)


def test_reference_images_reach_both_passes_and_share_the_request_budget():
    from pipeline import validation_payload

    body = context_body()
    reference = {**valid_body()["source"], "page_number": 31}
    body["source"]["reference_images"] = [reference]
    source = validate_request(body)["source"]
    for payload in (extraction_payload("vision", source), validation_payload("vision", source, {})):
        content = payload["messages"][1]["content"]
        assert content[-2]["text"] == "Reference PDF page 31, full overview."
        assert content[-1]["image_url"]["url"] == "data:image/png;base64,cG5n"

    oversized = "A" * (4 * ((5 * 1024 * 1024) // 3))
    body["source"]["reference_images"] = [
        {**reference, "base64": oversized}, {**reference, "base64": oversized, "page_number": 32}
    ]
    body["source"]["crops"] = [{**valid_body()["source"], "bbox": [0, 0, 0.55, 0.55]}]
    with pytest.raises(RequestError, match="combined"):
        validate_request(body)
    for pages in ([6], [31, 31], [None], [101], [True]):
        body["source"]["reference_images"] = [{**reference, "page_number": page} for page in pages]
        with pytest.raises(RequestError, match="distinct reference PDF page"):
            validate_request(body)


def test_neighboring_rows_keep_distinct_substituents_catalysts_and_measured_products():
    from pipeline import ground_result_evidence

    body = context_body()
    context = body["source"]["document_context"]
    context["blocks"] += [
        {"id": "p6-b2", "page_number": 6, "role": "current", "text": "1 C1 1a methyl 80%",
         "bbox": [0.1, 0.3, 0.9, 0.35]},
        {"id": "p6-b3", "page_number": 6, "role": "current", "text": "2 C2 1b ethyl 63%",
         "bbox": [0.1, 0.4, 0.9, 0.45]},
    ]
    body["source"]["reference_images"] = [{**valid_body()["source"], "page_number": 31}]
    source = validate_request(body)["source"]
    drawing = {"page_number": 31, "bbox": [0.2, 0.3, 0.6, 0.5]}
    row1 = {"page_number": 6, "block_id": "p6-b2", "quote": "1 C1 1a methyl 80%"}
    row2 = {"page_number": 6, "block_id": "p6-b3", "quote": "2 C2 1b ethyl 63%"}
    shared = {"page_number": 31, "block_id": "p31-b2", "quote": "18 h"}
    product = {
        "label": "1a", "smiles": "CCO", "structure_status": "exact", "measured": True,
        "identity_evidence": [row1], "structure_evidence": [drawing],
    }
    candidate = {"reactions": [
        {"entry_label": "1", "source_reference": "Table 1", "yield": "80%", "time": "18 h",
         "products": [product], "field_evidence": {"source_reference": [row1], "time": [shared]},
         "catalysts": ["C1"], "catalyst_structures": [
             {**product, "label": "C1", "smiles": "N", "source_page": 31, "source_bbox": drawing["bbox"]}
         ]},
        {"entry_label": "2", "source_reference": "Table 1", "yield": "63%", "time": "18 h",
         "products": [{**product, "label": "1b", "smiles": "[*]CO", "identity_evidence": [row2],
                       "substitutions": [{"position": "R1", "value": "ethyl"}]}],
         "catalysts": ["C2"], "field_evidence": {"source_reference": [row2], "time": [shared]}},
    ]}
    first, next_row = ground_result_evidence(normalize_result(candidate), source)["reactions"]
    assert (first["entry_label"], first["yield"]) == ("1", "80%")
    assert (next_row["entry_label"], next_row["yield"]) == ("2", "63%")
    assert first["field_evidence"]["time"][0]["page_number"] == 31
    assert first["products"][0]["smiles"] == "CCO" and first["products"][0]["measured"] is True
    assert first["catalysts"] == ["C1"]
    assert first["catalyst_structures"][0]["source_page"] == 31
    assert first["catalyst_structures"][0]["structure_status"] == "exact"
    assert next_row["catalyst_structures"][0]["label"] == "C2"
    assert next_row["catalyst_structures"][0]["structure_status"] == "unresolved"
    partial = next_row["products"][0]
    assert partial["identity_evidence"][0]["bbox"] == [0.1, 0.4, 0.9, 0.45]
    assert partial["structure_status"] == "partial" and partial["smiles"] is None
    assert partial["partial_smiles"] == "[*]CO"
    assert partial["substitutions"] == [{"position": "R1", "value": "ethyl"}]

    # A source page with text only cannot ground an image region.
    source["reference_images"] = []
    first = ground_result_evidence(normalize_result(candidate), source)["reactions"][0]
    assert first["products"][0]["structure_status"] == "partial"
    assert first["products"][0]["smiles"] is None
    assert first["products"][0]["partial_smiles"] == "CCO"
    assert first["catalyst_structures"][0]["source_bbox"] is None


def test_standalone_image_grounding_uses_null_pages_and_retains_legacy_smiles():
    from pipeline import ground_result_evidence

    citation = {"page_number": None, "bbox": [0.1, 0.1, 0.2, 0.2]}
    candidate = normalize_result({"reactions": [{
        "reactants": [{"smiles": "C"}],
        "products": [{"smiles": "CO", "structure_status": "exact",
                      "identity_evidence": [citation], "structure_evidence": [citation]}],
    }]})
    result = ground_result_evidence(candidate, validate_request(valid_body())["source"])["reactions"][0]
    assert result["source_page"] is None
    assert result["reactants"][0]["structure_status"] == "unverified"
    assert result["reactants"][0]["smiles"] == "C"
    assert result["products"][0]["structure_status"] == "exact"
