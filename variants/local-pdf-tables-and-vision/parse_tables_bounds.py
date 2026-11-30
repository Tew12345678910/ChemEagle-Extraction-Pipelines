import json
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HEADER = re.compile(r"\bEntry\b.*?\bYield[a-z]?\b", re.I)
CAPTION = re.compile(r"(?:^\s*|\s{3,})Table\s+(\d+)\b(?=\s*(?:\.|\s))", re.I)
CELL = re.compile(r"(\S+(?:[ \t]\S+)*)")
ENTRY = re.compile(r"(\d{1,3})([a-z⁰-⁹,]*)$",re.I)
NUMBER = re.compile(r"([<>≤≥~]?)\s*(\d{1,3}(?:\.\d+)?)(?:\s*%|[a-z])?$",re.I)

def cells(line):
    return [(m.start(1),m.group(1)) for m in CELL.finditer(line)]

def cell_at(row, offset, tolerance=3):
    hit=[(abs(x-offset), value) for x,value in cells(row) if abs(x-offset)<=tolerance]
    return min(hit)[1] if hit else None

def table_rows(page, page_no):
    lines=page.splitlines()
    for i, line in enumerate(lines):
        header=HEADER.search(line)
        if not header:
            continue
        entry_pos=header.start()
        yield_pos=header.end()-len(re.search(r"Yield[a-z]?$", header.group(), re.I).group())
        captions=[m for ln in lines[max(0,i-45):i] for m in CAPTION.finditer(ln)
                  if abs(m.start(1)-len("Table ")-entry_pos)<=7]
        if not captions:
            continue
        region=f"Table {captions[-1][1]}"
        candidates=[]
        body_end=i
        previous=0
        for j in range(i+1,min(i+125,len(lines))):
            row=lines[j]
            entry_cell=cell_at(row,entry_pos) or ""
            if re.fullmatch(r"Change(?:s)? from entry \d+",entry_cell,re.I) and candidates:
                body_end=j
                continue
            ent=ENTRY.fullmatch(entry_cell)
            if not ent:
                if candidates and j-body_end>2:
                    break
                continue
            entry=int(ent[1])
            if not 1<=entry<=100 or (previous and entry!=previous+1):
                break
            previous=entry
            body_end=j
            raw=cell_at(row,yield_pos)
            amt=NUMBER.fullmatch(raw or "")
            if amt and float(amt[2])<=100:
                candidates.append((entry,amt[1] or "=",float(amt[2]),raw,ent[2]))
        if len(candidates)<3 or candidates[0][0]!=1:
            continue
        footer="\n".join(ln[max(0,entry_pos-3):] for ln in lines[body_end+1:body_end+11])
        isolated=bool(re.search(r"(?i)\bisolated yield",footer))
        nmr=bool(re.search(r"(?i)\bNMR\b",footer))
        basis="mixed_review" if isolated and nmr else "isolated" if isolated else "nmr" if nmr else "unspecified"
        for entry,qualifier,amount,raw,entry_notes in candidates:
            yield {"page":page_no,"region":region,"entry":str(entry),"yield_pct":amount if qualifier=="=" else None,
                   "yield_bound_pct":amount if qualifier!="=" else None, "yield_qualifier":qualifier,
                   "yield_printed":raw,"entry_footnotes":entry_notes,"table_footer":footer,
                   "basis":basis,"evidence":f"Aligned Yield cell: {raw}","product_smiles":None}

def main():
    papers=json.loads((ROOT/"manifest.json").read_text())
    for p in papers:
        started=time.monotonic()
        rows=[]
        for page in range(1,p["pages"]+1):
            body=(ROOT/"inputs"/p["id"]/f"p{page:02d}.txt").read_text()
            rows.extend(table_rows(body,page))
        out=ROOT/"attempts"/"table-parser-bounds"/p["id"]
        out.mkdir(parents=True,exist_ok=True)
        (out/"parsed.json").write_text(json.dumps({"paper":p["id"],"flavor":"table-parser-bounds","status":"ok",
              "pages":list(range(1,p["pages"]+1)),"seconds":time.monotonic()-started,"rows":rows},indent=2))
        print(p["id"],len(rows),sorted({r["region"] for r in rows}))

if __name__=="__main__":
    main()
