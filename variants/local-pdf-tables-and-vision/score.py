import collections
import csv
import json
import re
from pathlib import Path

from rdkit import Chem, RDLogger
RDLogger.DisableLog("rdApp.*")
ROOT = Path(__file__).resolve().parent

def region_key(value):
    text=str(value or "").lower()
    match=re.search(r"\b(table|scheme|fig(?:ure)?\.?)\s*([s]?\d+)\b",text)
    if match:
        return ("figure" if match[1].startswith("fig") else match[1],match[2])
    return None

def entry_key(value, table):
    text=str(value or "").strip().lower()
    if table:
        text=re.sub(r"^(?:table\s+[s]?\d+\s*[:.,;\-]?\s*)?(?:entry\s*|row\s*)?","",text)
        match=re.fullmatch(r"(\d+)(?:[a-z]|\^?[a-z]|\([a-z]\))?\s*[.,]?",text)
    else:
        text=re.sub(r"^(?:(?:fig(?:ure)?\.?|scheme)\s+\d+\s*[:.,;\-]?\s*)?(?:product\s+|compound\s+|entry\s+)?","",text)
        match=re.fullmatch(r"(\d+[a-z]+)(?:\s*\([^)]*\))?\s*[.,]?",text)
    return match[1] if match else None

def number(value):
    if isinstance(value,bool):
        return None
    text=str(value).strip().removesuffix("%").strip()
    if re.fullmatch(r"\d{1,3}(?:\.\d+)?",text) and 0 <= float(text) <= 100:
        return float(text)
    return None

def graph(s):
    if not isinstance(s,str) or not s or '*' in s:
        return None
    mol=Chem.MolFromSmiles(s)
    if mol is None:return None
    return Chem.MolToSmiles(mol,isomericSmiles=False)

def load_paper(ident,flavor):
    if flavor=="hybrid":
        path=ROOT/"hybrid"/ident
        status_path=path/"status.json"
        if not status_path.exists():
            return [],[],False
        status=json.loads(status_path.read_text())
        if status["phase"]!="completed" or not (path/"final.json").exists():
            return [],[status],False
        answer=json.loads((path/"final.json").read_text())
        rows=[]
        for row in answer.get("reactions",[]):
            for prod in row.get("products") or [{}]:
                if not isinstance(prod,dict):
                    continue
                rows.append({"region":row.get("source_reference"),"page":status["task"]["page"],
                  "entry":row.get("entry_label") or prod.get("label"),
                  "yield_pct":prod.get("yield_percent",prod.get("yield",row.get("yield_percent",row.get("yield")))),
                  "product_smiles":prod.get("smiles")})
        return rows,[{**status,"usage":answer.get("usage",{})}],True
    if flavor=="focused-graph-escalation":
        rows, records, ran=load_paper(ident,"tables-crops-and-graphs")
        extra, requests, _=load_paper(ident,"graph-escalation")
        def key(row):
            region=region_key(row.get("region"))
            return (str(row.get("page")),region,entry_key(row.get("entry"),bool(region and region[0]=="table")),
                    number(row.get("yield_pct")))
        fresh=collections.defaultdict(dict)
        for row in extra:
            raw=row.get("product_smiles")
            if graph(raw):
                fresh[key(row)][graph(raw)]=raw
        for row in rows:
            variants=fresh.get(key(row),{})
            if len(variants)==1:
                row["product_smiles"]=next(iter(variants.values()))
        return rows,records+requests,ran
    if flavor in {"page-plus-tables","all-pages-plus-tables"}:
        vision_mode="vision-all-pages" if flavor=="all-pages-plus-tables" else "vision-plus-caption-fix"
        vision, records, ran=load_paper(ident,vision_mode)
        tables, parse_records, _=load_paper(ident,"table-parser-bounds")
        def key(row):
            region=region_key(row.get("region"))
            return (str(row.get("page")),region,entry_key(row.get("entry"),True))
        table_values={key(row):row for row in tables}
        used=set()
        for row in vision:
            k=key(row)
            if k in table_values:
                entry=table_values[k]
                row.update({field:entry.get(field) for field in ("yield_pct","yield_bound_pct","yield_qualifier","yield_printed")})
                used.add(k)
        vision.extend(row for k,row in table_values.items() if k not in used)
        return vision,records+parse_records,ran
    if flavor=="ocr-cascade-replay":
        if ident in TABLE_IDS:
            return load_paper(ident,"table-parser")
        route=json.loads((ROOT/"ocr-gate.json").read_text())[ident]
        base_rows, base_records, base_ran=load_paper(ident,"crop-luna")
        if route["escalated_to_sol"]:
            sol_rows, sol_records, sol_ran=load_paper(ident,"crop")
            if sol_ran:
                return sol_rows, base_records+sol_records, True
        return base_rows, base_records, base_ran
    if flavor in {"tables-plus-crops","tables-crops-and-graphs","tables-plus-luna-crops"}:
        requested="table-parser" if ident in TABLE_IDS else ("crop-luna" if flavor=="tables-plus-luna-crops" else "crop")
    else:
        requested=flavor
    paths=sorted((ROOT/"attempts"/requested/ident).glob("*.json"))
    if flavor in {"vision-plus-caption-fix","vision-all-pages"}:
        paths=sorted((ROOT/"attempts"/"vision"/ident).glob("*.json"))
        paths+=sorted((ROOT/"attempts"/"screen-add"/ident).glob("*.json"))
        if flavor=="vision-all-pages":
            paths+=sorted((ROOT/"attempts"/"screen-omitted"/ident).glob("*.json"))
    by_pages={}
    for p in paths:
        a=json.loads(p.read_text())
        key=tuple(a["pages"])
        if key not in by_pages or a["status"]=="ok":
            by_pages[key]=a
    records=list(by_pages.values())
    results=[a for a in records if a["status"]=="ok"]
    rows=[r for a in results for r in a["rows"] if isinstance(r,dict)]
    if flavor=="tables-crops-and-graphs" and ident in TABLE_IDS:
        path_results=sorted((ROOT/"attempts"/"table-graph"/ident).glob("*.json"))
        extras=[json.loads(p.read_text()) for p in path_results]
        good=[a for a in extras if a["status"]=="ok"]
        if good:
            records += [good[-1]]
            candidates=collections.defaultdict(set)
            for row in good[-1]["rows"]:
                k=(str(row.get("page")),entry_key(row.get("entry"),True),number(row.get("yield_pct")))
                g=row.get("product_smiles")
                if graph(g):
                    candidates[k].add(g)
            for row in rows:
                k=(str(row.get("page")),entry_key(row.get("entry"),True),number(row.get("yield_pct")))
                values=candidates.get(k,set())
                if len(values)==1:
                    row["product_smiles"]=next(iter(values))
    return rows,records,bool(results)

def main():
    gold=json.loads((ROOT/"gold-reviewed.json").read_text())
    papers={x["id"]:x for x in json.loads((ROOT/"manifest.json").read_text())}
    all_stats={}
    details=[]
    for flavor in ("table-parser","text","vision","vision-plus-caption-fix","page-plus-tables","all-pages-plus-tables","tables-plus-crops","tables-crops-and-graphs","tables-plus-luna-crops","ocr-cascade-replay","focused-graph-escalation","hybrid"):
        totals=collections.Counter()
        per={}
        for ident, case in gold.items():
            rows, records, ran = load_paper(ident,flavor)
            table=case["target"].startswith("Table")
            checked=collections.defaultdict(list)
            for row in rows:
                page_ok=str(row.get("page")) in set(map(str,case["pages"]))
                region=region_key(row.get("region"))
                target=region_key(case["target"])
                # The matched-crop remedies see one hand-localized region, and
                # the first two table headings may not be inside the crop.
                scope_ok=region==target or (flavor in {"hybrid","tables-plus-crops","tables-crops-and-graphs","tables-plus-luna-crops","ocr-cascade-replay","focused-graph-escalation"} and region is None)
                if page_ok and scope_ok:
                    key=entry_key(row.get("entry"),table)
                    if key:
                        checked[key].append(row)
            s=collections.Counter(papers_run=int(ran),rows=len(case["rows"]), output_rows=len(rows))
            if flavor=="hybrid":
                s["calls"]=sum(len(a.get("requests",[])) for a in records)
                s["relay_errors"]=sum(len(a.get("request_errors",[])) for a in records)
            else:
                s["calls"]=sum(len(a.get("attempts",[])) for a in records)
                s["jobs"]=len(records)
                s["succeeded"]=sum(a.get("status")=="ok" for a in records)
                s["input_tokens"]=sum((a.get("usage") or {}).get("prompt_tokens") or 0 for a in records)
                s["output_tokens"]=sum((a.get("usage") or {}).get("completion_tokens") or 0 for a in records)
            s["seconds"]=round(sum(a.get("seconds",0) for a in records),3)
            for key,val in case["rows"].items():
                rows_here=checked.get(key,[])
                v={number(r.get("yield_pct")) for r in rows_here}
                v.discard(None)
                cat="missing" if not v else ("correct" if v=={float(val["yield_pct"])} else ("conflicting" if len(v)>1 else "wrong"))
                s[cat]+=1
                g=graph(val.get("product_smiles")) if val["yield_pct"] else None
                gs={graph(x.get("product_smiles")) for x in rows_here}
                gs.discard(None)
                if g:
                    s["reference_graphs"]+=1
                    s["valid_graph_returned"]+=bool(gs)
                    s["connectivity_exact"]+=gs=={g}
                    s["yield_and_connectivity_exact"]+=cat=="correct" and gs=={g}
                details.append({"workflow":flavor,"paper":ident,"page":case["pages"][0],
                     "region":case["target"],"entry":key,"reference_yield":val["yield_pct"],"returned_yields":str(sorted(v)),
                     "outcome":cat,"graph_reference_available":bool(g),"connectivity_exact":bool(g and gs=={g})})
            s["numeric_on_non_numeric_row"]=sum(any(number(r.get("yield_pct")) is not None for r in checked.get(k,[])) for k in case["non_numeric_rows"])
            s["extra_numeric_labels"]=sum(k not in case["rows"] and k not in case["non_numeric_rows"] and
                                          any(number(r.get("yield_pct")) is not None for r in a) for k,a in checked.items())
            per[ident]=dict(s)
            totals.update(s)
        all_stats[flavor]={"total":dict(totals),"per_paper":per}
    (ROOT/"metrics.json").write_text(json.dumps(all_stats,indent=2)+"\n")
    with (ROOT/"row-scores.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(details[0]))
        writer.writeheader()
        writer.writerows(details)
    for k,s in all_stats.items():
        print(k,s["total"])

TABLE_IDS={"e2c9502da59a410b","e3e3491228ff983d","c354e168b08d111c"}
if __name__ == "__main__":
    main()
