"""Compare exact measured yields and product connectivity on annotated PDF locations."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
import json
from pathlib import Path
import re

from rdkit import Chem, rdBase


def outcome(value):
    text = str(value).strip().lower().replace("−", "-").replace("–", "-").replace("≤", "<=").replace("≥", ">=")
    text = re.sub(r"\s*\((?:isolated|nmr|gc|hplc)(?: yield)?\)$", "", text)
    if text in {"trace", "traces", "trace yield"}:
        return "trace"
    match = re.fullmatch(r"([<>]=?)?\s*(\d{1,3}(?:\.\d+)?)\s*%?(?:\s*-\s*(\d{1,3}(?:\.\d+)?)\s*%?)?"
                         r"(?:\s*(?:isolated )?yield)?", text)
    if not match:
        return None
    lo, hi = Decimal(match[2]), Decimal(match[3] or match[2])
    if not 0 <= lo <= hi <= 100:
        return None
    lo, hi = format(lo.normalize(), "f"), format(hi.normalize(), "f")
    return (match[1] or "") + lo + ("-" + hi if match[3] else "")


def entry_key(value):
    return re.sub(r"^(?:entry|row|compound|product|cycle)\s+#?\s*", "", str(value or "").strip().lower())


def region_key(value):
    match = re.search(r"\b(table|scheme|fig(?:ure)?\.?)\s*(s?\d+)\b", str(value or "").lower())
    if match:
        return ("figure" if match[1].startswith("fig") else match[1], match[2])
    return None


def graph(smiles):
    if not isinstance(smiles, str) or not smiles.strip() or "*" in smiles:
        return None
    with rdBase.BlockLogs():
        mol = Chem.MolFromSmiles(smiles)
    return Chem.MolToSmiles(mol, isomericSmiles=False) if mol is not None else None


def geometry_regions(figures, bounds):
    """Independently link detected crops to annotated regions in PDF point coordinates."""
    result = {}
    for fig in figures:
        x0, y0, x1, y1 = fig["bbox"]
        inside = []
        for ref in bounds:
            if (fig["doc"], fig["page"]) != (ref["doc"], ref["page"]):
                continue
            x2, y2, x3, y3 = ref["bbox"]
            overlap = max(0, min(x1, x3) - max(x0, x2)) * max(0, min(y1, y3) - max(y0, y2))
            crop_area = (x1 - x0) * (y1 - y0)
            reference_area = (x3 - x2) * (y3 - y2)
            if min(crop_area, reference_area) <= 0:
                continue
            crop_cover, reference_cover = overlap / crop_area, overlap / reference_area
            if (reference_cover >= 0.75 and crop_cover >= 0.20) or (
                    reference_cover >= 0.15 and crop_cover >= 0.65):
                inside.append(ref["region"])
        if len(inside) == 1:
            result[fig["figure_id"]] = inside[0]
    return result


_RATIO = re.compile(r"(?<![\d.])(\d+)\s*:\s*(\d+)(?![\d.])")
_YIELD_AT_RATIO = re.compile(r"(.+?)\s+at\s+[^;\n]*\bratio(?:\s+of)?\s+(\d+)\s*:\s*(\d+)", re.I)
_PRODUCT_IN_BASIS = re.compile(r"yield of [^;,.]*?\s(\d+[a-z]?)\b", re.I)


def yield_claims(row, products, conditions):
    for item in [row, *products]:
        for key in ("yield_percent", "yield"):
            value = outcome(item.get(key))
            if value is not None:
                yield value, entry_key(item.get("label")), frozenset(), False
    for item in conditions + (row.get("additional_info") or []):
        if not isinstance(item, dict) or item.get("role") != "yield":
            continue
        text = str(item.get("text") or "").strip()
        ratio = _YIELD_AT_RATIO.fullmatch(text)
        value = outcome(ratio[1] if ratio else text)
        if value is None:
            continue
        basis = str(item.get("basis") or "")
        joint = bool(re.search(r"\b(?:mixture|combined|joint)\b", basis, re.I))
        label = entry_key(item.get("product_label") or item.get("label"))
        if not label and not joint and (basis_label := _PRODUCT_IN_BASIS.search(basis)):
            label = entry_key(basis_label[1])
        yield value, label, frozenset({f"{ratio[2]}:{ratio[3]}"}) if ratio else frozenset(), joint


def predictions(document, *, regions_by_figure=None, row_links=None):
    paras = {p["id"]: p for p in document["paragraphs"]}
    for row in document["reactions"] + (document.get("reported_si_yields") or []):
        if row.get("proposed_step"):
            continue
        products = [m for m in row.get("products") or [] if isinstance(m, dict)]
        labels = frozenset(filter(None, (entry_key(m.get("label")) for m in products)))
        row_entries = frozenset(filter(None, (entry_key(row.get(k)) for k in ("entry", "entry_label"))))
        if row_links:
            audited = row_links.get(row.get("figure_id"), {}).get(str(row.get("reaction_id")))
            if audited:
                row_entries |= {entry_key(audited)}
        entries = labels | row_entries
        if len(labels) > 1:
            entries |= {"/".join(sorted(labels))}
        graphs = frozenset(filter(None, (graph(m.get("smiles")) for m in products)))
        conditions = row.get("conditions") or []
        row_context = [str(row.get(k) or "") for k in ("entry", "entry_label")]
        row_context.extend(str(c.get("text") or "") for c in conditions
                           if isinstance(c, dict) and c.get("role") != "yield")
        variants = frozenset(f"{n}:{m}" for n, m in _RATIO.findall(" ".join(row_context)))
        if not variants and isinstance(evidence := row.get("evidence"), dict):
            variants = frozenset(f"{n}:{m}" for n, m in _RATIO.findall(str(evidence.get("quote") or "")))
        if regions_by_figure is None:
            region = row.get("figure") or row.get("source_reference")
        else:
            region = regions_by_figure.get(row.get("figure_id"))
        location = (row.get("doc"), row.get("page"), region_key(region))
        claims = list(yield_claims(row, products, conditions))
        if not claims and graphs:
            yield (*location, entries, labels, variants, None, graphs)
        for value, label, specific_variants, joint in claims:
            if label:
                claim_labels = frozenset({label})
                claim_entries = row_entries | claim_labels
                claim_graphs = frozenset(filter(None, (graph(m.get("smiles")) for m in products
                                                      if entry_key(m.get("label")) == label)))
            else:
                claim_labels, claim_entries, claim_graphs = labels, entries, graphs
            if (location[2] and location[2][0] == "table" and claim_labels
                    and (len(claim_labels) == 1 or joint) and all(c.isdecimal() for c in claim_labels)):
                columns = sorted(claim_labels, key=int)
                claim_entries |= {"/".join(column + key for column in columns)
                                  for key in row_entries if re.fullmatch("[a-z]", key)}
            yield (*location, claim_entries, claim_labels, specific_variants or variants, value, claim_graphs)
        for mention in row.get("text_mentions") or []:
            para = paras.get(mention.get("source_id"))
            value = outcome(mention.get("yield"))
            if para and para.get("pages") and value is not None:
                yield (para["doc"], para["pages"][0], None, entries, labels, variants, value, graphs)


def score(gold, predictions):
    """Link claims by source location and identifiers independently of their yield."""
    counts = Counter()
    details = []
    by_location = defaultdict(set)
    for pred in predictions:
        by_location[pred[:3]].add(pred)
    matched = set()
    scopes = set()
    for ref in gold:
        location = (ref["doc"], ref["page"], region_key(ref["region"]))
        scopes.add(location)
        expected = outcome(ref["printed"])
        counts["scoped_references"] += 1
        counts["yield_references"] += expected is not None
        counts["graph_references"] += bool(ref["smiles"])
        candidates = {p for p in by_location[location] if ref["entry"] in p[3]
                      and (not ref["product"] or ref["product"] in p[4])
                      and (not ref["variant"] or ref["variant"] in p[5])}
        values = {p[6] for p in candidates} - {None}
        match = expected is not None and values == {expected}
        ref_graph = graph(ref["smiles"])
        graphs = set().union(*(p[7] for p in candidates))
        graph_match = bool(ref_graph and graphs == {ref_graph})
        counts["yield_exact"] += match
        counts["graph_exact"] += graph_match
        counts["yield_and_graph_exact"] += match and graph_match
        counts["claim_on_unreported_row"] += bool(values and expected is None)
        if match:
            matched.update(p for p in candidates if p[6] is not None)
        details.append({**ref, "claimed": sorted(values), "yield_exact": match, "graph_exact": graph_match})
    counts["unique_yield_claims_in_scope"] = sum(p[6] is not None for loc in scopes for p in by_location[loc])
    counts["exact_unique_yield_claims_in_scope"] = len(matched)
    return dict(counts), details


def paired_summary(report):
    baseline = report.get("baseline", {})
    summaries = {}
    for arm, results in report.items():
        if arm == "baseline":
            continue
        families = sorted(f for f, result in results.items() if result["status"] == "scored"
                          and baseline.get(f, {}).get("status") == "scored")
        if not families:
            summaries[arm] = {"matched_families": [], "all_families_scored": False}
            continue
        summary = {"matched_families": families, "all_families_scored": set(families) == set(baseline)}
        for label, runs in (("baseline", baseline), ("candidate", results)):
            rows = [runs[f] for f in families]
            counts = {source: Counter() for source in
                      ("article", "supporting_information", "article_geometry", "article_audited")
                      if all(source in row for row in rows)}
            for row in rows:
                for source, counter in counts.items():
                    counter.update(row[source])
            summary[label] = {
                "observed_wall_seconds": sum(r["wall_seconds"] for r in rows),
                "post_layout_seconds": sum(r["wall_seconds"] - r["stage_seconds"]["parse_document"] for r in rows),
                "calls": sum(r["calls"] for r in rows),
                "calls_failed": sum(r["calls_failed"] for r in rows),
                "calls_missing_token_usage": sum(r["calls_missing_token_usage"] for r in rows),
                "reported_input_tokens": sum(r["reported_input_tokens"] for r in rows),
                "reported_output_tokens": sum(r["reported_output_tokens"] for r in rows),
                "figure_errors": sum(len(r["figure_errors"]) for r in rows),
                **counts,
            }
        summaries[arm] = summary
    return summaries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path)
    parser.add_argument("runs", type=Path)
    parser.add_argument("--arm", action="append", required=True)
    parser.add_argument("--details", type=Path)
    parser.add_argument("--summary", type=Path)
    parser.add_argument("--region-bounds", type=Path, help="independent article region boxes in PDF points")
    parser.add_argument("--row-links", type=Path, help="source-audited native row identifier links by arm and family")
    args = parser.parse_args()
    gold = defaultdict(list)
    for row in json.loads(args.gold.read_text(encoding="utf-8")):
        gold[row["family"]].append(row)
    bounds = json.loads(args.region_bounds.read_text(encoding="utf-8")) if args.region_bounds else {}
    row_links = json.loads(args.row_links.read_text(encoding="utf-8")) if args.row_links else None

    report = {}
    details = []
    for arm in args.arm:
        report[arm] = {}
        for family, rows in gold.items():
            run = args.runs / arm / family
            paths = [run / name for name in ("document.json", "profile.json", "process-exit.json")]
            if not all(p.is_file() for p in paths):
                report[arm][family] = {"status": "no completed document and profile"}
                continue
            doc, profile, receipt = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
            if receipt["returncode"] or profile["status"] != "returned":
                report[arm][family] = {"status": "run failed"}
                continue
            pred = list(predictions(doc))
            article, article_details = score([r for r in rows if r["doc"] == "main"], pred)
            supplement, si_details = score([r for r in rows if r["doc"] != "main"], pred)
            details.extend({"arm": arm, **row} for row in article_details + si_details)
            calls = profile["calls"]
            report[arm][family] = {
                "status": "scored", "article": article, "supporting_information": supplement,
                "wall_seconds": profile["wall_seconds"], "stage_seconds": profile["stage_seconds"],
                "detection_cache": receipt.get("detection_cache"),
                "calls": len(calls), "calls_failed": sum(c["status"] == "failed" for c in calls),
                "calls_missing_token_usage": sum(c["prompt_tokens"] is None or c["completion_tokens"] is None for c in calls),
                "reported_input_tokens": sum(c["prompt_tokens"] or 0 for c in calls),
                "reported_output_tokens": sum(c["completion_tokens"] or 0 for c in calls),
                "figure_errors": doc["summary"]["figure_errors"],
            }
            if family in bounds:
                linked = geometry_regions(doc["figures"], bounds[family])
                article_rows = [r for r in rows if r["doc"] == "main"]
                geometry, geometry_details = score(article_rows, predictions(doc, regions_by_figure=linked))
                report[arm][family]["article_geometry"] = geometry
                details.extend({"arm": arm, "region_link": "geometry", **row} for row in geometry_details)
                if row_links is not None:
                    audited, audited_details = score(
                        article_rows, predictions(doc, regions_by_figure=linked,
                                                  row_links=row_links.get(arm, {}).get(family)))
                    report[arm][family]["article_audited"] = audited
                    details.extend({"arm": arm, "region_link": "audited", **row} for row in audited_details)
    if args.details:
        args.details.write_text(json.dumps(details, indent=2) + "\n", encoding="utf-8")
    if args.summary:
        args.summary.write_text(json.dumps(paired_summary(report), indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
