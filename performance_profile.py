"""Opt-in PDF timing and provider-reported usage, scoped to the current run."""

import json
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from time import perf_counter


_profile = ContextVar("pdf_performance_profile", default=None)
_stage = ContextVar("pdf_performance_stage", default="other")


@contextmanager
def pdf_profile(path, *, pipeline=None):
    if path is None:
        yield
        return

    report = {"schema_version": 1, "status": "failed", "stage_seconds": {}, "calls": []}
    if pipeline is not None:
        report["pipeline"] = pipeline
    started = perf_counter()
    token = _profile.set(report)
    try:
        yield
        report["status"] = "returned"
    finally:
        _profile.reset(token)
        report["wall_seconds"] = perf_counter() - started
        Path(path).write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


@contextmanager
def pdf_stage(name):
    report = _profile.get()
    if report is None:
        yield
        return

    token = _stage.set(name)
    started = perf_counter()
    try:
        yield
    finally:
        _stage.reset(token)
        timings = report["stage_seconds"]
        timings[name] = timings.get(name, 0) + (perf_counter() - started)


def profiling_pdf():
    return _profile.get() is not None


def measure_completion(model, call):
    report = _profile.get()
    if report is None:
        return call()

    started = perf_counter()
    response = None
    try:
        response = call()
        return response
    finally:
        usage = getattr(response, "usage", None)
        prompt_details = getattr(usage, "prompt_tokens_details", None)
        completion_details = getattr(usage, "completion_tokens_details", None)
        report["calls"].append({
            "stage": _stage.get(),
            "model": model,
            "status": "returned" if response is not None else "failed",
            "seconds": perf_counter() - started,
            "prompt_tokens": getattr(usage, "prompt_tokens", None),
            "completion_tokens": getattr(usage, "completion_tokens", None),
            "cached_prompt_tokens": getattr(prompt_details, "cached_tokens", None),
            "reasoning_tokens": getattr(completion_details, "reasoning_tokens", None),
        })
