"""Portable output from the PDF text and layout stage."""

import hashlib
import json
from pathlib import Path


BUNDLE_NAME = "layout-bundle.json"
BUNDLE_VERSION = 7
_FIGURE_IMAGES = ("image", "previous_page_image")


def _inputs(files):
    inputs = []
    for tag, source in files:
        digest = hashlib.sha256()
        with Path(source).open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        inputs.append({"doc": tag, "sha256": digest.hexdigest()})
    return inputs


def prepare_layout_bundle(directory, files, settings, parse_document):
    root = Path(directory).resolve()
    root.mkdir(parents=True)
    sources = _inputs(files)
    doc = parse_document(files, str(root), **settings)
    for figure in doc["figures"]:
        for field in _FIGURE_IMAGES:
            if field in figure:
                figure[field] = str(Path(figure[field]).relative_to(root))
    bundle = {"version": BUNDLE_VERSION, "sources": sources, "settings": settings, "document": doc}
    temporary = root / (BUNDLE_NAME + ".tmp")
    temporary.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
    temporary.replace(root / BUNDLE_NAME)


def load_layout_bundle(directory, files, settings):
    root = Path(directory).resolve()
    bundle = json.loads((root / BUNDLE_NAME).read_text(encoding="utf-8"))
    if bundle.get("version") != BUNDLE_VERSION:
        raise ValueError("Unsupported PDF layout bundle version")
    if bundle["sources"] != _inputs(files) or bundle["settings"] != settings:
        raise ValueError("PDF layout bundle does not match the input PDFs or extraction settings")
    doc = bundle["document"]
    for item, (_, source) in zip(doc["files"], files, strict=True):
        item["path"] = str(Path(source).resolve())
    for figure in doc["figures"]:
        for field in _FIGURE_IMAGES:
            if field in figure:
                relative = Path(figure[field])
                image = (root / relative).resolve()
                if relative.is_absolute() or not image.is_relative_to(root / "crops") or not image.is_file():
                    raise ValueError(f"Invalid or missing crop in PDF layout bundle: {relative}")
                figure[field] = str(image)
    return doc
