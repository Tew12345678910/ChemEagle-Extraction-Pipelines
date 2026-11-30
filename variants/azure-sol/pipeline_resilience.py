"""Small, dependency-free guards for ChemEAGLE agent orchestration."""

from __future__ import annotations

import json
from typing import Any, Iterable, Optional


def valid_graph_payload(symbols: Any, coords: Any, edges: Any) -> bool:
    """Return whether a molecular graph has mutually consistent dimensions."""
    if not all(isinstance(value, list) for value in (symbols, coords, edges)):
        return False
    size = len(symbols)
    if size == 0 or len(coords) != size or len(edges) != size:
        return False
    if any(not isinstance(coord, (list, tuple)) or len(coord) < 2 for coord in coords):
        return False
    return all(isinstance(row, list) and len(row) == size for row in edges)


def valid_coref_group(group: Any, bbox_count: int) -> bool:
    """Return whether a coreference group has in-range molecule/label indices."""
    if not isinstance(group, (list, tuple)) or len(group) < 2:
        return False
    return all(
        isinstance(index, int) and not isinstance(index, bool) and 0 <= index < bbox_count
        for index in group
    )


def parse_json_object(content: Any) -> Optional[dict]:
    """Parse a JSON object, tolerating prose or fenced wrappers.

    Truncated JSON deliberately returns ``None``. Callers can then use
    deterministic specialist output instead of aborting an extraction.
    """
    if not isinstance(content, str) or not content.strip():
        return None
    text = content.strip()
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    for offset, character in enumerate(text):
        if character != "{":
            continue
        try:
            parsed, _ = decoder.raw_decode(text[offset:])
        except json.JSONDecodeError:
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


def fallback_agent_names(attempted: Iterable[str]) -> list[str]:
    """Return progressively simpler extraction agents not already attempted."""
    attempted_set = set(attempted)
    return [
        name
        for name in ("get_full_reaction_template", "get_multi_molecular_full")
        if name not in attempted_set
    ]
