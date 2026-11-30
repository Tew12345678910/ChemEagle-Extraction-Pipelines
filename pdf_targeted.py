"""Experimental single-request extraction for a PDF region and its source context."""

import base64
import json
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import copy_context
from pathlib import Path

from openai import APIConnectionError, APIError

import llm_client as llm
from pdf_table_fields import deduplicate_shared_recovery, is_table, remove_outcome_product_labels, separate_recovered_material
from performance_profile import pdf_stage


_NMR_HEADING = re.compile(r"^(?:1\s*H|13\s*C|19\s*F|31\s*P|11\s*B|29\s*Si)\s*NMR\b", re.IGNORECASE)
_REACTION_EVIDENCE = re.compile(r"\b(?:yield(?:s|ed)?|conversion|mmol|product amount|entry|entries)\b", re.IGNORECASE)
_PROCEDURE_EVIDENCE = re.compile(
    r"\b(?:afforded|isolated|purified|stirred|reaction mixture|scope|optimization|procedure)\b"
    r"|\b\d+(?:\.\d+)?\s*(?:mg|mmol|mL)\b", re.IGNORECASE,
)
_NMR_AXIS = re.compile(r"\bf[12]\s*\(\s*ppm\s*\)|\bchemical shift\s*\(\s*ppm\s*\)", re.IGNORECASE)
_INTERRUPTED_STREAM = re.compile(r"stream disconnected before completion|stream closed before response\.completed", re.I)
_NMR_TICKS = re.compile(r"(?:^|\s)(?:[-+−]?\d+(?:\.\d+)?\s+){5,}$")


def nmr_spectrum_heading(crop_text, page_text):
    """Read a spectrum heading from native SI text if the page has no reaction evidence."""
    label = _NMR_HEADING.match(unicodedata.normalize("NFKC", crop_text).strip())
    if label and not _REACTION_EVIDENCE.search(unicodedata.normalize("NFKC", page_text)):
        return label.group()
    return None


def nmr_plot_axis(crop_text, page_text):
    """Require an in-crop NMR axis and numeric ticks on a page without reaction evidence."""
    crop = " ".join(unicodedata.normalize("NFKC", crop_text).split())
    page = unicodedata.normalize("NFKC", page_text)
    if _REACTION_EVIDENCE.search(page) or _PROCEDURE_EVIDENCE.search(page):
        return None
    for axis in _NMR_AXIS.finditer(crop):
        if _NMR_TICKS.search(crop[:axis.start()]):
            return axis.group()
    return None


class TargetedResponseError(ValueError):
    """The model returned a response that could not be used as a crop record."""


class TargetedOutputLimitError(TargetedResponseError):
    """The provider stopped before returning the complete crop response."""


PROMPT = """Extract individual reactions and experimental rows reported in this crop. The accompanying text is
context for this region. Do not extract unrelated outcomes that occur only in the context.
Return an empty list for spectra, characterization plots, literature-only comparisons and proposed mechanisms.
Read all entries, series and independently reported products. Preserve the printed entry number or product label.
Keep zero, trace, inequalities and ranges as printed. Separate yield from conversion, selectivity and catalyst loading.
For multi-product rows, return an outcome for each explicitly reported compound and retain the shared entry.
Keep a reported outcome even if its structure or reaction components cannot be resolved. Use null for uncertain SMILES.
Only include measured or explicitly described outcomes. Preserve the yield basis when given and quote short source evidence.
Return JSON with keys role and reactions. Role is one of reaction_scheme, substrate_scope, optimization,
mechanism, control_experiment, synthetic_application, scale_up, compound_structures, spectra_or_data,
toc_graphic, other. Each reaction is an object with keys entry, reactants, products, conditions, additional_info,
and evidence. A molecule has label, name, and smiles. A condition has role and text.
Additional information is a list of objects with role, text and basis. Use role yield for an explicit yield.
Evidence is an object with source_id (image, or a supplied source ID) and quote.
"""

TABLE_BINDINGS_PROMPT = """
For a table, bind each outcome to the printed row and product column. If one numeric cell spans multiple product columns
and reports a combined or mixture yield, return one reaction with all the affected products, each with its individual printed
column label, and one yield with a combined or mixture basis. Never repeat a shared yield as an individual yield.
Preserve explicitly printed row variants such as feed or reactant ratios in the conditions for that individual row.
Use a product label only when the source prints a compound identifier. For an unlabeled product, leave its label null.
Yield, conversion and selectivity headings are measurement fields and never identify a compound.
Report recovered starting material as additional_info with role recovery and its compound identifier in label.
Keep its value and basis and never list it as a product. A product yield based on recovered starting material
remains a yield for that product.
Carry shared substrates from the scheme or table caption into each applicable row. Include the coupling partners
whose atoms enter the product. Put activating agents, bases and process additives in conditions with their roles.
Preserve the printed reactant salt form, disconnected counterions, and absolute stereochemistry when known.
A dash in an additive column means no additive. Omit that condition or give its text as "none".
"""


def run_targeted_figure(fig, sources, client, model, model_options, *, repair=False, table_bindings=False):
    image = base64.b64encode(Path(fig["image"]).read_bytes()).decode("ascii")
    context = "\n".join(f"[{source_id}] {value}" for source_id, value in sources)
    instruction = PROMPT
    table = is_table(fig)
    previous = fig.get("previous_page_image")
    if fig.get("detector_label") == "raster_page":
        instruction += (
            "\nThis image is a whole scanned page. For SI procedures, keep a measured yield with its exact "
            "printed product label, basis, and short quote even when the page does not identify all reactants. "
            "Use that product label for entry unless the record is an explicit table row. Keep separate variants "
            "distinct. Do not report product-characterization variants without an explicit outcome.\n"
        )
    if previous:
        instruction += (
            "The first image shows the bottom of the preceding page. Use it only to identify a product "
            "or procedure continued on the current page. Extract outcomes only from the second image.\n"
        )
    if table_bindings and table:
        instruction += TABLE_BINDINGS_PROMPT
    if repair:
        instruction += "\nThe previous answer could not be read. Return one complete JSON object with no Markdown.\n"
    message = [{"type": "text", "text": f"{instruction}\nRegion: {fig.get('name') or 'unnamed'}\n{context}"}]
    if previous:
        continuation = base64.b64encode(Path(previous).read_bytes()).decode("ascii")
        message.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{continuation}"}})
    message.append({"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image}"}})
    started = time.monotonic()
    response, _ = llm.final_json_call(client, model, [{"role": "user", "content": message}],
                                      model_options, stream=True, max_rounds=1)
    choice = response.choices[0]
    if choice.finish_reason == "length":
        raise TargetedOutputLimitError("targeted extraction reached its output limit")
    result = llm.loads_lenient(choice.message.content)
    if not isinstance(result, dict) or not isinstance(result.get("reactions"), list):
        raise TargetedResponseError("targeted extraction did not return a reaction list")

    reactions = []
    for row in result["reactions"]:
        if not isinstance(row, dict):
            raise TargetedResponseError("targeted extraction returned a malformed reaction")
        record = {key: [item for item in (row.get(key) or []) if isinstance(item, dict)]
                  for key in ("reactants", "products", "conditions", "additional_info")}
        if table:
            remove_outcome_product_labels(record["products"])
            separate_recovered_material(record)
        record.update(reaction_id=str(len(reactions)), entry=row.get("entry"), evidence=row.get("evidence"),
                      extraction_source="targeted_crop")
        reactions.append(record)

    if table:
        deduplicate_shared_recovery(reactions)
    return {"figure_id": fig["figure_id"], "status": "ok", "output": {"reactions": reactions},
            "targeted_role": result.get("role"), "seconds": round(time.monotonic() - started, 3)}


@contextmanager
def ordered_request_results(items, request, workers):
    """Run independent model requests with the caller's profiling context."""
    if workers == 1:
        yield map(request, items)
        return
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(copy_context().run, request, item) for item in items]
        yield (future.result() for future in futures)


@contextmanager
def targeted_crop_results(figures, sources_for, client, model, model_options, workers, *, repair=False, table_bindings=False):
    """Execute independent requests while exposing results in their original order."""
    def extract(figure):
        try:
            sources = sources_for(figure)
            try:
                return run_targeted_figure(figure, sources, client, model, model_options, table_bindings=table_bindings)
            except (json.JSONDecodeError, TargetedResponseError, APIError) as exc:
                interrupted = isinstance(exc, APIConnectionError) or (
                    type(exc) is APIError and _INTERRUPTED_STREAM.search(str(exc))
                )
                if not repair or (isinstance(exc, APIError) and not interrupted):
                    raise
                retry_options = model_options
                if (isinstance(exc, TargetedOutputLimitError) and model == "gpt-6.2-sol"
                        and model_options.get("max_tokens") == 14000):
                    retry_options = {**model_options, "max_tokens": 28000}
                return run_targeted_figure(figure, sources, client, model, retry_options, repair=True,
                                           table_bindings=table_bindings)
        except Exception as exc:
            return {"figure_id": figure["figure_id"], "status": "error",
                    "error": f"{type(exc).__name__}: {str(exc)[:300]}"}

    with pdf_stage("extract_figure"), ordered_request_results(figures, extract, workers) as results:
        yield results
