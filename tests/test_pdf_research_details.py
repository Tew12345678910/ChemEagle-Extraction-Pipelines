import json
from types import SimpleNamespace

import main_pdf
from pdf_research_details import extract_research_details


def test_research_details_preserve_source_and_quantitative_distinctions():
    text = (
        "The compound (1.00 mmol, 1 equiv.) was added and cooled to −50 °C. "
        "The mixture stirred for 2–3 h. It was quenched and extracted with 5 mL of solvent. "
        "The solution was dried over a drying agent and filtered. "
        "The extracted product was stored. "
        "1H NMR (400 MHz, solvent) δ 7.4; "
        "HRMS (ESI) calcd for C2H5O 45.0335, found 45.0334; m.p. 120–122 °C."
    )
    paragraph = {"text": text, "id": "si:p4", "section": "Procedure", "pages": [3, 4], "doc": "si"}
    result = extract_research_details([paragraph, {**paragraph, "id": "si:p5", "section": "References"}])
    details, = result["paragraphs"]
    assert (details["doc"], details["pages"], details["paragraph_id"]) == ("si", [3, 4], "si:p4")
    assert result["counts"] == {"quantities": 5, "workup": 4, "characterization": 3}
    assert [q["kind"] for q in details["quantities"]] == [
        "amount", "equivalents", "temperature", "duration", "volume",
    ]
    assert details["quantities"][2]["value"] == "-50"
    assert details["quantities"][3]["lower"] == "2"
    assert details["quantities"][3]["upper"] == "3"
    assert details["quantities"][0]["group_span"] == details["quantities"][1]["group_span"]
    assert [step["operation"] for step in details["workup"]] == ["quench", "extract", "dry", "filter"]
    assert details["characterization"][1]["m_z_found"] == "45.0334"
    for field in ("quantities", "workup", "characterization"):
        for item in details[field]:
            assert text[slice(*item["span"])] == item.get("raw", item.get("text"))


def test_research_route_runs_tuned_cascade_and_adds_details(tmp_path, monkeypatch):
    paragraph = {
        "text": "The sample was stirred for <5 min.", "id": "main:p1",
        "section": "Procedure", "pages": [1], "doc": "main", "labels": [],
    }
    options = {}

    def parse(files, out_dir, **settings):
        options.update(settings)
        return {"files": [], "figures": [], "paragraphs": [paragraph], "reported_si_yields": []}

    monkeypatch.setattr(main_pdf, "parse_document", parse)
    monkeypatch.setattr("llm_client.get_client", lambda **kwargs: SimpleNamespace())
    result = main_pdf.ChemEagle_PDF(
        str(tmp_path / "article.pdf"), out_dir=tmp_path / "out", figure_route="research",
        api_key="test-key", use_text_names=False, use_text_context=False, use_text_reactions=False,
    )
    assert options["scan_page_fallback"] and options["si_procedure_quantities"]
    assert options["screen_si_plot_axes"]
    assert result["document"]["model"] == "gpt-6.2-sol"
    assert result["document"]["options"]["table_bindings"]
    assert result["document"]["options"]["text_workers"] == 4
    saved = json.loads((tmp_path / "out" / "document.json").read_text())
    assert saved["document"]["pipeline_name"] == "PDF Research Extraction"
    assert saved["document"]["options"]["figure_route"] == "research"
    quantity, = saved["research_details"]["paragraphs"][0]["quantities"]
    assert (quantity["qualifier"], quantity["value"], quantity["unit"]) == ("<", "5", "min")
