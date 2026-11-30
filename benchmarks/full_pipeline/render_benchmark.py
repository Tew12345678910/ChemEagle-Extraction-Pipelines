"""Compare Poppler page batches on a manifest with pdf, sha256 and pages fields."""

import argparse
import hashlib
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from main_pdf import render_pages


def run(manifest, dpi, batch_pages):
    seconds = 0.0
    pages = []
    for source in manifest:
        page_count = source["pages"]
        images = render_pages(source["pdf"], page_count, dpi=dpi, batch_pages=batch_pages)
        for _ in range(page_count):
            start = perf_counter()
            with next(images) as image:
                image.load()
                seconds += perf_counter() - start
                pages.append((image.mode, image.size, hashlib.sha256(image.tobytes()).hexdigest()))
        images.close()
    return seconds, pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--dpi", type=int, default=200)
    parser.add_argument("--batch-pages", type=int, default=4)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1 or args.batch_pages < 1 or args.dpi < 1:
        parser.error("dpi, batch size and repeat count must be positive")

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    if not manifest:
        parser.error("the manifest must contain at least one PDF")
    for source in manifest:
        digest = hashlib.sha256(Path(source["pdf"]).read_bytes()).hexdigest()
        if digest != source["sha256"]:
            raise ValueError(f"Source hash mismatch for {source['pdf']}")

    timings = {"single_page": [], "batched": []}
    expected = None
    for repeat in range(args.repeats):
        cases = [("single_page", 1), ("batched", args.batch_pages)]
        for label, batch in cases if repeat % 2 == 0 else reversed(cases):
            seconds, pixels = run(manifest, args.dpi, batch)
            if expected is None:
                expected = pixels
            elif pixels != expected:
                raise ValueError(f"Page pixels differ in {label} repeat {repeat + 1}")
            timings[label].append(seconds)

    print(json.dumps({
        "pdfs": len(manifest), "pixel_identical_pages": len(expected), "dpi": args.dpi,
        "batch_pages": args.batch_pages, "seconds": timings,
        "median_seconds": {label: statistics.median(values) for label, values in timings.items()},
    }, indent=2))


if __name__ == "__main__":
    main()
