import json
from pathlib import Path
root=Path(__file__).resolve().parent
add={x["id"]:x["selected"] for x in json.loads((root/"screen-additions.json").read_text())}
papers=json.loads((root/"manifest.json").read_text())
output=[]
for p in papers:
    omitted=sorted(set(range(1,p["pages"]+1))-set(p["selected"])-set(add.get(p["id"],[])))
    if omitted:
        output.append({**p,"selected":omitted})
(root/"screen-omitted.json").write_text(json.dumps(output,indent=2)+"\n")
