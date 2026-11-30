import base64
import binascii
import ipaddress
import json
import re
from urllib.parse import urlparse

EXTRACTION_SYSTEM_PROMPT = """You are ChemEAGLE Cloud, a rigorous chemical-reaction extraction engine.
Read only the supplied figure. Return one JSON object and no prose. Do not infer compounds or
conditions that are not visible. Preserve stereochemistry where legible. Use null or an empty array
when evidence is absent. Each reaction must follow this schema:
{
  "reactions": [{
    "reaction_id": "r1",
    "reactants": [{"label": "visible label or null", "name": "name or null", "smiles": "SMILES or null"}],
    "products": [{"label": "visible label or null", "name": "name or null", "smiles": "SMILES or null"}],
    "reagents": ["visible reagent"],
    "solvents": ["visible solvent"],
    "catalysts": ["visible catalyst"],
    "temperature": "visible value or null",
    "time": "visible value or null",
    "yield": "visible value or null",
    "notes": ["uncertainty or unresolved R-group"],
    "confidence": 0.0
  }]
}
Confidence is between 0 and 1 and must decrease for illegible or ambiguous structures."""

VALIDATION_SYSTEM_PROMPT = """You validate chemical reaction extraction against the supplied image.
Correct the candidate using only visible evidence. Remove hallucinated names, SMILES, conditions,
and reactions. Preserve uncertain visible labels in notes instead of guessing. Return exactly one
JSON object with the same top-level {"reactions": [...]} schema and no prose."""

ALLOWED_MIME_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}
MAX_PROVIDER_ERROR_CHARS = 600


class RequestError(ValueError):
    pass


class ProviderError(RuntimeError):
    def __init__(self, status_code, message):
        super().__init__(message)
        self.status_code = status_code


def validate_request(body, max_image_bytes=5 * 1024 * 1024):
    if not isinstance(body, dict):
        raise RequestError("request body must be a JSON object")

    provider = body.get("provider")
    source = body.get("source")
    if not isinstance(provider, dict) or not isinstance(source, dict):
        raise RequestError("provider and source objects are required")

    api_key = _required_string(provider, "api_key")
    base_url = validate_base_url(_required_string(provider, "base_url"))
    model = _required_string(provider, "model")
    mime_type = _required_string(source, "mime_type").lower()
    image_base64 = _required_string(source, "base64")

    if mime_type not in ALLOWED_MIME_TYPES:
        raise RequestError("source.mime_type must be PNG, JPEG, WebP, or GIF")

    try:
        image_bytes = base64.b64decode(image_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise RequestError("source.base64 is not valid base64") from exc
    if not image_bytes:
        raise RequestError("source.base64 must not be empty")
    if len(image_bytes) > max_image_bytes:
        raise RequestError(f"decoded image exceeds {max_image_bytes} bytes")

    options = body.get("options") or {}
    if not isinstance(options, dict):
        raise RequestError("options must be an object")

    return {
        "provider": {
            "api_key": api_key,
            "base_url": base_url,
            "model": model,
            "api_key_header": str(provider.get("api_key_header") or "authorization").lower(),
        },
        "source": {"mime_type": mime_type, "base64": image_base64},
        "options": {"validate": options.get("validate", True) is not False},
    }


def validate_base_url(value):
    parsed = urlparse(value.rstrip("/"))
    if parsed.scheme != "https" or not parsed.hostname:
        raise RequestError("provider.base_url must be a public HTTPS URL")
    hostname = parsed.hostname.lower().rstrip(".")
    if hostname == "localhost" or hostname.endswith(".local"):
        raise RequestError("provider.base_url must not target a local host")
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        address = None
    if address and not address.is_global:
        raise RequestError("provider.base_url must not target a private IP address")
    return value.rstrip("/")


def chat_completions_url(base_url):
    base_url = base_url.rstrip("/")
    return base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"


def provider_headers(provider):
    headers = {"content-type": "application/json", "accept": "application/json"}
    if provider["api_key_header"] == "api-key":
        headers["api-key"] = provider["api_key"]
    else:
        headers["authorization"] = f"Bearer {provider['api_key']}"
    return headers


def extraction_payload(model, source):
    return _vision_payload(
        model,
        EXTRACTION_SYSTEM_PROMPT,
        "Extract every reaction represented in this figure.",
        source,
    )


def validation_payload(model, source, candidate):
    candidate_json = json.dumps(candidate, separators=(",", ":"), ensure_ascii=False)
    return _vision_payload(
        model,
        VALIDATION_SYSTEM_PROMPT,
        f"Validate and correct this candidate extraction:\n{candidate_json}",
        source,
    )


def _vision_payload(model, system_prompt, text, source):
    data_url = f"data:{source['mime_type']};base64,{source['base64']}"
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": text},
                    {"type": "image_url", "image_url": {"url": data_url, "detail": "high"}},
                ],
            },
        ],
        "response_format": {"type": "json_object"},
    }


def extract_message_content(response_json):
    try:
        content = response_json["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ProviderError(502, "provider response did not contain message content") from exc

    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [part.get("text", "") for part in content if isinstance(part, dict)]
        return "".join(parts)
    raise ProviderError(502, "provider returned an unsupported message content format")


def parse_model_json(content):
    text = content.strip()
    fenced = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        text = fenced.group(1)
    try:
        value = json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise ProviderError(502, "provider returned non-JSON output") from None
        try:
            value = json.loads(text[start : end + 1])
        except json.JSONDecodeError as exc:
            raise ProviderError(502, "provider returned malformed JSON output") from exc
    if not isinstance(value, dict):
        raise ProviderError(502, "provider output must be a JSON object")
    return normalize_result(value)


def normalize_result(value):
    reactions = value.get("reactions", [])
    if not isinstance(reactions, list):
        reactions = []

    normalized = []
    for index, reaction in enumerate(reactions, start=1):
        if not isinstance(reaction, dict):
            continue
        item = dict(reaction)
        item["reaction_id"] = str(item.get("reaction_id") or f"r{index}")
        for field in ("reactants", "products"):
            values = item.get(field)
            item[field] = (
                [entry for entry in values if isinstance(entry, dict)] if isinstance(values, list) else []
            )
        for field in ("reagents", "solvents", "catalysts", "notes"):
            values = item.get(field)
            item[field] = (
                [str(entry) for entry in values if entry is not None] if isinstance(values, list) else []
            )
        confidence = item.get("confidence")
        try:
            item["confidence"] = min(1.0, max(0.0, float(confidence)))
        except (TypeError, ValueError):
            item["confidence"] = None
        normalized.append(item)
    return {"reactions": normalized}


def safe_provider_error(value):
    try:
        value = json.loads(value)
    except (TypeError, json.JSONDecodeError):
        pass
    if isinstance(value, dict):
        error = value.get("error", value)
        message = error.get("message") if isinstance(error, dict) else str(error)
    else:
        message = str(value)
    message = re.sub(r"(?i)(bearer|api[-_ ]?key)\s+[A-Za-z0-9._-]+", r"\1 [redacted]", message)
    return message[:MAX_PROVIDER_ERROR_CHARS]


def _required_string(parent, key):
    value = parent.get(key)
    if not isinstance(value, str) or not value.strip():
        raise RequestError(f"{key} must be a non-empty string")
    return value.strip()
