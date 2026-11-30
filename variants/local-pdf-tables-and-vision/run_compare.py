import argparse
import base64
import concurrent.futures
import hashlib
import json
import re
import shlex
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
INSTRUCTIONS = """Extract explicitly reported experimental product yields from the supplied pages of this chemistry article. Report every individually identifiable yield, including zero, if shown. Read column headings and table footnotes; separate yield from ee, er, conversion, selectivity, or catalyst loading. Prefer entries, product labels, or scale labels printed in the source. Use the source's Table, Scheme or Figure number exactly. In visual panels respect the association between each product label and its yield. Do not infer a yield, convert selectivity, or copy examples from citations. Adjacent pages may be supplied as context. Output a single JSON object with key rows, each row with keys page (physical page number), region (e.g. Scheme 1 or Table 2), entry (the printed row or product identifier), yield_pct (numeric), basis (isolated, nmr, hplc, gc, or unspecified as explicitly supported), evidence (short quoted source text or printed label/value), product_smiles (only when clear from explicit text or the displayed structure, else null). If one table or figure has multiple separately reported yields for one label, use distinct entries tied to the printed evidence. Group by page, region and entry. Output only JSON. Keep each row compact."""

def cfg():
    path = Path.home() / ".cli-proxy-api/client.env"
    values = {}
    for line in path.read_text().splitlines():
        line = line.strip().removeprefix("export ")
        if "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            parts = shlex.split(value)
            if len(parts) == 1:
                values[key] = parts[0]
    base = values["OPENAI_BASE_URL"].rstrip("/")
    assert base == "http://127.0.0.1:8317/v1"
    return base, values["OPENAI_API_KEY"]

def jobs_for(papers, flavor):
    if flavor in {"crop","table-graph","crop-luna"}:
        anchors=json.loads((ROOT/"anchors.json").read_text())["images"]
        # Known matched image regions for a controlled comparison. Region selection is scored separately.
        table_ids={"e2c9502da59a410b","e3e3491228ff983d","c354e168b08d111c"}
        wanted={p["id"] for p in papers}
        wanted=(wanted & table_ids) if flavor=="table-graph" else (wanted-table_ids)
        for spec in anchors:
            if spec["id"] in wanted:
                yield spec["id"], flavor, [spec["page"]]
        return
    for paper in papers:
        pages = list(range(1, paper["pages"]+1)) if flavor == "text" else paper["selected"]
        chunk_size = 20 if flavor == "text" else 3
        for offset in range(0, len(pages), chunk_size):
            yield paper["id"], flavor, pages[offset:offset+chunk_size]

def content_for(ident, flavor, pages):
    folder = ROOT / "inputs" / ident
    content = [{"type":"text","text": INSTRUCTIONS}]
    if flavor in {"crop","table-graph","crop-luna"}:
        crop=(ROOT/"anchors"/(ident+".png")).read_bytes()
        content.append({"type":"text","text":f"PHYSICAL PAGE {pages[0]}. This is one source panel. Return rows from this panel only."})
        content.append({"type":"image_url","image_url":{"url":"data:image/png;base64,"+base64.b64encode(crop).decode()}})
        return content
    for page in pages:
        page_text = (folder / f"p{page:02d}.txt").read_text()
        content.append({"type":"text", "text": f"PHYSICAL PAGE {page}\n" + page_text[:12500]})
        if flavor in {"vision","screen-add","screen-omitted","graph-escalation"}:
            image = base64.b64encode((folder / f"p{page:02d}.jpg").read_bytes()).decode()
            content.append({"type":"image_url", "image_url":{"url": "data:image/jpeg;base64," + image}})
    return content

def write_atomic(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)

def run(job, base, token):
    ident, flavor, pages = job
    folder = ROOT / "attempts" / flavor / ident
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / ("pages-" + "-".join(map(str, pages)) + ".json")
    if dest.exists():
        saved = json.loads(dest.read_text())
        if saved["status"] == "ok":
            return
        dest = dest.with_name(dest.stem + f"-retry-{int(time.time())}.json")
    model = "gpt-6-luna" if flavor in {"text","crop-luna"} else "gpt-6.2-sol"
    effort = "none" if flavor in {"text","crop-luna"} else "low"
    payload = {"model":model, "reasoning_effort": effort, "max_completion_tokens": 16000,
               "messages":[{"role":"user","content":content_for(ident, flavor, pages)}]}
    data = json.dumps(payload).encode()
    request = urllib.request.Request(base+"/chat/completions", data=data,
              headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    output = {"paper":ident,"flavor":flavor,"pages":pages,"model":model,"effort":effort,
              "request_sha256":hashlib.sha256(data).hexdigest(),"request_bytes":len(data),"attempts":[]}
    began=time.monotonic()
    print("start",flavor,ident,pages,flush=True)
    for index in range(6):
        start=time.monotonic()
        try:
            with urllib.request.urlopen(request,timeout=240) as response:
                result=json.load(response)
            if token in json.dumps(result):raise ValueError("Credential in response")
            answer=result["choices"][0]
            content=answer["message"]["content"]
            output.update(raw=content, usage=result.get("usage"), response_model=result.get("model"),
                          finish_reason=answer.get("finish_reason"))
            decoded=json.loads(re.sub(r"(?s)^\s*```(?:json)?\s*(.*?)\s*```\s*$",r"\1",content))
            if not isinstance(decoded,dict) or not isinstance(decoded.get("rows"),list):
                raise ValueError("Invalid result shape")
            output.update(status="ok",rows=decoded["rows"])
        except urllib.error.HTTPError as exc:
            output.update(status="error",error=f"HTTP {exc.code}")
        except (TimeoutError,urllib.error.URLError) as exc:
            output.update(status="error",error=type(exc).__name__)
        except (ValueError,TypeError,KeyError,IndexError) as exc:
            output.update(status="error",error=type(exc).__name__)
        output["attempts"].append({"status":output["status"],"seconds":round(time.monotonic()-start,2),
                                    "error":output.get("error") if output["status"]=="error" else None})
        output["seconds"]=round(time.monotonic()-began,2)
        write_atomic(dest, output)
        if output["status"]=="ok" or output.get("error") in {"HTTP 400","HTTP 401","HTTP 403","HTTP 404"}:
            break
        if index < 5:
            time.sleep(min(10*2**index,60))
    print("finish",flavor,ident,pages,output["status"],output["seconds"],len(output.get("rows",[])),flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("flavor",choices=["text","vision","crop","screen-add","table-graph","crop-luna","screen-omitted","graph-escalation"])
    parser.add_argument("--workers",type=int,default=2)
    parser.add_argument("--paper")
    args=parser.parse_args()
    manifest={"screen-add":"screen-additions.json","screen-omitted":"screen-omitted.json","graph-escalation":"graph-escalation.json"}.get(args.flavor,"manifest.json")
    papers=json.loads((ROOT/manifest).read_text())
    if args.paper:
        papers=[p for p in papers if p["id"]==args.paper]
    base, token=cfg()
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures=[pool.submit(run,j,base,token) for j in jobs_for(papers,args.flavor)]
        for future in concurrent.futures.as_completed(futures):
            future.result()

if __name__ == "__main__":
    main()
