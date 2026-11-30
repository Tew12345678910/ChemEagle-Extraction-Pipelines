import json
import re
from pathlib import Path
from score import graph, load_paper, number

root=Path(__file__).resolve().parent
manifest={p["id"]:p for p in json.loads((root/"manifest.json").read_text())}
specs=json.loads((root/"anchors.json").read_text())["images"]
out=[]
for spec in specs:
    ident,page=spec["id"],spec["page"]
    rows,_,_=load_paper(ident,"tables-crops-and-graphs")
    current=[r for r in rows if r.get("page")==page and (number(r.get("yield_pct")) or 0)>0]
    reasons=[]
    if any(graph(r.get("product_smiles")) is None for r in current):
        reasons.append("missing_or_invalid_product_connectivity")
    ocr=root/"ocr"/f"vision-{ident}.txt"
    if ocr.exists() and len(re.findall(r"(?im)^\d+[a-z]+[^\n]*\bR\s*=",ocr.read_text()))>=2:
        reasons.append("shared_structure_with_multiple_R_labels")
    if reasons:
        out.append({**manifest[ident],"selected":[page],"routing_reasons":reasons})
(root/"graph-escalation.json").write_text(json.dumps(out,indent=2)+"\n")
print([(p["id"],p["selected"],p["routing_reasons"]) for p in out])
