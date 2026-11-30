"""Development-only follow-up for source-faithful Markush representation."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import argparse
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from dotenv import dotenv_values
from efficient import atomic_json,ExtractionError
from faithful_accuracy import extract_faithful,FAITHFUL_PROMPT
from search_accuracy import OUT,SOURCE,SCREEN


def main():
    p=argparse.ArgumentParser();p.add_argument('--env-file',type=Path,required=True)
    p.add_argument('--phase',choices=['screen','validate'],default='screen');a=p.parse_args()
    e=dotenv_values(a.env_file);key=e.get('NEW_API_KEY') or e.get('API_KEY')
    if not key:raise SystemExit('No key configured')
    images=SCREEN if a.phase=='screen' else json.loads((ROOT/'benchmark-runs/visual-review-probe-2026-10-02/images.json').read_text())
    models=['gemini-3.7-flash','gpt-5.6-sol']
    out=OUT/('faithful-'+a.phase);out.mkdir(parents=True,exist_ok=True)
    atomic_json(out/'manifest.json',{'images':images,'models':models,'prompt':FAITHFUL_PROMPT,
        'prompt_sha256':hashlib.sha256(FAITHFUL_PROMPT.encode()).hexdigest(),
        'note':'Development follow-up with explicit unknown R groups. Validation uses separate eight-image sample, previously evaluated in earlier experiments. No GT sent to model.'})
    data={model:json.loads((out/model/'aggregate.json').read_text()) if (out/model/'aggregate.json').exists()
          else {'config':{'model':model,'design':'faithful'},'images':images,'runs':[],'status':'running'} for model in models}
    def one(model,image):
        run={'image':image,'exit_code':1}
        try:
            r,m=extract_faithful(SOURCE/image,key,model);run.update(exit_code=0,result={'results':[r],'meta':m},wall_seconds=m['wall_seconds'])
        except ExtractionError as e:run.update(error=str(e),meta=e.metadata,wall_seconds=e.metadata.get('wall_seconds',0))
        return model,run
    jobs=[(m,n) for n in images for m in models if n not in {r['image'] for r in data[m]['runs']}]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for future in as_completed([pool.submit(one,*j) for j in jobs]):
            model,run=future.result();data[model]['runs'].append(run)
            atomic_json(out/model/'aggregate.json',data[model])
            print(model,run['image'],run.get('error','ok'),flush=True)
    for model,d in data.items():
        d['status']='completed';atomic_json(out/model/'aggregate.json',d)


if __name__=='__main__':main()
