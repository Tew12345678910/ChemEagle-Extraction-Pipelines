import collections
import json
import re
from pathlib import Path

import pdfplumber

root=Path(__file__).resolve().parent
caption=re.compile(r"^(Table|Scheme|Fig(?:ure)?\.?)\s+(S?\d+)\b",re.I)

def page_words(pdf, number):
    return pdf.pages[number-1].extract_words(x_tolerance=1.5,y_tolerance=2.5)

def nearby_captions(f,words):
    x0,y0,x1,y1=f["bbox"]
    lines=collections.defaultdict(list)
    for w in words:
        if x0-12 <= w["x0"] <= x1+12 and y0-42 <= w["top"] <= y1+42:
            lines[round(w["top"]/3)].append(w)
    sides=["Table"] if f.get("detector_label")=="table" else ["Scheme","Figure"]
    found=[]
    for items in lines.values():
        # Do not allow the line to cross into an adjacent column.
        items.sort(key=lambda x:x["x0"])
        first=items[0]
        match=caption.match(" ".join(w["text"] for w in items))
        if not match:
            continue
        kind="Figure" if match[1].lower().startswith("fig") else match[1].title()
        if kind not in sides:
            continue
        vertical=min(abs(first["top"]-y0),abs(first["top"]-y1))
        horizontal=abs(first["x0"]-x0)
        if vertical <= 40 and horizontal <= 32:
            found.append((vertical+.35*horizontal,f"{kind} {match[2].upper()}"))
    return sorted(found)

def main():
    manifest=json.loads((root/"manifest.json").read_text())
    output={}
    for p in manifest:
        ident=p["id"]
        data=json.loads((root/"detector"/ident/"doc.json").read_text())
        with pdfplumber.open(p["pdf"]) as pdf:
            pages={i:page_words(pdf,i) for i in {f["page"] for f in data["figures"]}}
        guesses=[]
        for f in data["figures"]:
            candidates=nearby_captions(f,pages[f["page"]]) if not f["name"] else []
            linked=f["name"] or (candidates[0][1] if candidates else None)
            guesses.append({"id":f["figure_id"],"page":f["page"],"original":f["name"],"linked":linked,
                    "bbox":f["bbox"],"detector_label":f.get("detector_label"),"source_candidates":candidates})
        output[ident]=guesses
    (root/"caption-links.json").write_text(json.dumps(output,indent=2)+"\n")
    for row in json.loads((root/"detector-audit.json").read_text()):
        linked=next(f["linked"] for f in output[row["id"]] if f["id"]==row["best_id"])
        print(row["id"],row["target"],row["best_label"],linked)

if __name__=="__main__":
    main()
