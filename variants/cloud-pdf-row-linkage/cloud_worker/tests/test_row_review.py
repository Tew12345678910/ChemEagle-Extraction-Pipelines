"""Regression checks for missing rows, shared definitions and independent row evidence."""

import asyncio
from copy import deepcopy

import pytest

from pipeline import (
    ProviderError,
    apply_review,
    compact_result,
    extract_and_review,
    ground_result_evidence,
    normalize_result,
    structure_targets,
)


def example():
    source = {
        "mime_type": "image/png",
        "base64": "cG5n",
        "document_context": {
            "page_number": 1,
            "document_name": "example.pdf",
            "truncated": False,
            "blocks": [
                {
                    "id": "p1-b1",
                    "page_number": 1,
                    "role": "current",
                    "text": "Table 1: 1, 80%; 2, 63%; 3, 71%",
                    "bbox": [0.1, 0.2, 0.9, 0.5],
                }
            ],
        },
    }
    drawing = {"page_number": 1, "bbox": [0.1, 0.1, 0.3, 0.2]}
    rows = []
    for index, outcome in enumerate(("80%", "63%", "71%"), 1):
        identity = {"page_number": 1, "block_id": "p1-b1", "quote": f"{index}, {outcome}"}
        rows.append(
            {
                "reaction_id": f"r{index}",
                "entry_label": str(index),
                "source_reference": "Table 1",
                "yield": outcome,
                "temperature": "20 °C",
                "ee": "0%" if index == 2 else "90%",
                "reactants": [
                    {
                        "label": "2",
                        "name": "2-methoxyfuran",
                        "structure_status": "unresolved",
                        "identity_evidence": [identity],
                        "structure_evidence": [drawing],
                    }
                ],
                "products": [
                    {
                        "label": "P",
                        "substitutions": [{"position": "R", "value": str(index)}],
                        "measured": True,
                        "identity_evidence": [identity],
                        "structure_evidence": [drawing],
                    }
                ],
            }
        )
    candidate = ground_result_evidence(normalize_result({"reactions": rows}), source)
    return source, candidate


def test_catalog_resolution_shares_only_same_identity_and_preserves_row_evidence():
    source, candidate = example()
    packed = compact_result(candidate)
    # One shared reagent plus three distinct product substitutions.
    assert len(packed["compounds"]) == 4
    assert normalize_result(packed)["reactions"][1]["ee"] == "0%"
    compound = next(c for c in packed["compounds"] if c["label"] == "2")
    resolved = {**compound, "smiles": "COc1ccco1", "structure_status": "exact"}
    reviews = [{"reaction_id": r["reaction_id"], "verdict": "keep"} for r in packed["reactions"]]
    result, meta = apply_review(candidate, {"compounds": [resolved], "reviews": reviews}, source)
    assert meta["validated"] is True
    for index, row in enumerate(result["reactions"], 1):
        assert row["reactants"][0]["smiles"] == "COc1ccco1"
        assert row["reactants"][0]["structure_status"] == "exact"
        assert row["reactants"][0]["identity_evidence"][0]["quote"].startswith(str(index))
        assert row["products"][0]["substitutions"][0]["value"] == str(index)
        assert row["products"][0]["measured"] is True
    result["reactions"][0]["reactants"][0]["identity_evidence"].clear()
    assert result["reactions"][1]["reactants"][0]["identity_evidence"]
    assert candidate["reactions"][0]["reactants"][0]["smiles"] is None
    packed["reactions"][0]["reactants"][0]["compound_id"] = "not-in-catalog"
    with pytest.raises(ProviderError, match="unknown compound"):
        normalize_result(packed)

    calls = []

    async def complete(payload):
        calls.append(payload)
        return deepcopy(candidate) if len(calls) == 1 else {"reviews": reviews}

    async def resolve(payload):
        # Replays the exact reagent transcription already verified on the saved paper image.
        assert "80%" not in payload["messages"][1]["content"][0]["text"]
        assert payload["response_format"]["json_schema"]["name"] == "compound_resolution"
        return {"compounds": [{**resolved, "smiles": "COC1=CC=CO1"}]}

    result, meta = asyncio.run(extract_and_review("vision", source, complete, resolve=resolve))
    assert meta["structure_resolution"]["attempted_compounds"] <= 4
    assert all(r["reactants"][0]["smiles"] == "COC1=CC=CO1" for r in result["reactions"])
    assert meta["validated"] is True and len(calls) == 2
    assert len(structure_targets(compact_result(candidate))) <= 4


def test_empty_or_failed_validation_retains_extraction_without_claiming_validation():
    source, candidate = example()
    for response in ({"reactions": []}, ProviderError(502, "provider returned malformed JSON output")):
        calls = []

        async def complete(payload, calls=calls, response=response):
            calls.append(payload)
            if len(calls) == 1:
                return deepcopy(candidate)
            if isinstance(response, Exception):
                raise response
            return response

        result, meta = asyncio.run(extract_and_review("vision", source, complete))
        assert len(calls) == 2
        assert [r["yield"] for r in result["reactions"]] == ["80%", "63%", "71%"]
        assert result["reactions"][1]["ee"] == "0%"
        assert meta["validated"] is False and meta["unreviewed_rows"] == ["r1", "r2", "r3"]
        assert result["review"] == meta
        assert all("retained for review" in row["notes"][-1] for row in result["reactions"])


def test_rejections_require_source_evidence_and_corrections_cannot_change_unknown_links():
    source, candidate = example()
    packed = compact_result(candidate)
    replacement = deepcopy(packed["reactions"][1])
    replacement["reactants"][0]["compound_id"] = "unknown"
    evidence = [{"page_number": 1, "block_id": "p1-b1", "quote": "Table 1"}]
    result, meta = apply_review(
        candidate,
        {
            "reviews": [
                {"reaction_id": "r1", "verdict": "reject", "reason": "duplicate", "evidence": []},
                {
                    "reaction_id": "r2",
                    "verdict": "correct",
                    "reason": "fix",
                    "evidence": evidence,
                    "replacement": replacement,
                },
                {"reaction_id": "r3", "verdict": "reject", "reason": "duplicate", "evidence": evidence},
            ]
        },
        source,
    )
    assert [r["entry_label"] for r in result["reactions"]] == ["1", "2"]
    assert meta["unreviewed_rows"] == ["r1", "r2"]
    assert meta["rejected_rows"][0]["reaction_id"] == "r3"
    assert result["reactions"][1]["reactants"][0]["label"] == "2"

    replacement = deepcopy(packed["reactions"][0])
    replacement["temperature"] = "25 °C"
    corrected, meta = apply_review(
        candidate,
        {
            "reviews": [
                {
                    "reaction_id": "r1",
                    "verdict": "correct",
                    "reason": "footnote override",
                    "evidence": evidence,
                    "replacement": replacement,
                },
            ]
        },
        source,
    )
    assert len(corrected["reactions"]) == 3
    assert corrected["reactions"][0]["temperature"] == "25 °C"
    assert corrected["reactions"][1]["temperature"] == "20 °C"
    assert meta["unreviewed_rows"] == ["r2", "r3"]

    aggregate = deepcopy(candidate)
    row = aggregate["reactions"][0]
    row["products"].append(deepcopy(candidate["reactions"][1]["products"][0]))
    row["yield"], row["ee"] = None, None
    grouped, meta = apply_review(aggregate, {"reviews": [{"reaction_id": "r1", "verdict": "keep"}]}, source)
    assert "r1" in meta["unreviewed_rows"]
    assert any("grouped record" in note for note in grouped["reactions"][0]["notes"])

    missing_identity = deepcopy(candidate)
    missing_identity["reactions"][0]["reactants"][0]["identity_evidence"] = []
    linked, meta = apply_review(
        missing_identity,
        {
            "reviews": [
                {"reaction_id": "r1", "verdict": "keep", "evidence": evidence},
            ]
        },
        source,
    )
    assert linked["reactions"][0]["reactants"][0]["identity_evidence"][0]["quote"] == "Table 1"
