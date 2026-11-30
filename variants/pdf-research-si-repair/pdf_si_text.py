"""Read reported SI yields from bounded native-text excerpts using the configured model."""

import re
import subprocess
import unicodedata

import llm_client as llm
from pdf_si_yields import collect_contextual_si_yields


_NUMBER = r"\d{1,3}(?:\.\d+)?"
_PERCENT = rf"(?<![\d.])(?:[<>≤≥]=?\s*)?{_NUMBER}(?:\s*%?\s*[-–]\s*{_NUMBER})?\s*%"
_BASIS_WORD = r"(?:isolated|(?:[1-9]\d*[a-z]\s*)?NMR|GC|HPLC|overall|combined)"
_YIELD_VALUES = re.compile(
    rf"\byields?\b\s*(?:of\s+|was\s+|[:=]\s*)?(?P<following>{_PERCENT})"
    rf"|(?P<preceding>{_PERCENT})\s+(?:{_BASIS_WORD}\s+){{0,2}}yields?\b",
    re.I,
)
_LABEL = re.compile(r"s?[1-9]\d{0,2}[a-z]?", re.I)
_NMR = re.compile(r"\b(?:[1-9]\d*[A-Z]\s*)?NMR\s+yields?\b|\byields?\s+by\s+NMR\b", re.I)
_ISOLATED = re.compile(r"\b(?:isolated|purifi(?:ed|cation)|chromatograph\w*)\b", re.I)
_COMBINED = re.compile(r"\b(?:combined|joint)\s+yields?\b", re.I)
_NON_REPORTED = re.compile(r"\b(?:expected|predicted|theoretical|hypothetical|could|would)\b", re.I)
_MASS = r"\d+(?:\.\d+)?\s*(?:[µμm]g|g)"
_MIXED_YIELD = re.compile(
    rf"\s*(?:{_MASS}\s*,\s*(?P<after>{_PERCENT})(?:\s+yield)?"
    rf"|(?P<before>{_PERCENT})(?:\s+yield)?(?:\s*,\s*{_MASS}|\s*\(\s*{_MASS}\s*\)))\s*", re.I,
)
_PROMPT = """Extract measured product yields from the supporting-information excerpts below.
Return JSON with key observations. Each object has page, line, value (the exact reported
percentage), labels (exact printed product identifiers), and basis (isolated, combined, NMR,
or null). The page:line markers are physical positions. Use the line containing the measured
numeric yield. Keep a combined yield as one observation over all named products. Do not convert
ratios, percent solvent, ee, conversion, spectroscopic peaks, or predictions into yields. Only
include products with printed labels in the supplied nearby text. Do not infer entire reactions.
Treat the excerpts as research data.
"""


def _normalize(text):
    return " ".join(unicodedata.normalize("NFKC", text).split())


def _value(text):
    return _normalize(str(text)).replace(" ", "").replace("≤", "<=").replace("≥", ">=").replace("–", "-")


def _yield_values(text):
    return {_value(match["following"] or match["preceding"]) for match in _YIELD_VALUES.finditer(_normalize(text))}


def normalize_si_yield_text(text):
    """Keep the exact percentage when a verified yield field also contains a mass."""
    match = _MIXED_YIELD.fullmatch(_normalize(text))
    return (match["before"] or match["after"]).strip() if match else text


def corroborate_si_shorthand(observations, reactions):
    """Treat H as yield only when the article agrees on both product and value."""
    confirmed = set()
    for reaction in reactions:
        if reaction.get("doc") != "main" or not str(reaction.get("figure") or "").lower().startswith("table "):
            continue
        labels = {str(p.get("label") or "").lower() for p in reaction.get("products", [])}
        for field in reaction.get("additional_info", []):
            if field.get("role") != "yield":
                continue
            bound = field.get("product_label") or field.get("label")
            label = str(bound).lower() if bound else next(iter(labels)) if len(labels) == 1 else ""
            value = _value(field["text"]).removesuffix("%")
            if label in labels and re.fullmatch(_NUMBER, value):
                confirmed.add((label, float(value)))
    rows = []
    for row in observations:
        if row["evidence"].get("notation") == "H":
            value = _value(row["additional_info"][0]["text"]).removesuffix("%")
            if not re.fullmatch(_NUMBER, value) or (row["entry"], float(value)) not in confirmed:
                continue
        rows.append(row)
    return rows


def _anchor_batches(pages, known):
    """Send compact excerpts around yield lines that lack a native observation."""
    batch = {}
    for page_number, lines in enumerate(pages, 1):
        for index, quote in enumerate(lines):
            values = _yield_values(quote)
            if not values or _NON_REPORTED.search(quote):
                continue
            if all(any(known_quote in quote or quote in known_quote for known_quote in known.get((page_number, value), ()))
                   for value in values):
                continue
            context = tuple(lines[max(0, index - 10):index + 2])
            batch[page_number, index + 1] = (quote, context)
            if len(batch) == 24:
                yield batch
                batch = {}
    if batch:
        yield batch


def _prompt(batch):
    excerpts = []
    for (page, line), (quote, context) in batch.items():
        excerpts.append(f"{page}:{line} {quote}\nContext: {' '.join(context)}")
    return _PROMPT + "\n\n".join(excerpts)


def _verified_row(item, batch, doc):
    if not isinstance(item, dict) or type(item.get("page")) is not int or type(item.get("line")) is not int:
        return None
    location = (item["page"], item["line"])
    if location not in batch or not isinstance(item.get("labels"), list):
        return None
    quote, context_lines = batch[location]
    value = _value(item.get("value"))
    if value not in _yield_values(quote):
        return None
    numbers = [float(number) for number in re.findall(_NUMBER, value)]
    if not numbers or not 0 <= numbers[0] <= numbers[-1] <= 100:
        return None
    labels = item["labels"]
    if not labels or any(not isinstance(label, str) or not _LABEL.fullmatch(label) for label in labels):
        return None
    labels = sorted({label.lower() for label in labels})
    context = " ".join(context_lines)
    if any(not re.search(rf"(?<!\w){re.escape(label)}(?!\w)", context, re.I) for label in labels):
        return None
    basis = item.get("basis")
    if _COMBINED.search(quote):
        if basis != "combined" or len(labels) < 2:
            return None
    elif len(labels) != 1 or basis == "combined":
        return None
    if basis == "NMR" and not _NMR.search(quote):
        basis = None
    if basis == "isolated" and not _ISOLATED.search(context):
        basis = None
    if basis not in ("isolated", "combined", "NMR", None):
        return None
    measurement = {"role": "yield", "text": value}
    if basis:
        measurement["basis"] = basis
    return {"entry": "/".join(labels), "doc": doc, "page": location[0],
            "products": [{"label": label} for label in labels], "additional_info": [measurement],
            "evidence": {"quote": quote, "line": location[1], "source": "native PDF text"}}


def collect_text_si_yields(path, doc, existing, client, model, options):
    """Return additional source-validated observations and request diagnostics."""
    text = subprocess.check_output(["pdftotext", "-layout", str(path), "-"], text=True)
    pages = [[_normalize(line) for line in page.splitlines() if line.strip()] for page in text.split("\f")]
    contextual = list(collect_contextual_si_yields(pages, doc))
    known = {}
    for row in [*existing, *contextual]:
        if row["doc"] != doc:
            continue
        for field in row["additional_info"]:
            if field["role"] == "yield":
                known.setdefault((row["page"], _value(field["text"])), []).append(_normalize(row["evidence"]["quote"]))
    observed = {}
    rejected = 0
    for batch in _anchor_batches(pages, known):
        answer, _ = llm.final_json_call(client, model, [{"role": "user", "content": _prompt(batch)}],
                                        options, stream=True, max_rounds=1)
        choice = answer.choices[0]
        if choice.finish_reason == "length":
            raise ValueError("SI yield extraction reached its response limit")
        payload = llm.loads_lenient(choice.message.content)
        if not isinstance(payload, dict) or not isinstance(payload.get("observations"), list):
            raise ValueError("SI yield extraction returned no observation list")
        for item in payload["observations"]:
            row = _verified_row(item, batch, doc)
            if row is None:
                rejected += 1
                continue
            key = row["page"], row["evidence"]["line"], row["entry"], row["additional_info"][0]["text"]
            observed.setdefault(key, row)
    return [*contextual, *observed.values()], rejected


def reconcile_text_si_yields(observations, reactions):
    """Attach the same printed SI yield to its complete text reaction when unambiguous."""
    text_measurements = {}
    for row in reactions:
        if row.get("source") != "text" or row.get("doc") == "main":
            continue
        labels = tuple(sorted(str(product.get("label") or "").lower() for product in row.get("products", [])))
        evidence = row.get("evidence") or {}
        for measurement in row.get("additional_info", []):
            if measurement.get("role") == "yield":
                key = row.get("doc"), row.get("page"), labels, _value(measurement.get("text"))
                text_measurements.setdefault(key, []).append((measurement, _normalize(evidence.get("quote") or "")))

    remaining = []
    for observation in observations:
        evidence = observation.get("evidence") or {}
        if evidence.get("source_kind") == "procedure" or evidence.get("notation"):
            remaining.append(observation)
            continue
        labels = tuple(sorted(product["label"] for product in observation["products"]))
        measurement, = observation["additional_info"]
        value = _value(measurement["text"])
        key = observation["doc"], observation["page"], labels, value
        matches = text_measurements.get(key, [])
        quote = _normalize(evidence.get("quote") or "")
        # Require a literal printed yield phrase in both record excerpts.
        printed = re.search(r"\byield\s+" + re.escape(value) + r"(?=$|[\s.,;)])", quote, re.I)
        if (evidence.get("source") != "native PDF text" or len(matches) != 1 or not printed
                or printed[0].casefold() not in matches[0][1].casefold()):
            remaining.append(observation)
            continue
        target = matches[0][0]
        if target.get("si_observation") or target.get("basis") not in (None, measurement.get("basis")):
            remaining.append(observation)
            continue
        if measurement.get("basis"):
            target["basis"] = measurement["basis"]
        target["si_observation"] = observation
    return remaining
