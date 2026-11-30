"""Compare Azure and local ChemEAGLE runs on the same image set."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import statistics
import time
from pathlib import Path
from typing import Any, Callable


def _run_once(
    backend: str,
    image_path: str,
    runner: Callable[[str], dict],
    repeat: int,
) -> dict[str, Any]:
    started = time.perf_counter()
    captured_logs = io.StringIO()
    try:
        with contextlib.redirect_stdout(captured_logs):
            result = runner(image_path)
        return {
            "backend": backend,
            "image": image_path,
            "repeat": repeat,
            "seconds": round(time.perf_counter() - started, 3),
            "ok": True,
            "reaction_count": len(result.get("reactions", []))
            if isinstance(result, dict)
            else None,
            "result": result,
        }
    except Exception as exc:
        failure = {
            "backend": backend,
            "image": image_path,
            "repeat": repeat,
            "seconds": round(time.perf_counter() - started, 3),
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
        }
        log_tail = captured_logs.getvalue()[-2000:].strip()
        if log_tail:
            failure["diagnostic_log_tail"] = log_tail
        return failure


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run ChemEAGLE Azure and local backends on identical inputs."
    )
    parser.add_argument("images", nargs="+", help="Image paths to benchmark")
    parser.add_argument(
        "--backend", choices=("azure", "local", "both"), default="both"
    )
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--azure-deployment", default=None)
    parser.add_argument("--azure-model-id", default=None)
    parser.add_argument(
        "--local-model", default="/models/Qwen3-VL-32B-Instruct"
    )
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--plan-observer", action="store_true")
    parser.add_argument("--action-observer", action="store_true")
    args = parser.parse_args()

    if args.repeat < 1:
        parser.error("--repeat must be at least 1")

    missing = [path for path in args.images if not Path(path).is_file()]
    if missing:
        parser.error("Image file not found: " + ", ".join(missing))

    # Importing main initializes ChemEAGLE's specialist chemistry models, so do
    # it only after validating CLI arguments.
    from azure_runtime import get_azure_deployment, get_azure_model_id
    from main import ChemEagle_Azure, ChemEagle_OS

    runners: list[tuple[str, Callable[[str], dict]]] = []
    if args.backend in ("azure", "both"):
        runners.append(
            (
                "azure",
                lambda image: ChemEagle_Azure(
                    image,
                    deployment_name=args.azure_deployment,
                    model_id=args.azure_model_id,
                    use_plan_observer=args.plan_observer,
                    use_action_observer=args.action_observer,
                ),
            )
        )
    if args.backend in ("local", "both"):
        runners.append(
            (
                "local",
                lambda image: ChemEagle_OS(
                    image,
                    model_name=args.local_model,
                    base_url=args.base_url,
                    use_plan_observer=args.plan_observer,
                    use_action_observer=args.action_observer,
                ),
            )
        )

    runs = [
        _run_once(backend, image, runner, repeat)
        for image in args.images
        for repeat in range(1, args.repeat + 1)
        for backend, runner in runners
    ]

    summary = {}
    for backend, _ in runners:
        successful = [
            run for run in runs if run["backend"] == backend and run["ok"]
        ]
        summary[backend] = {
            "successful_runs": len(successful),
            "failed_runs": sum(
                1 for run in runs if run["backend"] == backend and not run["ok"]
            ),
            "mean_seconds": round(
                statistics.mean(run["seconds"] for run in successful), 3
            )
            if successful
            else None,
            "median_seconds": round(
                statistics.median(run["seconds"] for run in successful), 3
            )
            if successful
            else None,
        }

    report = {
        "configuration": {
            "azure_deployment": args.azure_deployment or get_azure_deployment(),
            "azure_model_id": args.azure_model_id or get_azure_model_id(),
            "local_model": args.local_model,
            "repeat": args.repeat,
            "plan_observer": args.plan_observer,
            "action_observer": args.action_observer,
        },
        "summary": summary,
        "runs": runs,
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if all(run["ok"] for run in runs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
