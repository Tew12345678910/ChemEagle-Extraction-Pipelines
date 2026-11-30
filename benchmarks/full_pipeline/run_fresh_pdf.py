"""Run paired ChemEagle PDF arms on hash-pinned articles and supporting information."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


REPO = Path(__file__).resolve().parents[2]
ARMS = {
    "baseline": ("hybrid", "gpt-6.2-sol", 1),
    "targeted-sol": ("targeted", "gpt-6.2-sol", 4),
    "targeted-luna": ("targeted", "gpt-6-luna", 4),
    "targeted-luna-56": ("targeted", "gpt-5.6-luna", 4),
    "targeted-sol-screened": ("targeted", "gpt-6.2-sol", 4),
    "optimized-sol": ("optimized", "gpt-6.2-sol", 4),
    "cascade-sol": ("cascade", "gpt-6.2-sol", 4),
}


def baseline_detections(family, output, timeout):
    """Wait for a complete detection snapshot from the same cohort's baseline."""
    baseline = output / "baseline" / family["family_id"]
    supplements = [src for src in family["sources"] if src["role"] == "SI"]
    article, = [src for src in family["sources"] if src["role"] == "article"]
    sources = [("main", article)] + [(f"si{i}" if len(supplements) > 1 else "si", src)
                                     for i, src in enumerate(supplements, 1)]
    files = {f"{tag}_{Path(src['path']).stem}_dpi200_large.json": src["pages"] for tag, src in sources}
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            snapshots = {name: json.loads((baseline / "detections" / name).read_text(encoding="utf-8"))
                         for name in files}
        except (FileNotFoundError, json.JSONDecodeError):
            snapshots = {}
        if snapshots and all(set(snapshots[name]) == {str(i) for i in range(1, pages + 1)}
                             for name, pages in files.items()):
            return snapshots
        receipt = baseline / "process-exit.json"
        if receipt.is_file() and json.loads(receipt.read_text(encoding="utf-8"))["returncode"]:
            raise RuntimeError(f"baseline ended before detection completed for {family['family_id']}")
        time.sleep(5)
    raise TimeoutError(f"timed out waiting for baseline detections for {family['family_id']}")


def run(arm, family, output, shared_detections=None):
    route, model, render_batch = ARMS[arm]
    article, = [s for s in family["sources"] if s["role"] == "article"]
    supplements = [s for s in family["sources"] if s["role"] == "SI"]
    if not supplements:
        raise ValueError(f"No supporting information for {family['family_id']}")

    dest = output / arm / family["family_id"]
    dest.mkdir(parents=True)
    if shared_detections is not None:
        cache = dest / "detections"
        cache.mkdir()
        for name, payload in shared_detections.items():
            (cache / name).write_text(json.dumps(payload), encoding="utf-8")
    args = [sys.executable, "-u", str(REPO / "main_pdf.py"), article["path"], "--out", str(dest),
            "--model", model, "--figure-route", route, "--render-batch-pages", str(render_batch),
            "--profile", str(dest / "profile.json"), "--no-network", "--no-resume"]
    if route in ("optimized", "cascade"):
        args.extend(("--figure-workers", "4"))
    screened = arm == "targeted-sol-screened"
    if screened:
        args.extend(("--screen-si-spectra", "--link-caption-labels"))
    for source in supplements:
        args.extend(["--si", source["path"]])
    print(f"start {arm} {family['family_id']}", flush=True)
    start = time.monotonic()
    env = dict(os.environ)
    if env.get("OPENAI_API_KEY") and not env.get("API_KEY"):
        env["API_KEY"] = env["OPENAI_API_KEY"]
    with (dest / "run.log").open("w", encoding="utf-8") as log:
        process = subprocess.run(args, cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT)
    receipt = {"arm": arm, "family": family["family_id"], "model": model, "route": route,
               "wall_seconds": time.monotonic() - start, "returncode": process.returncode,
               "detection_cache": "paired baseline" if shared_detections is not None else None,
               "screen_si_spectra": screened or route in ("optimized", "cascade"),
               "link_caption_labels": screened or route in ("optimized", "cascade"),
               "extract_si_yield_evidence": route in ("optimized", "cascade"),
               "figure_workers": 4 if route in ("optimized", "cascade") else 1}
    (dest / "process-exit.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"exit {arm} {family['family_id']} {process.returncode}", flush=True)
    return process.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--arm", action="append", required=True, choices=ARMS)
    parser.add_argument("--family", action="append")
    parser.add_argument("--shared-baseline-detections", action="store_true")
    parser.add_argument("--detection-wait-seconds", type=int, default=7200)
    args = parser.parse_args()
    if len(set(args.arm)) != len(args.arm):
        parser.error("arm arguments must be unique")
    if args.shared_baseline_detections and "baseline" in args.arm:
        parser.error("the baseline generates its own detections")

    families = json.loads(args.manifest.read_text(encoding="utf-8"))
    if args.family:
        families = [f for f in families if f["family_id"] in args.family]
        if len(families) != len(set(args.family)):
            parser.error("unknown or duplicate family IDs in the manifest")
    if not families:
        parser.error("no article families selected")
    for family in families:
        for source in family["sources"]:
            path = Path(source["path"])
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != source["sha256"]:
                raise ValueError(f"Source hash mismatch for {path}")
    output = args.output.resolve()
    if any((output / arm / family["family_id"]).exists() for arm in args.arm for family in families):
        parser.error("an output directory already exists for a selected arm and family")
    statuses = []
    for family in families:
        detections = baseline_detections(family, output, args.detection_wait_seconds) if args.shared_baseline_detections else None
        statuses.extend(run(arm, family, output, detections) for arm in args.arm)
    return int(any(statuses))


if __name__ == "__main__":
    raise SystemExit(main())
