import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CORPUS = ROOT.parent / "2026-11-17-cpa-all-pdfs" / "data"
# Freeze these before inference. Targets are scoring-only and do not leave the pilot directory.
CASES = [
    ("e2c9502da59a410b", "Table 1", [2]),
    ("e3e3491228ff983d", "Table 1", [2]),
    ("c354e168b08d111c", "Table 1", [3]),
    ("8d476423856418bc", "Scheme 2", [5]),
    ("0668636c1f6a2d66", "Scheme 1", [2]),
    ("7cf682a71e0c8e68", "Scheme 3", [3]),
    ("f1bfda91edb4f06e", "Scheme 2", [2]),
    ("468abc271edd2de9", "Scheme 2", [2]),
    ("c7579de27e0d8a32", "Scheme 2", [2, 3]),
    ("55d71ebbca98111a", "Figure 2", [3]),
]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def write(name, obj):
    (ROOT / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")

def run(*args):
    return subprocess.run(args, check=True, capture_output=True).stdout.decode("utf-8")

def screen(page, index, count):
    text = re.split(r"(?im)^\s*(references(?: and notes)?|acknowledg(?:e)?ments)\s*$", page)[0]
    pct = len(re.findall(r"\b\d+(?:\.\d+)?\s*%", text))
    caption = bool(re.search(r"(?im)^\s*(?:Scheme|Fig(?:ure)?\.?|Table)\s*[S]?\d+\b", text))
    outcome = bool(re.search(r"(?i)\byield\b|enantioselectivity|\bsubstrate scope\b", text))
    scanned = len(page.strip()) < 250
    return scanned or (caption and (outcome or pct >= 2)) or (outcome and pct >= 3)

def main():
    inventory = {x["paper_id"]: x for x in json.loads((CORPUS / "pdf_inventory.json").read_text())}
    curated = [json.loads(line) for line in (CORPUS / "curated_primary.jsonl").open()]
    papers, gold = [], {}
    for ident, target, pages in CASES:
        info = inventory[ident]
        pdf = Path(info["source_pdf"])
        assert sha(pdf.read_bytes()) == info["sha256"]
        folder = ROOT / "inputs" / ident
        folder.mkdir(parents=True, exist_ok=True)
        started = time.monotonic()
        raw = run("pdftotext", "-layout", str(pdf), "-")
        document = raw.split("\f")
        if not document[-1].strip():
            document.pop()
        assert len(document) == info["pages"]
        selected, scan = [], []
        for page_no, page in enumerate(document, 1):
            (folder / f"p{page_no:02d}.txt").write_text(page)
            if screen(page, page_no, len(document)):
                selected.append(page_no)
            if len(page.strip()) < 250:
                scan.append(page_no)
        extract_seconds = time.monotonic() - started
        # Gold pages are also rendered for independent visual review, never included by the screen.
        for page in sorted(set(selected) | set(pages)):
            run("pdftoppm", "-f", str(page), "-l", str(page), "-r", "144", "-jpeg",
                "-jpegopt", "quality=88", "-singlefile", str(pdf), str(folder / f"p{page:02d}"))
        compact = target.replace(" ", "").lower()
        rows = {}
        for row in curated:
            source = str(row.get("source_row", ""))
            if row["paper_id"] != ident or not source.lower().startswith(compact+"-"):
                continue
            if row.get("yield_basis") not in {"isolated", "nmr", "NMR", "hplc", "HPLC", "gc", "GC", "reported_unspecified"}:
                continue
            if not isinstance(row.get("target_yield_pct"), (int, float)):
                continue
            key = source.split("-", 1)[1]
            if key in rows and rows[key]["yield_pct"] != row["target_yield_pct"]:
                raise ValueError(f"Conflicting reference: {ident} {key}")
            rows[key] = {"yield_pct": row["target_yield_pct"], "basis": row["yield_basis"],
                         "product_smiles": row.get("product_smiles"), "product_label": row.get("source_product_label"),
                         "source": row["source_location"], "record_id": row["record_id"]}
        assert rows, (ident, target)
        gold[ident] = {"target": target, "pages": pages, "rows": rows}
        papers.append({"id": ident, "pdf": str(pdf), "sha256": info["sha256"], "pages": len(document),
                       "selected": selected, "scan": scan, "preflight_seconds": extract_seconds,
                       "preflight_plus_render_seconds": time.monotonic()-started})
    write("manifest.json", papers)
    write("gold.json", gold)
    print([(p["id"],p["pages"],p["selected"],len(gold[p["id"]]["rows"])) for p in papers])

if __name__ == "__main__":
    main()
