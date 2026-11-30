"""Source-backed supporting-information yield evidence without inferring a reaction."""
import re


_LABEL = r"s?[1-9]\d{0,2}[a-z]?"
_HEADING = re.compile(rf"(?<![\w'-])({_LABEL})(\.?)\s*$", re.I)
_PROSE = re.compile(r"\b(?:NMR|yield|reactions?|spectra|were|was|table|fig(?:ure)?|including)\b", re.I)
_MEASURED_YIELD = re.compile(
    rf"\b\d+(?:[.,]\d+)?\s*(?:mg|g)\s*\(\s*((?:[<>]=?\s*)?\d+(?:\.\d+)?\s*%)\s+"
    rf"(?:isolated\s+)?yield(?:\s+for\s+({_LABEL}(?:\s*/\s*{_LABEL})+))?\s*\)", re.I,
)
_INLINE_YIELD = re.compile(
    rf"^(?P<name>.*?)\s*\((?P<label>{_LABEL})\)\s*:\s*"
    r"(?:\d+(?:[.,]\d+)?\s*(?:mg|g)\s*[,;]\s*)?"
    r"(?P<value>[<>≤≥]?\s*\d{1,3}(?:\.\d+)?\s*%)\s+(?:(?P<basis>isolated)\s+)?yield\b",
    re.I,
)
_QUANTITY_HEADING = re.compile(rf"^(?P<name>.+?)\s*\((?P<label>{_LABEL})\)\s*[:.]?$", re.I)
_HEADING_QUANTITIES = re.compile(
    r"^[a-z][a-z -]{0,50},\s*(?P<mass>\d+(?:[.,]\d+)?\s*(?:mg|g))\s*,\s*"
    r"(?P<amount>\d+(?:[.,]\d+)?\s*(?:[µμu]mol|mmol|mol))\s*,\s*"
    r"(?P<value>[<>≤≥]?\s*\d{1,3}(?:\.\d+)?\s*%)\s*\.?$", re.I,
)
_PROSE_YIELD = re.compile(
    rf"\b(?:afford(?:ed)?|giv(?:e|ing)|gave|furnish(?:ed)?)\s+(?:the\s+)?"
    rf"(?P<label>{_LABEL})(?![\w/-])"
    r"(?:\s+as\s+(?:[a-z]+(?:-[a-z]+)*\s+){1,8})?\s*"
    r"\(\s*(?P<value>[<>≤≥]?\s*\d{1,3}(?:\.\d+)?\s*%)\s+(?:(?P<basis>isolated)\s+)?yield\s*\)",
    re.I,
)
_GIVE_PRODUCT = r"\b(?:afford(?:ed)?|giv(?:e|ing)|gave|furnish(?:ed)?)\s+(?:the\s+)?"
_PROSE_PRODUCT_LABEL = rf"(?P<label>{_LABEL})(?![\w/-])"
_PROSE_QUANTITIES_TAIL = (
    r"\(\s*(?P<mass>\d+(?:[.,]\d+)?\s*(?:mg|g))\s*,\s*"
    r"(?:(?P<amount>\d+(?:[.,]\d+)?\s*(?:[µμu]mol|mmol|mol))\s*,\s*)?"
    r"(?P<value>[<>≤≥]?\s*\d{1,3}(?:\.\d+)?\s*%)\s*\)"
)
_PROSE_QUANTITIES = re.compile(_GIVE_PRODUCT + _PROSE_PRODUCT_LABEL + r"\s*" + _PROSE_QUANTITIES_TAIL, re.I)
_NAMED_PROSE_QUANTITIES = re.compile(
    _GIVE_PRODUCT + r"(?:[a-z][a-z'-]*\s+){0,5}"
    + _PROSE_PRODUCT_LABEL
    + r"(?:\s+as\s+(?:[a-z]+(?:-[a-z]+)*\s+){1,8}(?:solid|oil|powder|crystals?))?\s*"
    + _PROSE_QUANTITIES_TAIL, re.I,
)
_UNMEASURED = re.compile(r"\b(?:did\s+not|does\s+not|fail(?:ed|s)?\s+to|expect(?:ed|s)?\s+to|"
                         r"predict(?:ed|s)?\s+to|would|could|should|might)\s*$", re.I)
_ISOLATION = re.compile(r"\b(?:purified|isolated)\b[^.;:]{0,160}$", re.I)
_PROCEDURE_ISOLATION = re.compile(
    r"\b(?:purified|purification|isolated|chromatographed)\b(?:[^.;:()]|\([^()\n]{1,120}\)){0,160}$", re.I,
)
_GENERAL_PROCEDURE = re.compile(
    rf"\b(?:general\s+)?procedure\s+[A-Z]\s+was\s+used\s+with\s+"
    rf"(?P<material>(?:ester|compound)\s+{_LABEL})(?![\w/-])", re.I,
)
_DR = re.compile(r"\bdr\s*(?:[<>≤≥]=?\s*\d+(?:\.\d+)?\s*%|\d+\s*[:/]\s*\d+)", re.I)
_CROSS_REFERENCE = re.compile(
    rf"^(?P<name>.+?)\s*\((?P<label>{_LABEL}),\s*(?:Table|Scheme)\s+S?\d+"
    r",\s*entry\s+\d+[a-z]?\)\s*[:.]", re.I,
)
_REFERENCED_YIELD = re.compile(
    r"\(\s*(?:\d+(?:[.,]\d+)?\s*(?:mg|g)\s*,\s*)?"
    r"(?P<value>[<>≤≥]?\s*\d{1,3}(?:\.\d+)?\s*%)\s+"
    r"(?P<basis>isolated|(?:\d+[A-Z]\s+)?NMR)\s+yield"
    r"(?:\s*(?:,|for)\s*(?P<variant>conditions?\s+[A-Z])\b)?"
    r"(?=\s*[),])", re.I,
)
_CHARACTERIZATION = re.compile(r"\b(?:\d+[A-Z]\s*NMR(?!\s+yield)|HRMS)\b", re.I)
_PAGE_MARKER = re.compile(r"(?:S\d+|[\d ]+)\Z", re.I)
_SCALE = re.compile(r"\b(?:reaction\s+)?scale\s+(?:was\s+|of\s+)?(\d+(?:\.\d+)?\s*(?:[µμu]mol|mmol|mol))\b", re.I)
_VARIANT = re.compile(r"\bconditions?\s+[A-Z]\b", re.I)
_PRECIPITATION = re.compile(r"\b(?:precipitation|precipitated)\b", re.I)
_PERCENT = r"[<>≤≥]?\s*\d{1,3}(?:\.\d+)?\s*%"
_MASS = r"\d+(?:\.\d+)?\s*(?:[µμm]g|g)"
_ENTRY_HEADING = re.compile(r"^(?P<name>.+?)\s*\((?P<table>Table\s+S?\d+),\s*entry\s+(?P<entry>\d+[a-z]?)\)\.?$", re.I)
_TITLE_COMPOUND = re.compile(
    rf"\b(?:afford(?:ed)?|giv(?:e|en)|gave|provid(?:e|ed)|furnish(?:ed)?)\s+the\s+title compound\s+as\s+"
    rf"(?:an?\s+)?[a-z -]{{1,40}}\(\s*(?P<mass>{_MASS})\s*,\s*(?P<value>{_PERCENT})\s*\)", re.I,
)
_LETTERED_HEADING = re.compile(r"^\d+(?:\.\d+)+\.?\s+.+\(([A-Z]\d{1,3})\)\.?$")
_NAMED_YIELD = re.compile(
    rf"\b(?P<label>[a-z]\d{{1,3}})\s+was\s+(?:obtained|isolated)\s+"
    rf"with\s+the\s+yield\s+of\s+(?P<value>{_PERCENT})(?!\w)", re.I,
)
_SHORTHAND_YIELD = re.compile(
    rf"^(?P<name>.+?)\s*\((?P<label>{_LABEL})\)\s*:\s*H\s*=\s*(?P<value>{_PERCENT})(?=\s*[.;]|\s*$)", re.I,
)


def collect_contextual_si_yields(pages, doc_tag):
    """Read measurements missed by the line-local rules, with their printed context."""
    for page, lines in enumerate(pages, 1):
        heading = None
        for index, line in enumerate(lines):
            if match := _ENTRY_HEADING.fullmatch(line) or _LETTERED_HEADING.fullmatch(line):
                heading = (index, line, match)
                continue
            if match := _SHORTHAND_YIELD.match(line):
                yield _yield_row([match["label"].lower()], match["value"], doc_tag, page, {
                    "quote": match[0], "line": index + 1, "source": "native PDF text",
                    "notation": "H",
                })
            if not heading:
                continue
            _, heading_text, header = heading
            previous = lines[index - 1] if index else ""
            if header.re is _ENTRY_HEADING:
                if index - heading[0] > 12:
                    continue
                match = _TITLE_COMPOUND.search(f"{previous} {line}")
                if not match or match.end() <= len(previous):
                    continue
                row = {
                    "entry": header["entry"], "doc": doc_tag, "page": page,
                    "products": [{"name": header["name"], "label": None}],
                    "source_reference": f'{header["table"]}, entry {header["entry"]}',
                    "additional_info": [{"role": "yield", "text": match["value"]}],
                    "conditions": [{"role": "mass", "text": match["mass"]}],
                }
            else:
                match = _NAMED_YIELD.search(line)
                if not match or match["label"].casefold() != header[1].casefold():
                    continue
                row = _yield_row([header[1].lower()], match["value"], doc_tag, page, {})
            row["evidence"] = {"quote": match[0], "line": index + 1, "product_heading": heading_text,
                               "heading_page": page, "source": "native PDF text", "source_kind": "procedure"}
            yield row
            heading = None


def _procedure_fields(prefix, variant):
    """Bind common fields only when a procedure does not name competing variants."""
    fields = []
    scales = {scale[1].casefold(): scale for scale in _SCALE.finditer(prefix)}
    if len(scales) == 1:
        scale = next(iter(scales.values()))
        fields.append({"role": "scale", "text": scale[1], "quote": scale[0]})
    variants = {v[0].casefold(): v[0] for v in _VARIANT.finditer(prefix)}
    if not variant and len(variants) == 1:
        variant = next(iter(variants.values()))
    if variant:
        fields.append({"role": "variant", "text": variant})
    isolation = _PRECIPITATION.search(prefix)
    if isolation and (not variants or variant and set(variants) == {variant.casefold()}):
        fields.append({"role": "isolation", "text": isolation[0], "quote": isolation[0]})
    return fields


def link_si_products(rows, registry):
    """Attach document-level structure provenance to explicitly labeled SI products."""
    for row in rows:
        for product in row["products"]:
            entry = registry.get(product.get("label"))
            if entry and not entry.get("ambiguous") and not entry.get("conflicts"):
                product["smiles"] = entry["smiles"]
                product["smiles_source"] = "label registry"
                product["label_structure_from"] = {
                    key: entry[key] for key in ("origin", "figure_id", "named_in") if entry.get(key)
                }


def _inline_yield(text, previous, next_text, emphasized):
    """Recognize a printed compound heading with its immediately stated yield."""
    match = _INLINE_YIELD.match(text) or _INLINE_YIELD.match(f"{text}\n{next_text}")
    if match:
        name = match["name"].strip() or previous
        if not re.search(r"[A-Za-z]{4}", name) or _PROSE.search(name):
            return None
        label = match["label"].lower()
        if re.search(rf"(?<!\w){re.escape(label)}(?!\w)", emphasized, re.I):
            quote = match[0] if match["name"].strip() else f"{previous}\n{match[0]}"
            return label, match["value"].strip(), quote, match["basis"]
    return None


def _yield_row(labels, value, doc_tag, page_number, evidence, basis=None):
    measurement = {"role": "yield", "text": value}
    if basis:
        measurement["basis"] = basis
    return {"entry": "/".join(labels), "doc": doc_tag, "page": page_number,
            "products": [{"label": label} for label in labels],
            "additional_info": [measurement], "evidence": evidence}


def _emphasized(line, is_bold):
    return "".join(c["text"] if is_bold(c["fontname"]) else " " for c in line["chars"])


def _adjacent(first, second):
    return (first is not None and second is not None and "bottom" in first and "top" in second
            and 0 <= second["top"] - first["bottom"] <= 1.5 * (first["bottom"] - first["top"]))


def _heading_yield(line, previous_line, is_bold, doc_tag, page_number):
    if not _adjacent(previous_line, line):
        return None
    heading_text = previous_line["text"].strip()
    heading = _QUANTITY_HEADING.fullmatch(heading_text)
    text = line["text"].strip()
    quantities = _HEADING_QUANTITIES.fullmatch(text)
    if not heading or not quantities or not re.search(r"[A-Za-z]{4}", heading["name"]) or _PROSE.search(heading["name"]):
        return None
    label = heading["label"].lower()
    if not re.search(rf"(?<!\w){re.escape(label)}(?!\w)", _emphasized(previous_line, is_bold), re.I):
        return None
    evidence = {"quote": text, "product_heading": heading_text, "heading_page": page_number}
    row = _yield_row([label], quantities["value"], doc_tag, page_number, evidence)
    row["conditions"] = [{"role": field, "text": quantities[field]} for field in ("mass", "amount")]
    return row


def _prose_yields(text, line, previous_line, next_line, is_bold, extended=False, before_previous=None):
    """Bind an explicitly identified product to the yield in the same nearby clause."""
    following = next_line["text"].strip() if _adjacent(line, next_line) else ""
    preceding = previous_line["text"].strip() + "\n" if _adjacent(previous_line, line) else ""
    clause = f"{text}\n{following}"
    quantities = _NAMED_PROSE_QUANTITIES if extended else _PROSE_QUANTITIES
    matches = sorted([*_PROSE_YIELD.finditer(clause), *quantities.finditer(clause)], key=lambda m: m.start())
    for match in matches:
        if match.start() >= len(text):
            break
        prefix = preceding + text[:match.start()]
        if _UNMEASURED.search(prefix):
            continue
        label = match["label"].lower()
        label_line = line if match.start("label") < len(text) else next_line
        if re.search(rf"(?<!\w){re.escape(label)}(?!\w)", _emphasized(label_line, is_bold), re.I):
            basis = match.groupdict().get("basis")
            isolation_pattern = _PROCEDURE_ISOLATION if extended else _ISOLATION
            isolation = isolation_pattern.search(prefix) if match.re is quantities else None
            evidence = {"quote": match[0]}
            if isolation:
                basis = "isolated"
                evidence["basis_quote"] = isolation[0].strip()
            fields = []
            if extended and match.re is quantities:
                fields.extend({"role": field, "text": match[field]}
                              for field in ("mass", "amount") if match[field])
                if isolation:
                    fields.append({"role": "purification", "text": evidence["basis_quote"]})
                context = prefix
                if preceding and _adjacent(before_previous, previous_line):
                    context = before_previous["text"].strip() + "\n" + context
                if procedure := _GENERAL_PROCEDURE.search(context):
                    fields.extend([{"role": "procedure", "text": procedure[0]},
                                   {"role": "material", "text": procedure["material"]}])
                if dr := _DR.search(clause[match.end():].split(". ", 1)[0]):
                    fields.append({"role": "diastereomeric_ratio", "text": dr[0]})
            yield label, match["value"].strip(), evidence, basis, fields


def collect_si_yields(pages, doc_tag, is_bold, *, extended_quantities=False):
    """Read product headings and explicitly associated yields from native page text."""
    rows = []
    pending = None
    referenced = None
    previous_body = ""
    procedure_text = ""
    for page_number, page in enumerate(pages, 1):
        previous = ""
        lines = page.extract_text_lines()
        for index, line in enumerate(lines):
            text = line["text"].strip()
            emphasized = _emphasized(line, is_bold)
            reference = _CROSS_REFERENCE.match(text)
            if (reference and not _PROSE.search(reference["name"])
                    and re.search(rf"(?<!\w){re.escape(reference['label'])}(?!\w)", emphasized, re.I)):
                referenced = (reference["label"].lower(), page_number, line["top"], page.height, reference[0])
                pending = None
                previous_body = ""
                procedure_text = text[reference.end():]
            next_line = lines[index + 1] if index + 1 < len(lines) else None
            next_text = next_line["text"].strip() if next_line else ""
            inline = _inline_yield(text, previous, next_text, emphasized)
            if inline:
                label, value, quote, basis = inline
                rows.append(_yield_row([label], value, doc_tag, page_number, {"quote": quote}, basis))
                pending = None
                referenced = None
                previous = text
                continue
            heading = _HEADING.search(text)
            if heading:
                description = text[:heading.start()].strip()
                if not description and heading[2]:
                    description = previous
                label = heading[1].lower()
                if (re.search(r"[A-Za-z]{4}", description) and not _PROSE.search(description)
                        and re.search(rf"(?<!\w){re.escape(label)}(?!\w)", emphasized, re.I)):
                    pending = (label, page_number, line["top"], page.height, f"{description} {label}")
                    referenced = None

            previous_line = lines[index - 1] if index else None
            if extended_quantities and (row := _heading_yield(line, previous_line, is_bold, doc_tag, page_number)):
                rows.append(row)
                pending = referenced = None
            before_previous = lines[index - 2] if index > 1 else None
            prose = list(_prose_yields(text, line, previous_line, next_line, is_bold,
                                       extended_quantities, before_previous))
            if prose:
                for label, value, evidence, basis, fields in prose:
                    row = _yield_row([label], value, doc_tag, page_number, evidence, basis)
                    if fields:
                        row["conditions"] = fields
                    rows.append(row)
                pending = None
                referenced = None
            if referenced and not _PAGE_MARKER.fullmatch(text):
                label, heading_page, top, height, heading_text = referenced
                nearby = ((heading_page == page_number and line["top"] - top <= 0.39 * height)
                          or (heading_page + 1 == page_number and top >= 0.58 * height
                              and line["top"] <= 0.4 * page.height))
                if nearby:
                    clause = f"{previous_body}\n{text}"
                    for match in _REFERENCED_YIELD.finditer(clause):
                        if match.end() <= len(previous_body):
                            continue
                        basis = "NMR" if match["basis"].upper().endswith("NMR") else "isolated"
                        evidence = {"quote": match[0], "product_heading": heading_text, "heading_page": heading_page}
                        row = _yield_row([label], match["value"].strip(), doc_tag, page_number, evidence, basis)
                        prefix = procedure_text[:-len(previous_body)] if previous_body else procedure_text
                        fields = _procedure_fields(prefix + clause[:match.start()], match["variant"])
                        if fields:
                            row["conditions"] = fields
                        rows.append(row)
                    if not reference:
                        procedure_text += "\n" + text
                if not nearby or _CHARACTERIZATION.search(text):
                    referenced = None
                previous_body = text
            value = _MEASURED_YIELD.search(text)
            if value:
                labels = re.split(r"\s*/\s*", value[2].lower()) if value[2] else []
                heading_evidence = {}
                if pending:
                    label, heading_page, top, height, heading_text = pending
                    nearby = ((heading_page == page_number and line["top"] - top <= 0.39 * height)
                              or (heading_page + 1 == page_number and top >= 0.58 * height
                                  and line["top"] <= 0.4 * page.height))
                    if nearby and (not labels or label in labels):
                        heading_evidence = {"product_heading": heading_text, "heading_page": heading_page}
                        if not labels:
                            labels = [label]
                if labels:
                    evidence = {"quote": value[0], **heading_evidence}
                    rows.append(_yield_row(labels, value[1], doc_tag, page_number, evidence))
                    pending = None
            previous = text
    return rows
