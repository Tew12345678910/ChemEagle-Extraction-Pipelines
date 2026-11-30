"""Small development screen, then fixed-sample validation of selected routes."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from dotenv import dotenv_values
import requests
from efficient import BASE_URL, ExtractionError, atomic_json
from accuracy_pipeline import extract_accuracy, PROMPT, TOPOLOGY_PROMPT, TEMPLATE_PROMPT, INVENTORY_PROMPT
from legacy_score import ground_truth_by_image

OUT=ROOT/'benchmark-runs/accuracy-search-2026-10-02'
SOURCE=Path('/Users/mathus/Downloads/r_group_resolution_diagrams')
MODELS=['gemini-3.7-flash','gpt-5.6-sol','gpt-5.6-terra','qwen/qwen3.8-max']
SCREEN=['acs.joc.3c00760 example 2.png','ajoc.202200603 example 1.png','acs.joc.3c00999 example 1.png']


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--env-file',type=Path,required=True)
    p.add_argument('--phase',choices=['screen','validate'],default='screen')
    p.add_argument('--max-spend-hkd',type=float,default=55)
    a=p.parse_args()
    env=dotenv_values(a.env_file);key=env.get('NEW_API_KEY') or env.get('API_KEY')
    if not key:raise SystemExit('No key configured')
    def balance():
        r=requests.get(BASE_URL+'/balance',headers={'api-key':key},timeout=30)
        if not r.ok:raise SystemExit(f'Balance HTTP {r.status_code}')
        return float(r.json()['credit'])
    spec=importlib.util.spec_from_file_location('upstream_scorer',ROOT/'benchmark-runs/visual-review-probe-2026-10-02/upstream_evaluation.py')
    scorer=importlib.util.module_from_spec(spec);spec.loader.exec_module(scorer)
    gt=ground_truth_by_image(SOURCE/'GT4.json')
    if a.phase=='screen':
        configs={f'{model}__{design}':{'model':model,'design':design}
                 for model in MODELS for design in ['direct','topology']}
        configs.update({f'{model}__template':{'model':model,'design':'template'} for model in MODELS[:2]})
        configs['gemini-3.7-flash__staged']={'model':MODELS[0],'design':'staged'}
        images=SCREEN
    else:
        screen=json.loads((OUT/'screen/summary.json').read_text())
        ranked=sorted(screen['scores'],key=lambda k:screen['scores'][k]['soft']['f1'],reverse=True)
        configs={k:screen['configs'][k] for k in ranked[:2]}
        images=json.loads((ROOT/'benchmark-runs/visual-review-probe-2026-10-02/images.json').read_text())
    output=OUT/a.phase;output.mkdir(parents=True,exist_ok=True)
    manifest={'configs':configs,'images':images,'source_sha256':hashlib.sha256((ROOT/'accuracy_pipeline.py').read_bytes()).hexdigest(),
        'prompts':{'direct':PROMPT,'topology':TOPOLOGY_PROMPT,'template':TEMPLATE_PROMPT,'inventory':INVENTORY_PROMPT},
        'image_sha256':{n:hashlib.sha256((SOURCE/n).read_bytes()).hexdigest() for n in images},
        'ground_truth_in_payload':False,'attempts':1,'workers':4,'max_spend_hkd':a.max_spend_hkd,
        'upstream_scorer_commit':'6fea3e1f1fcb54803471522b3327c6ef15a88063',
        'design_note':'direct uses full figure; other routes add overlapping crops. This compares model/prompt/design bundles, not isolated causal effects.'}
    mp=output/'manifest.json'
    if mp.exists() and json.loads(mp.read_text())!=manifest:raise SystemExit('Resume manifest mismatch')
    atomic_json(mp,manifest)
    data={}
    for label,config in configs.items():
        path=output/label.replace('/','__')/'aggregate.json'
        data[label]=json.loads(path.read_text()) if path.exists() else {'config':config,'images':images,'runs':[],'status':'running'}
    jobs=[]
    labels=list(configs)
    for i,n in enumerate(images):
        for label in labels[i%len(labels):]+labels[:i%len(labels)]:
            if n not in {r['image'] for r in data[label]['runs']}:jobs.append((label,n))
    start=balance()
    def one(label,name):
        started=time.monotonic();r={'image':name,'exit_code':1}
        try:
            result,meta=extract_accuracy(SOURCE/name,key,**configs[label])
            r.update(exit_code=0,result={'results':[result],'meta':meta})
        except ExtractionError as e:r.update(error=str(e),meta=e.metadata)
        r['wall_seconds']=time.monotonic()-started
        return label,r
    with ThreadPoolExecutor(max_workers=4) as pool:
        for offset in range(0,len(jobs),4):
            if start-balance()>=a.max_spend_hkd or balance()<8:
                print('Credit checkpoint reached',flush=True);break
            for future in as_completed([pool.submit(one,*j) for j in jobs[offset:offset+4]]):
                label,run=future.result();data[label]['runs'].append(run)
                data[label]['runs'].sort(key=lambda r:images.index(r['image']))
                atomic_json(output/label.replace('/','__')/'aggregate.json',data[label])
                print(label,len(data[label]['runs']),'/',len(images),run.get('error','ok'),round(run['wall_seconds'],1),flush=True)
    scores={}
    for label,d in data.items():
        d['status']='completed' if len(d['runs'])==len(images) else 'partial'
        atomic_json(output/label.replace('/','__')/'aggregate.json',d)
        if d['status']!='completed':continue
        pred={r['image']:r.get('result',{}).get('results',[{}])[0] for r in d['runs']}
        s=scorer.score(pred,{n:{'reactions':gt[n]} for n in images})
        s['successful_images']=sum(r['exit_code']==0 for r in d['runs'])
        s['per_image']=scorer.per_image_scores(pred,{n:{'reactions':gt[n]} for n in images})
        s['total_seconds']=sum(r['wall_seconds'] for r in d['runs'])
        s['errors']=[r.get('error') for r in d['runs'] if r['exit_code']!=0]
        scores[label]=s
    atomic_json(output/'summary.json',{'scores':scores,'configs':configs,'images':images,
        'balance_before_hkd':start,'balance_after_hkd':balance(),'completed_configs':len(scores)})
    for label,s in sorted(scores.items(),key=lambda x:x[1]['soft']['f1'],reverse=True):
        print(label,'F1',round(s['soft']['f1'],4),'success',s['successful_images'],flush=True)


if __name__=='__main__':main()
