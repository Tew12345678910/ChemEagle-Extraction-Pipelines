import json
import shutil

import pytest

from main_pdf import main_cli
from pdf_layout_bundle import load_layout_bundle


def test_pdf_cli_selects_verified_defaults_for_sol_and_honors_explicit_route(tmp_path, monkeypatch):
    monkeypatch.setenv("MODEL", "gpt-6.2-sol")
    calls = []
    monkeypatch.setattr("main_pdf.ChemEagle_PDF", lambda *args, **kwargs: calls.append(kwargs))

    profile = tmp_path / "profile.json"
    main_cli(["article.pdf", "--profile", str(profile)])
    assert json.loads(profile.read_text())["pipeline"] == {
        "name": "PDF Evidence Cascade", "route": "cascade", "phase": "extraction",
    }
    assert calls[-1]["figure_route"] == "cascade"
    assert calls[-1]["text_workers"] == 4
    assert all(calls[-1][flag] for flag in (
        "table_bindings", "si_procedure_quantities", "si_text_fallback", "scan_page_fallback",
    ))
    main_cli(["article.pdf", "--figure-route", "hybrid", "--text-workers", "2"])
    assert calls[-1]["figure_route"] == "hybrid"
    assert calls[-1]["text_workers"] == 2
    assert calls[-1]["table_bindings"] is False
    main_cli(["article.pdf", "--model", "another-model"])
    assert calls[-1]["figure_route"] == "hybrid"
    assert calls[-1]["text_workers"] == 1


def test_prepare_layout_cli_writes_portable_crops_and_rejects_changed_pdfs(tmp_path, monkeypatch):
    pdf = tmp_path / "article.pdf"
    pdf.write_bytes(b"article")
    directory = tmp_path / "layout"

    def parse(files, root, **settings):
        assert settings["screen_si_plot_axes"]
        image = directory / "crops" / "main.png"
        image.parent.mkdir()
        image.write_bytes(b"crop")
        previous = image.with_name("previous.png")
        previous.write_bytes(b"preceding page")
        return {"files": [{"doc": "main", "path": files[0][1]}],
                "figures": [{"image": str(image), "previous_page_image": str(previous)}], "paragraphs": []}

    monkeypatch.setattr("main_pdf.parse_document", parse)
    main_cli([str(pdf), "--prepare-layout", "--figure-route", "cascade", "--out", str(directory)])
    moved = tmp_path / "moved"
    shutil.move(directory, moved)
    renamed_pdf = tmp_path / "renamed.pdf"
    pdf.rename(renamed_pdf)
    files = [("main", renamed_pdf)]
    settings = {"dpi": 200, "large_detector": True, "render_batch_pages": 4, "screen_si_spectra": True,
                "link_caption_labels": True, "extract_si_yield_evidence": True, "screen_si_plot_axes": True}
    doc = load_layout_bundle(moved, files, settings)
    assert doc["files"][0]["path"] == str(renamed_pdf)
    assert doc["figures"][0]["image"] == str(moved / "crops" / "main.png")
    assert doc["figures"][0]["previous_page_image"] == str(moved / "crops" / "previous.png")
    renamed_pdf.write_bytes(b"different article")
    with pytest.raises(ValueError, match="does not match"):
        load_layout_bundle(moved, files, settings)
