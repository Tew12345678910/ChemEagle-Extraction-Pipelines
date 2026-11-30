import json
from threading import Barrier, Event
from types import SimpleNamespace

import httpx
from openai import APIError

from benchmarks.full_pipeline.score_fresh_pdf import geometry_regions, predictions, score
from main_pdf import _caption_and_footnotes, _role_by_rule, _segment, extract_text_reactions, skip_extraction
from pdf_si_text import corroborate_si_shorthand, collect_text_si_yields, normalize_si_yield_text, reconcile_text_si_yields
from pdf_si_yields import collect_contextual_si_yields, collect_si_yields, link_si_products
from pdf_table_fields import deduplicate_shared_recovery
from pdf_targeted import (TargetedOutputLimitError, TargetedResponseError, nmr_plot_axis, nmr_spectrum_heading,
                          run_targeted_figure, targeted_crop_results)
from performance_profile import measure_completion, pdf_profile


def test_parallel_crop_results_keep_source_order_and_profile_worker_calls(tmp_path, monkeypatch):
    first_wave = Barrier(2, timeout=5)
    second_finished = Event()

    def extract(figure, *args, **kwargs):
        identifier = figure["figure_id"]
        if identifier != "third":
            first_wave.wait()
        if identifier == "first":
            assert second_finished.wait(timeout=5)
        if identifier == "second":
            second_finished.set()
        measure_completion("test", lambda: SimpleNamespace(usage=SimpleNamespace(prompt_tokens=2)))
        if identifier == "third":
            raise RuntimeError("crop failed")
        return {"figure_id": identifier, "status": "ok"}

    monkeypatch.setattr("pdf_targeted.run_targeted_figure", extract)
    figures = [{"figure_id": identifier} for identifier in ("first", "second", "third")]
    path = tmp_path / "profile.json"
    with pdf_profile(path), targeted_crop_results(figures, lambda fig: [], None, "test", {}, 2) as results:
        records = list(results)
    assert [(r["figure_id"], r["status"]) for r in records] == [
        ("first", "ok"), ("second", "ok"), ("third", "error"),
    ]
    profile = json.loads(path.read_text())
    assert [(c["stage"], c["prompt_tokens"]) for c in profile["calls"]] == [("extract_figure", 2)] * 3
    assert 0 < profile["stage_seconds"]["extract_figure"] <= profile["wall_seconds"]


def test_targeted_preserves_yield_and_entry_when_structure_is_unresolved(tmp_path, monkeypatch):
    image = tmp_path / "crop.png"
    image.write_bytes(b"crop")

    def response(client, model, messages, options, **kwargs):
        text = messages[0]["content"][0]["text"]
        assert "[caption] Optimization" in text
        assert kwargs == {"stream": True, "max_rounds": 1}
        message = SimpleNamespace(content='{"role":"optimization","reactions":[{"entry":"3",'
                                          '"products":[{"smiles":null}],"additional_info":'
                                          '[{"role":"yield","text":">95%"}]}]}')
        return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason="stop")]), messages

    monkeypatch.setattr("pdf_targeted.llm.final_json_call", response)
    result = run_targeted_figure({"figure_id": "si_p2_1", "name": "Table S1", "image": image},
                                 [("caption", "Optimization")], None, "test", {})
    row, = result["output"]["reactions"]
    assert row["entry"] == "3" and row["products"][0]["smiles"] is None
    assert row["additional_info"][0]["text"] == ">95%"


def test_table_outcome_header_is_removed_from_product_labels_only(tmp_path, monkeypatch):
    image = tmp_path / "crop.png"
    image.write_bytes(b"crop")
    header = "Yieldᵇ (%)"
    products = [{"label": header, "name": "carbonate", "smiles": "O=C1OCCO1"},
                {"label": "CC1", "smiles": "O=C1OCC(C)O1"}]

    def response(client, model, messages, options, **kwargs):
        assert "leave its label null" in messages[0]["content"][0]["text"]
        record = {"role": "optimization", "reactions": [{"entry": "13ᶜ", "products": products,
                  "additional_info": [{"role": "yield", "text": "19%"}]}]}
        choice = SimpleNamespace(message=SimpleNamespace(content=json.dumps(record)), finish_reason="stop")
        return SimpleNamespace(choices=[choice]), messages

    monkeypatch.setattr("pdf_targeted.llm.final_json_call", response)
    figure = {"figure_id": "main_p9_2", "detector_label": "table", "image": image}
    result = run_targeted_figure(figure, [], None, "test", {}, table_bindings=True)
    row, = result["output"]["reactions"]
    first, second = row["products"]
    assert first == {"label": None, "name": "carbonate", "smiles": "O=C1OCCO1",
                     "label_rejected": {"value": header, "reason": "table outcome header"}}
    assert second == products[1]
    assert row["entry"] == "13ᶜ"
    assert row["additional_info"] == [{"role": "yield", "text": "19%"}]


def test_targeted_table_distinguishes_recovery_from_product_yield(tmp_path, monkeypatch):
    image = tmp_path / "crop.png"
    image.write_bytes(b"crop")
    starting = {"label": "6", "smiles": "CC=O"}
    product = {"label": "7", "smiles": "CCO"}
    nmr_basis = "Recovered starting material; crude 1H NMR"
    mixed = [{"role": "yield", "text": "0%", "basis": nmr_basis, "product_label": "6"},
             {"role": "yield", "text": "90%", "basis": "crude 1H NMR", "product_label": "7"},
             {"role": "yield", "text": "79%", "basis": "Isolated yield", "product_label": "7"}]
    corrected = {"role": "yield", "text": "90%", "basis": "Isolated yield based on recovered starting material"}

    def response(client, model, messages, options, **kwargs):
        assert "role recovery" in messages[0]["content"][0]["text"]
        record = {"role": "optimization", "reactions": [
            {"entry": "2", "reactants": [starting], "products": [starting],
             "additional_info": [{"role": "yield", "text": "89%", "basis": nmr_basis}]},
            {"entry": "5", "reactants": [starting], "products": [starting, product], "additional_info": mixed},
            {"entry": "6", "reactants": [starting], "products": [product], "additional_info": [corrected]},
        ]}
        choice = SimpleNamespace(message=SimpleNamespace(content=json.dumps(record)), finish_reason="stop")
        return SimpleNamespace(choices=[choice]), messages

    monkeypatch.setattr("pdf_targeted.llm.final_json_call", response)
    figure = {"figure_id": "main_p3_1", "kind": "Table", "image": image}
    result = run_targeted_figure(figure, [], None, "test", {}, table_bindings=True)
    recovery, combined, yield_based_on_recovery = result["output"]["reactions"]
    assert recovery["reactants"] == [starting] and recovery["products"] == []
    assert recovery["additional_info"] == [{"role": "recovery", "label": "6", "text": "89%", "basis": nmr_basis}]
    assert combined["products"] == [product]
    assert combined["additional_info"] == [
        {"role": "recovery", "label": "6", "text": "0%", "basis": nmr_basis}, *mixed[1:],
    ]
    assert yield_based_on_recovery["products"] == [product]
    assert yield_based_on_recovery["additional_info"] == [corrected]


def test_scorer_requires_correct_entry_document_and_bound():
    gold = {"doc": "si", "page": 2, "region": "Table S1", "entry": "3", "printed": ">95%",
            "smiles": None, "product": None, "variant": None}
    base = {"doc": "si", "page": 2, "figure": "Table S1", "entry": "3", "yield": "95%"}
    others = [dict(base, doc="main", yield_percent=">95%"), dict(base, entry="4", yield_percent=">95%")]
    initial, _ = score([gold], predictions({"paragraphs": [], "reactions": [base, *others]}))
    assert initial["yield_exact"] == 0
    proven = {**base, "yield": ">95%"}
    result, _ = score([gold], predictions({"paragraphs": [], "reactions": [proven, *others]}))
    assert result["yield_exact"] == 1


def test_geometry_score_can_recover_a_correct_row_in_an_unnamed_crop():
    bounds = [{"doc": "main", "page": 4, "bbox": [0, 0, 150, 120], "region": "Table 1"}]
    figures = [{"doc": "main", "page": 4, "bbox": [20, 20, 130, 100], "figure_id": "crop"},
               {"doc": "main", "page": 4, "bbox": [30, 150, 100, 200], "figure_id": "unrelated"}]
    document = {"paragraphs": [], "reactions": [
        {"doc": "main", "page": 4, "figure_id": "crop", "entry": "3", "yield": "95%"},
        {"doc": "main", "page": 4, "figure_id": "unrelated", "entry": "3", "yield": "20%"},
    ]}
    gold = [{"doc": "main", "page": 4, "region": "Table 1", "entry": "3", "printed": "95%",
             "smiles": None, "product": None, "variant": None}]
    strict, _ = score(gold, predictions(document))
    linked, _ = score(gold, predictions(document, regions_by_figure=geometry_regions(figures, bounds)))
    assert strict["yield_exact"] == 0
    assert linked["yield_exact"] == linked["unique_yield_claims_in_scope"] == 1


def test_crop_edge_caption_can_use_a_distinct_embedded_label_font():
    words = [{"text": t, "fontname": "CustomLabel" if i < 2 else "CustomCaption", "size": 8,
              "x0": i * 30, "x1": i * 30 + 24, "top": 20, "bottom": 28}
             for i, t in enumerate(("Table", "1", "Optimization", "results"))]
    segment = _segment(words)
    body_family = "maintext"
    original, _, _ = _caption_and_footnotes([segment], body_family)
    linked, _, _ = _caption_and_footnotes([segment], body_family, caption_box=(0, 15, 200, 190))
    wrong_position, _, _ = _caption_and_footnotes([segment], body_family, caption_box=(0, -25, 200, 190))
    prose, _, _ = _caption_and_footnotes([segment], segment["family"], caption_box=(0, 15, 200, 190))
    assert original is None
    assert linked == "Table 1 Optimization results"
    assert prose is wrong_position is None


def test_si_spectrum_screen_requires_a_heading_and_checks_the_whole_page():
    assert nmr_spectrum_heading("¹³C NMR   product 2a", "Page of ¹³C NMR spectra") == "13C NMR"
    assert nmr_spectrum_heading("1 H NMR test", "Other column gives 68% isolated yield") is None
    assert nmr_spectrum_heading("Contents 1H NMR spectra", "Supporting data") is None


def test_table_with_yield_header_stays_eligible_even_when_caption_mentions_nmr():
    table = {"kind": "Table", "caption": "Table 2 Ratios measured by NMR integration",
             "box_text": "Entry\nRatio (%)\nYield (%)\n1\n78"}
    assert _role_by_rule(table) is None
    assert not skip_extraction(dict(table, role={"role": "spectra_or_data", "by": "image"}))
    unnamed = dict(table, kind=None, caption=None, detector_label="table",
                   box_text="Chemical shift (ppm)\nYield of cyclic carbonatea,d [% (%)]\n1\n78")
    assert _role_by_rule(unnamed) is None
    spectra = dict(table, box_text="Entry\nChemical shift (ppm)\n1\n2.73")
    assert skip_extraction(dict(spectra, role=_role_by_rule(spectra)))


def test_inline_si_yields_bind_bold_compound_labels_and_allow_wrapped_yield():
    def line(before, bold, after):
        return {"text": before + bold + after, "chars": [
            {"text": before, "fontname": "Regular"}, {"text": bold, "fontname": "Bold"},
            {"text": after, "fontname": "Regular"},
        ]}

    page = SimpleNamespace(height=800, extract_text_lines=lambda: [
        line("Product benzoate (", "11a", "): 92% yield, colorless oil"),
        line("Product toluate (", "11b", "): >95%"),
        line("isolated yield, white solid", "", ""),
        line("Product ester (11c): 96% yield", "", ""),
        line("Product benzamide (", "11d", "): 88% ee"),
        line("Reaction screening (", "11e", "): 76% yield"),
        line("Product methoxybenzoate", "", ""),
        line("(", "11f", "): 20.5 mg, 98% yield"),
    ])
    rows = collect_si_yields([page], "si", lambda font: font == "Bold")
    assert [(r["entry"], r["additional_info"][0]["text"]) for r in rows] == [
        ("11a", "92%"), ("11b", ">95%"), ("11f", "98%"),
    ]
    assert rows[1]["evidence"]["quote"] == "Product toluate (11b): >95%\nisolated yield"
    assert rows[1]["additional_info"][0]["basis"] == "isolated"


def test_si_plot_axis_screen_keeps_mixed_pages_and_uses_crop_evidence():
    ticks = "8.0 7.5 7.0 6.5 6.0 f1 (ppm)"
    assert nmr_plot_axis(ticks, ticks) == "f1 (ppm)"
    assert nmr_plot_axis("NMR shift at 8 ppm", ticks) is None
    assert nmr_plot_axis("7.5 f1 (ppm)", ticks) is None
    assert nmr_plot_axis(ticks, f"Other panel reports a 95% yield. {ticks}") is None
    assert nmr_plot_axis(ticks, f"The solution was stirred overnight. {ticks}") is None


def test_cascade_retries_only_one_unusable_model_response(monkeypatch):
    attempts = []

    def extract(figure, *args, repair=False, **kwargs):
        attempts.append(repair)
        if not repair:
            raise TargetedResponseError("bad response")
        return {"figure_id": figure["figure_id"], "status": "ok"}

    monkeypatch.setattr("pdf_targeted.run_targeted_figure", extract)
    with targeted_crop_results([{"figure_id": "crop"}], lambda fig: [], None, "test", {}, 1, repair=True) as results:
        assert list(results) == [{"figure_id": "crop", "status": "ok"}]
    assert attempts == [False, True]


def test_cascade_retries_a_disconnected_stream_and_keeps_other_api_errors_terminal(monkeypatch):
    attempts = []

    def extract(figure, *args, repair=False, **kwargs):
        attempts.append((figure["figure_id"], repair))
        if not repair:
            raise APIError(figure["message"], request=httpx.Request("POST", "https://example.test/v1"), body=None)
        return {"figure_id": figure["figure_id"], "status": "ok"}

    monkeypatch.setattr("pdf_targeted.run_targeted_figure", extract)
    figures = [
        {"figure_id": "stream", "message": "stream closed before response.completed"},
        {"figure_id": "denied", "message": "access denied"},
    ]
    with targeted_crop_results(figures, lambda fig: [], None, "test", {}, 1, repair=True) as results:
        first, second = results
    assert first["status"] == "ok"
    assert second["status"] == "error"
    assert attempts == [("stream", False), ("stream", True), ("denied", False)]


def test_cascade_only_expands_sol_output_budget_after_truncation(monkeypatch):
    attempts = []

    def extract(figure, sources, client, model, options, *, repair=False, **kwargs):
        attempts.append((model, options["max_tokens"], repair))
        if not repair:
            raise TargetedOutputLimitError("targeted extraction reached its output limit")
        return {"figure_id": figure["figure_id"], "status": "ok"}

    monkeypatch.setattr("pdf_targeted.run_targeted_figure", extract)
    options = {"max_tokens": 14000}
    for model in ("gpt-6.2-sol", "another-model"):
        with targeted_crop_results([{"figure_id": "table"}], lambda fig: [], None, model, options, 1,
                                   repair=True) as results:
            assert list(results) == [{"figure_id": "table", "status": "ok"}]
    assert options == {"max_tokens": 14000}
    assert attempts == [
        ("gpt-6.2-sol", 14000, False), ("gpt-6.2-sol", 28000, True),
        ("another-model", 14000, False), ("another-model", 14000, True),
    ]


def test_parallel_document_requests_keep_evidence_and_source_order(monkeypatch):
    barrier = Barrier(2, timeout=5)
    quotes = ["Compound 1a yielded 2a in 85%.", "Compound 1b yielded 2b in 76%."]
    chunks = [[(f"main:p{i}", quote)] for i, quote in enumerate(quotes)]
    paragraphs = [{"id": pid, "text": quote, "doc": "main", "pages": [i + 1], "section": "Results"}
                  for i, [(pid, quote)] in enumerate(chunks)]

    def complete(client, model, messages, options, **kwargs):
        barrier.wait()
        second = quotes[1] in messages[-1]["content"]
        suffix, outcome = ("b", "76%") if second else ("a", "85%")
        content = json.dumps({"reactions": [{
            "source": f"main:p{int(second)}", "evidence": quotes[int(second)],
            "reactants": [{"label": "1" + suffix}], "products": [{"label": "2" + suffix}], "yield": outcome,
        }]})
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))]), messages

    monkeypatch.setattr("main_pdf._text_chunks", lambda doc: chunks)
    monkeypatch.setattr("llm_client.final_json_call", complete)
    rows, report = extract_text_reactions({"paragraphs": paragraphs}, {}, {}, [], None, "test", {}, workers=2)
    assert report["calls"] == report["kept"] == 2
    assert [row["evidence"]["quote"] for row in rows] == quotes


def test_scorer_uses_only_independently_audited_native_row_links():
    gold = [{"doc": "main", "page": 2, "region": "Table 1", "entry": "3", "printed": "95%",
             "smiles": None, "product": None, "variant": None}]
    doc = {"paragraphs": [], "reactions": [{"doc": "main", "page": 2, "figure_id": "crop",
                                           "reaction_id": "1_1", "yield": "95%"}]}
    regions = {"crop": "Table 1"}
    raw, _ = score(gold, predictions(doc, regions_by_figure=regions))
    audited, _ = score(gold, predictions(doc, regions_by_figure=regions, row_links={"crop": {"1_1": "3"}}))
    assert raw["yield_exact"] == 0 and audited["yield_exact"] == 1


def test_collect_si_yields_keeps_explicit_mixtures_and_requires_source_labels():
    def line(text, top, bold_text=""):
        plain = text.removesuffix(bold_text) if bold_text else text
        return {"text": text, "top": top, "chars": [
            {"text": plain, "fontname": "Regular"}, {"text": bold_text, "fontname": "Bold"},
        ]}

    page1 = SimpleNamespace(height=800, extract_text_lines=lambda: [
        line("Unnamed liquid, 10 mg (95% yield)", 40),
        line("Product benzamide 2a", 700, "2a"),
    ])
    page2 = SimpleNamespace(height=800, extract_text_lines=lambda: [
        line("White solid, 22 mg (72% yield)", 50),
        line("Liquid, 44 mg (83% yield for 3a/3b)", 300),
        line("Unrelated liquid, 70 mg (22% yield)", 600),
    ])
    rows = collect_si_yields([page1, page2], "si", lambda font: font == "Bold")
    assert [r["entry"] for r in rows] == ["2a", "3a/3b"]
    assert rows[0]["evidence"]["heading_page"] == 1 and rows[0]["page"] == 2
    assert [m["label"] for m in rows[1]["products"]] == ["3a", "3b"]
    assert rows[1]["additional_info"] == [{"role": "yield", "text": "83%"}]


def test_si_prose_binds_label_yield_and_page_without_creating_a_reaction():
    def line(before, label, after, top, font="Bold"):
        return {"text": before + label + after, "top": top, "bottom": top + 9, "chars": [
            {"text": before, "fontname": "Regular"}, {"text": label, "fontname": font},
            {"text": after, "fontname": "Regular"},
        ]}

    page = SimpleNamespace(height=800, extract_text_lines=lambda: [
        line("to afford the ", "3a", " as a yellow oil (76% yield). 1H NMR", 50),
        line("to afford the ", "3b", " as a yellow oil", 70),
        line("(63% isolated yield). 1H NMR", "", "", 82),
        line("afford the ", "3c", " as a yellow oil (66% yield).", 100),
        line("afford ", "3d", " as a yellow oil (82% ee).", 120),
        line("afford ", "3e", " as a yellow oil", 140),
        line("(88% yield)", "", "", 200),
        line("gave ", "3f", " as a yellow oil (90% yield).", 220, "Regular"),
        line("was expected to afford ", "3g", " (90% yield).", 240),
        line("afford ", "3h", "/3i (98% yield).", 260),
    ])
    rows = collect_si_yields([page], "si", lambda font: font == "Bold")
    assert [(r["entry"], r["doc"], r["page"], r["additional_info"][0]["text"]) for r in rows] == [
        ("3a", "si", 1, "76%"), ("3b", "si", 1, "63%"), ("3c", "si", 1, "66%"),
    ]
    assert rows[1]["evidence"]["quote"] == "afford the 3b as a yellow oil\n(63% isolated yield)"
    assert rows[1]["additional_info"][0]["basis"] == "isolated"
    assert all("reactants" not in row for row in rows)


def test_si_prose_binds_mass_amount_and_bare_yield_to_the_printed_product():
    def line(text, top, *, label=None):
        start = text.index(label) if label else -1
        return {"text": text, "top": top, "bottom": top + 12, "chars": [
            {"text": c, "fontname": "Bold" if start <= index < start + len(label or "") else "Regular"}
            for index, c in enumerate(text)
        ]}

    page = SimpleNamespace(height=800, extract_text_lines=lambda: [
        line("The residue was purified by column chromatography on silica to", 100),
        line("give 8 (560 mg, 2.3 mmol, 99%). NMR", 127, label="8"),
        line("gave 9 (31 mg,", 143, label="9"),
        line("0.14 mmol, <40%).", 167),
        line("gave 10 (22 mg, 98% ee).", 183, label="10"),
        line("gave 11 (98%).", 210, label="11"),
        line("The reaction was expected to", 237),
        line("afford 12 (42 mg, 90%).", 254, label="12"),
        line("gave 13 (40 mg, 91%).", 280),
    ])
    rows = collect_si_yields([page], "si1", lambda font: font == "Bold")
    assert [(row["entry"], row["page"], row["doc"], row["additional_info"]) for row in rows] == [
        ("8", 1, "si1", [{"role": "yield", "text": "99%", "basis": "isolated"}]),
        ("9", 1, "si1", [{"role": "yield", "text": "<40%"}]),
    ]
    assert rows[0]["evidence"]["quote"] == "give 8 (560 mg, 2.3 mmol, 99%)"
    assert rows[0]["evidence"]["basis_quote"] == "purified by column chromatography on silica to"


def test_cross_referenced_si_heading_keeps_wrapped_yields_and_separate_bases():
    def line(text, top, heading=False):
        return {"text": text, "top": top, "bottom": top + 12,
                "chars": [{"text": text, "fontname": "Bold" if heading else "Regular"}]}

    first = SimpleNamespace(height=800, extract_text_lines=lambda: [
        line("Benzyl imidazolidinedione (3b, Table 3, entry 5).", 710, True),
        line("White solid (108", 761), line("2", 769), line("S3", 792),
    ])
    second = SimpleNamespace(height=800, extract_text_lines=lambda: [
        line("mg, 30% isolated yield); 1H NMR (CDCl3).", 70),
        line("Another spectrum (65% isolated yield)", 104),
        line("Furfuryl imidazolidinedione (3c, Table 3, entry 6).", 379, True),
        line("The reaction scale was 1.0 mmol (conditions A). The compound was obtained by", 404),
        line("precipitation in water. White solid (190.0 mg, 70% isolated yield);", 432),
        line("Benzylamino imidazolidinedione (5b, Table 3, entry 9).", 709, True),
        line("The crude was precipitated (conditions A) or", 739),
        line("purified by chromatography (37% 1H NMR yield, conditions C, linear", 763),
        line("S4", 792),
    ])
    third = SimpleNamespace(height=800, extract_text_lines=lambda: [
        line("gradient). White solid (223.0 mg, 62% isolated yield for", 71),
        line("2", 77), line("Conditions A); 1H NMR (CDCl3).", 98),
    ])
    rows = collect_si_yields([first, second, third], "si", lambda font: font == "Bold")
    assert [(r["entry"], r["page"], r["additional_info"][0]["text"], r["additional_info"][0]["basis"])
            for r in rows] == [("3b", 2, "30%", "isolated"), ("3c", 2, "70%", "isolated"),
                               ("5b", 2, "37%", "NMR"), ("5b", 3, "62%", "isolated")]
    assert rows[0]["evidence"]["heading_page"] == 1
    assert [(field["role"], field["text"]) for field in rows[1]["conditions"]] == [
        ("scale", "1.0 mmol"), ("variant", "conditions A"), ("isolation", "precipitation"),
    ]
    assert [r["conditions"][0]["text"].casefold() for r in rows[2:]] == ["conditions c", "conditions a"]
    assert len(rows[2]["conditions"]) == 1


def test_si_quantities_link_to_the_bold_product_and_keep_the_reported_fields():
    def line(text, top, bold=""):
        prefix, _, suffix = text.partition(bold) if bold else (text, "", "")
        return {"text": text, "top": top, "bottom": top + 10, "chars": [
            {"text": prefix, "fontname": "Regular"},
            {"text": bold, "fontname": "Bold"},
            {"text": suffix, "fontname": "Regular"},
        ]}

    page = SimpleNamespace(height=800, extract_text_lines=lambda: [
        line("tert-Butyl carbamate (7e)", 50, "7e"),
        line("Orange solid, 163.8 mg, 0.67 mmol, 67%", 70),
        line("Parenthetical discussion (8a)", 110),
        line("White solid, 10 mg, 0.1 mmol, 15%", 127),
        line("General procedure C was used with ester 3 (0.17 g, 0.30 mmol).", 200),
        line("The crude was purified by silica gel column chromatography to give the", 215),
        line("desired rearrangement product 11 (156 mg, 62%) as a single isomer (dr > 99%).", 230, "11"),
        line("The team expected to give the desired product 12 (10 mg, 87%).", 250, "12"),
        line("Purification via column chromatography (ethyl acetate/methanol 1:0)", 300),
        line("afforded silyl ether S4 as a colorless oil (707 mg, 2.71 mmol, 64%).", 318, "S4"),
    ])
    rows = collect_si_yields([page], "si", lambda font: font == "Bold", extended_quantities=True)
    assert [(row["entry"], row["additional_info"]) for row in rows] == [
        ("7e", [{"role": "yield", "text": "67%"}]),
        ("11", [{"role": "yield", "text": "62%", "basis": "isolated"}]),
        ("s4", [{"role": "yield", "text": "64%", "basis": "isolated"}]),
    ]
    assert {field["role"]: field["text"] for field in rows[0]["conditions"]} == {
        "mass": "163.8 mg", "amount": "0.67 mmol",
    }
    assert {field["role"]: field["text"] for field in rows[1]["conditions"]} == {
        "mass": "156 mg", "purification": "purified by silica gel column chromatography to",
        "procedure": "General procedure C was used with ester 3", "material": "ester 3",
        "diastereomeric_ratio": "dr > 99%",
    }


def test_si_evidence_links_only_uncontested_product_labels():
    evidence = {"quote": "70% isolated yield", "heading_page": 3}
    products = [{"label": "3c"}, {"label": "5b"}]
    row = {"products": products, "evidence": evidence}
    link_si_products([row], {
        "3c": {"smiles": "CCO", "origin": "drawn", "figure_id": "main_p3_1"},
        "5b": {"smiles": "CC", "origin": "reaction", "conflicts": [{"smiles": "CCO"}]},
    })
    assert products[0]["smiles"] == "CCO"
    assert products[0]["label_structure_from"] == {"figure_id": "main_p3_1", "origin": "drawn"}
    assert products[1] == {"label": "5b"}
    assert row["evidence"] == evidence


def test_contextual_si_yields_keep_title_compound_reference_and_procedure_evidence():
    rows = list(collect_contextual_si_yields([[
        "Oxadiazole (Table 2, entry 1)",
        "Purification was performed by column chromatography to",
        "provide the title compound as a yellow solid (70 mg, 81%). 1H NMR",
        "2.2. Hydroxybenzaldehyde (A2)",
        "A2 56%",
        "Aldehyde A2 was obtained with the yield of 79% (18.26 g).",
    ]], "si"))
    title, procedure = rows
    assert title["entry"] == "1" and title["products"] == [{"name": "Oxadiazole", "label": None}]
    assert title["source_reference"] == "Table 2, entry 1"
    assert title["additional_info"] == [{"role": "yield", "text": "81%"}]
    assert procedure["entry"] == "a2" and procedure["additional_info"] == [{"role": "yield", "text": "79%"}]
    assert procedure["evidence"]["source_kind"] == "procedure" and procedure["evidence"]["line"] == 6
    assert reconcile_text_si_yields(rows, []) == rows


def test_si_yield_shorthand_requires_article_corroboration_and_mass_normalization_is_narrow():
    rows = list(collect_contextual_si_yields([[
        "Named benzene derivative (1a): H = 94%.",
        "Different benzene derivative (1b): H = 94%.",
    ]], "si"))
    assert corroborate_si_shorthand(rows, []) == []
    article = {"doc": "main", "figure": "Table 2", "products": [{"label": "1a"}],
               "additional_info": [{"role": "yield", "text": "94"}]}
    assert corroborate_si_shorthand(rows, [article]) == rows[:1]
    assert normalize_si_yield_text("79% (18.26 g)") == "79%"
    assert normalize_si_yield_text("1.61g, 88%") == "88%"
    assert normalize_si_yield_text(">99% yield, 12.10 g") == ">99%"
    assert normalize_si_yield_text("79% yield, 92% ee") == "79% yield, 92% ee"


def test_si_text_model_preserves_one_combined_yield_and_rejects_unsupported_claims(monkeypatch):
    text = "Product (4a)\nYield 92%.\nProduct (5a) and product (6a)\nCombined yield 71%. E.e. 77%.\f"
    monkeypatch.setattr("pdf_si_text.subprocess.check_output", lambda *args, **kwargs: text)
    output = [
        {"page": 1, "line": 4, "value": "71%", "labels": ["5a", "6a"], "basis": "combined"},
        {"page": 1, "line": 4, "value": "71%", "labels": ["5a"], "basis": "isolated"},
        {"page": 1, "line": 4, "value": "77%", "labels": ["5a", "6a"], "basis": "combined"},
        {"page": 1, "line": 4, "value": "71%", "labels": ["5a", "9a"], "basis": "combined"},
    ]

    def complete(client, model, messages, options, **kwargs):
        assert "1:2 Yield 92%" not in messages[0]["content"]
        choice = SimpleNamespace(finish_reason="stop",
                                 message=SimpleNamespace(content=json.dumps({"observations": output})))
        return SimpleNamespace(choices=[choice]), None

    monkeypatch.setattr("pdf_si_text.llm.final_json_call", complete)
    existing = [{"doc": "si", "page": 1, "additional_info": [{"role": "yield", "text": "92%"}],
                 "evidence": {"quote": "Yield 92%."}}]
    rows, rejected = collect_text_si_yields("si.pdf", "si", existing, None, "sol", {})
    assert rejected == 3
    assert len(rows) == 1
    assert rows[0]["products"] == [{"label": "5a"}, {"label": "6a"}]
    assert rows[0]["additional_info"] == [{"role": "yield", "text": "71%", "basis": "combined"}]
    assert rows[0]["evidence"]["quote"] == "Combined yield 71%. E.e. 77%."


def test_table_product_records_keep_one_shared_recovery_without_merging_variants():
    recovery = {"role": "recovery", "text": "100%", "label": "4"}

    def record(product, quote):
        return {"entry": "1", "evidence": {"quote": quote}, "products": [{"label": product}],
                "additional_info": [{"role": "yield", "text": "0%"}, recovery.copy()]}

    rows = [record("5a", "1 THF 0 0 100"), record("6a", "1 THF 0 0 100"),
            record("6a", "1 Et2O 0 0 100")]
    deduplicate_shared_recovery(rows)
    assert [[m["role"] for m in row["additional_info"]] for row in rows] == [
        ["yield", "recovery"], ["yield"], ["yield", "recovery"],
    ]


def test_si_yield_reconciles_only_one_matching_source_occurrence():
    observed = {"doc": "si", "page": 2, "products": [{"label": "4"}],
                "additional_info": [{"role": "yield", "text": "77%", "basis": "isolated"}],
                "evidence": {"source": "native PDF text", "quote": "Yield 77%. Rf = 0.64"}}
    reaction = {**observed, "source": "text",
                "additional_info": [{"role": "yield", "text": "77%"}],
                "evidence": {"quote": "The mixture gave compound 4. Yield 77%."}}
    assert reconcile_text_si_yields([observed], [reaction, reaction]) == [observed]
    assert reconcile_text_si_yields([observed], [reaction]) == []
    assert reaction["additional_info"][0]["basis"] == "isolated"
    assert reaction["additional_info"][0]["si_observation"] is observed


def test_scoring_keeps_each_yield_bound_to_its_printed_product_and_ratio():
    document = {"paragraphs": [], "reactions": [
        {"doc": "main", "page": 4, "figure": "Table 1", "entry": "a",
         "products": [{"label": "3"}, {"label": "4"}],
         "conditions": [{"role": "yield", "text": "54% at an acceptor:donor ratio of 1:2", "label": "3"},
                        {"role": "yield", "text": "11%", "basis": "yield of diester 4"}]},
    ]}
    claim_a, claim_b = list(predictions(document))
    assert claim_a[3:7] == ({"a", "3", "3a"}, {"3"}, {"1:2"}, "54")
    assert claim_b[3:7] == ({"a", "4", "4a"}, {"4"}, set(), "11")


def test_scoring_uses_the_row_ratio_when_its_evidence_quotes_all_table_columns():
    document = {"paragraphs": [], "reactions": [{
        "doc": "main", "page": 4, "figure": "Table 2", "entry": "Ratio 1 : 2",
        "products": [{"label": "3a"}], "conditions": [{"role": "reactant_ratio", "text": "1 : 2"}],
        "additional_info": [{"role": "yield", "text": "54%"}],
        "evidence": {"quote": "1 : 2 | 1 : 5 | 1 : 10; 3a | 54 | 40 | 33"},
    }]}
    claim, = list(predictions(document))
    assert claim[5:7] == ({"1:2"}, "54")


def test_scoring_preserves_joint_yield_for_table_columns():
    document = {"paragraphs": [], "reactions": [
        {"doc": "main", "page": 3, "figure": "Table 1", "entry": "d",
         "products": [{"label": "5"}, {"label": "6"}],
         "additional_info": [{"role": "yield", "text": "33.8%", "basis": "Mixture of diesters"}]},
    ]}
    claim, = list(predictions(document))
    assert "5d/6d" in claim[3]
    assert not {"5d", "6d"} & claim[3]
