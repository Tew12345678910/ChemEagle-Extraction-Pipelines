"""Normalize tabulated outcomes and compound roles."""

import json
import re
import unicodedata


_OUTCOME_HEADER = re.compile(
    r"(?:(?:isolated|product|overall|combined|relative|GC|NMR)[ \t]+)*"
    r"(?:yields?|conversion|selectivity)(?:[a-z](?:,[a-z])?)?[ \t]*"
    r"(?:of[ \t]+[^\n()%\[\]]+(?=\(|\[))?"
    r"(?:(?:\([^\n]*%[^\n]*\)|\[[^\n]*%[^\n]*\]|%)(?:[a-z](?:,[a-z])?)?)?",
    re.I,
)
_RECOVERY_BASIS = re.compile(
    r"^(?:recovered\s+(?:starting\s+)?material\b|recovery\s+of\b|"
    r"unreacted\s+(?:starting\s+)?material\b)", re.I,
)


def is_table(figure):
    return figure.get("kind") == "Table" or str(figure.get("detector_label") or "").casefold() == "table"


def is_outcome_header(value):
    return isinstance(value, str) and bool(_OUTCOME_HEADER.fullmatch(unicodedata.normalize("NFKC", value).strip()))


def remove_outcome_product_labels(products):
    """Keep the extracted chemistry and retain a trace of rejected column labels."""
    for product in products:
        label = product.get("label")
        if is_outcome_header(label):
            product["label"] = None
            product["label_rejected"] = {"value": label, "reason": "table outcome header"}


def _compound_label(value):
    return unicodedata.normalize("NFKC", str(value or "")).strip().casefold()


def separate_recovered_material(record):
    """Keep recovery measurements with their starting material and measured basis."""
    measurements = [item for field in ("additional_info", "conditions") for item in record.get(field, [])]
    recoveries = [item for item in measurements
                  if item.get("role") in ("recovery", "recovered")
                  or (item.get("role") == "yield" and _RECOVERY_BASIS.match(str(item.get("basis") or "").strip()))]
    if not recoveries:
        return
    products = record.get("products", [])
    reactant_labels = {_compound_label(m.get("label")) for m in record.get("reactants", [])} - {""}
    shared = [m for m in products if _compound_label(m.get("label")) in reactant_labels]
    product_yields = [item for item in measurements if item.get("role") == "yield" and item not in recoveries]
    yield_labels = {_compound_label(item.get("product_label") or item.get("label")) for item in product_yields}
    for item in recoveries:
        legacy_label = item.pop("product_label", None)
        label = item.get("label") or legacy_label
        item["role"] = "recovery"
        if not label and len(shared) == 1:
            label = shared[0]["label"]
        if label:
            item["label"] = label
            key = _compound_label(label)
            # An unbound yield needs the original product candidates for review.
            if key not in yield_labels and "" not in yield_labels:
                record["products"] = [m for m in record.get("products", [])
                                      if _compound_label(m.get("label")) != key]


def deduplicate_shared_recovery(records):
    """Keep a row-level recovery once when the model emits one record per product."""
    seen = set()
    for record in records:
        evidence = record.get("evidence")
        entry = record.get("entry")
        if not entry or not isinstance(evidence, dict) or not evidence.get("quote"):
            continue
        conditions = [field for field in record.get("conditions", []) if field.get("role") != "recovery"]
        scope = json.dumps([entry, evidence, record.get("reactants"), conditions], sort_keys=True)
        for field in ("additional_info", "conditions"):
            kept = []
            for measurement in record.get(field, []):
                if measurement.get("role") == "recovery" and measurement.get("label"):
                    key = scope, json.dumps(measurement, sort_keys=True)
                    if key in seen:
                        continue
                    seen.add(key)
                kept.append(measurement)
            record[field] = kept
