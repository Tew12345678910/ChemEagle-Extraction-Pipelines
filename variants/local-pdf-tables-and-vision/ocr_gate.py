import json
import re
from pathlib import Path
from score import load_paper, entry_key, TABLE_IDS

ROOT=Path(__file__).resolve().parent
manifest=json.loads((ROOT/"manifest.json").read_text())
audit={}
for p in manifest:
    ident=p["id"]
    if ident in TABLE_IDS:
        continue
    text=(ROOT/"ocr"/f"vision-{ident}.txt").read_text()
    ocr_labels=set()
    for ln in text.splitlines():
        match=re.match(r"^\s*(\d{1,2}[a-z]{1,2})(?=$|[.:(,;*\s])",ln,re.I)
        if match:
            suffix=ln[match.end():].strip()
            if not suffix.strip("*.:;,") or "%" in suffix and not re.search(r"\bmol\b",suffix,re.I):
                ocr_labels.add(match[1].lower())
    rows, records, ran=load_paper(ident,"crop-luna")
    predicted={entry_key(row.get("entry"),False) for row in rows}
    missing=sorted(ocr_labels-predicted)
    audit[ident]={"ocr_labels":sorted(ocr_labels),"luna_labels":sorted(x for x in predicted if x),
        "missing_in_luna":missing,"escalated_to_sol":bool(missing) or not ran}
    print(ident,len(ocr_labels),len(predicted),missing)
(ROOT/"ocr-gate.json").write_text(json.dumps(audit,indent=2)+"\n")
