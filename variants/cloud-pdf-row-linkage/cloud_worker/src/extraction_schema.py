"""Compact model responses; public results still contain inline compound records."""


def obj(properties):
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def array(items):
    return {"type": "array", "items": items}


TEXT = {"type": ["string", "null"]}
BOX = {"anyOf": [array({"type": "number"}), {"type": "null"}]}
CITATION = obj(
    {
        "page_number": {"type": ["integer", "null"]},
        "block_id": TEXT,
        "quote": TEXT,
        "bbox": BOX,
    }
)
COMPOUND = obj(
    {
        "compound_id": {"type": "string"},
        "label": TEXT,
        "name": TEXT,
        "smiles": TEXT,
        "structure_status": {"type": "string", "enum": ["exact", "partial", "unresolved"]},
        "partial_smiles": TEXT,
        "substitutions": array(obj({"position": {"type": "string"}, "value": {"type": "string"}})),
        "source_page": {"type": ["integer", "null"]},
        "source_bbox": BOX,
        "structure_evidence": array(CITATION),
    }
)
LINK = obj(
    {
        "compound_id": {"type": "string"},
        "identity_evidence": array(CITATION),
        "measured": {"type": ["boolean", "null"]},
    }
)
SCALAR_FIELDS = (
    "temperature",
    "time",
    "yield",
    "yield_type",
    "ee",
    "er",
    "dr",
    "catalyst_loading",
    "concentration",
    "analytical_method",
    "record_type",
    "source_reference",
    "entry_label",
)
ROW = obj(
    {
        "reaction_id": {"type": "string"},
        "source_bbox": BOX,
        **{
            field: array(LINK)
            for field in ("reactants", "products", "catalyst_structures", "reagent_structures")
        },
        **{
            field: array({"type": "string"})
            for field in ("reagents", "solvents", "catalysts", "amounts", "notes")
        },
        **{field: TEXT for field in SCALAR_FIELDS},
        "source_page": {"type": ["integer", "null"]},
        "field_evidence": array(obj({"field": {"type": "string"}, "citations": array(CITATION)})),
        "confidence": {"type": ["number", "null"]},
    }
)
EXTRACTION_SCHEMA = obj({"compounds": array(COMPOUND), "reactions": array(ROW)})
STRUCTURE_SCHEMA = obj(
    {
        "compounds": array(
            {
                "anyOf": [
                    obj(
                        {
                            **COMPOUND["properties"],
                            "structure_status": {"type": "string", "enum": ["exact"]},
                            "smiles": {"type": "string"},
                        }
                    ),
                    obj(
                        {
                            **COMPOUND["properties"],
                            "structure_status": {"type": "string", "enum": ["partial", "unresolved"]},
                            "smiles": {"type": "null"},
                        }
                    ),
                ]
            }
        ),
    }
)
REVIEW_SCHEMA = obj(
    {
        "compounds": array(COMPOUND),
        "reviews": array(
            obj(
                {
                    "reaction_id": {"type": "string"},
                    "verdict": {"type": "string", "enum": ["keep", "correct", "reject"]},
                    "reason": TEXT,
                    "evidence": array(CITATION),
                    "replacement": {"anyOf": [ROW, {"type": "null"}]},
                }
            )
        ),
    }
)


def response_format(name, schema):
    return {"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}}
