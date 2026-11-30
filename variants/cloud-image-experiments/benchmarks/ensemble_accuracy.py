"""Two independent cloud transcriptions; image adjudication only on disagreement."""
from concurrent.futures import ThreadPoolExecutor,as_completed
import argparse
import base64
import copy
from io import BytesIO
import importlib.util
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from dotenv import dotenv_values
from rdkit import Chem
from rdkit.Chem import Draw
from accuracy_pipeline import request
from faithful_accuracy import FAITHFUL_PROMPT
from reaction_identity import restore_review_ids
from efficient import atomic_json,ExtractionError,parse_result,validate
from search_accuracy import OUT,SOURCE

ADJUDICATION_PROMPT = FAITHFUL_PROMPT + """
Two independent image transcriptions follow. They may disagree. Do not vote or
pick by model reputation. Verify disputed molecular connectivity directly against
the full image and close-ups. Trace every atom around fused rings; inspect which
ring atom bonds to each O/N/substituent. Check that reactant substitutions match
the product label. Keep a structure when both independent candidates agree and
the drawing does not contradict them. Otherwise choose the image-supported graph
or correct both. Preserve candidate A row identities and number. Do not invent
radicals to satisfy a reference; only the source image is available.
You also receive 2D drawings rendered deterministically from disputed candidate
SMILES. These drawings visualize hypotheses, NOT additional source evidence.
Compare their atom connectivity to the original source. Their layout/orientation
can differ; judge graph edges, not pixel placement. For exceptional fused rings,
trace the exact position of double bonds and ring junctions independently.
"""


def rendered_disagreements(a,b,up):
    def row_map(r):return {str(x.get('reaction_id','')):x for x in r['reactions']}
    aa=row_map(a);bb=row_map(b);mols=[];labels=[]
    for label in aa:
        if label in bb and up.soft_signature(aa[label])==up.soft_signature(bb[label]):continue
        for arm,rows in [('A',aa),('B',bb)]:
            for side in ['reactants','products']:
                for item in rows.get(label,{}).get(side,[]):
                    mol=Chem.MolFromSmiles(item['smiles'])
                    if mol is not None:
                        mols.append(mol);labels.append(f'{arm} {label} {side}')
    content=[]
    for offset in range(0,len(mols),12):
        panel=Draw.MolsToGridImage(mols[offset:offset+12],molsPerRow=3,subImgSize=(360,250),legends=labels[offset:offset+12])
        buf=BytesIO();panel.save(buf,format='PNG')
        content += [{'type':'text','text':'Candidate hypotheses rendered from SMILES (not source), panel '+str(offset//12+1)},
                    {'type':'image_url','image_url':{'url':'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode(),'detail':'high'}}]
    return content


def main():
    p=argparse.ArgumentParser();p.add_argument('--env-file',type=Path,required=True);a=p.parse_args()
    e=dotenv_values(a.env_file);key=e.get('NEW_API_KEY') or e.get('API_KEY')
    if not key:raise SystemExit('No key configured')
    spec=importlib.util.spec_from_file_location('up',ROOT/'benchmark-runs/visual-review-probe-2026-10-02/upstream_evaluation.py')
    up=importlib.util.module_from_spec(spec);spec.loader.exec_module(up)
    arms={}
    for model in ['gemini-3.7-flash','gpt-5.6-sol']:
        d=json.loads((OUT/'faithful-validate'/model/'aggregate.json').read_text())
        assert d['status']=='completed'
        arms[model]={r['image']:r for r in d['runs']}
    images=json.loads((ROOT/'benchmark-runs/visual-review-probe-2026-10-02/images.json').read_text())
    out=OUT/'ensemble';out.mkdir(parents=True,exist_ok=True)
    data=json.loads((out/'aggregate.json').read_text()) if (out/'aggregate.json').exists() else {'images':images,'runs':[],'status':'running'}
    done={r['image'] for r in data['runs']}
    def one(name):
        aa=arms['gemini-3.7-flash'][name];bb=arms['gpt-5.6-sol'][name]
        # A failed arm can never become a vote or silently erase source rows.
        if aa['exit_code']!=0 or bb['exit_code']!=0:
            r=copy.deepcopy(aa if aa['exit_code']==0 else bb)
            r['ensemble']={'adjudicated':False,'reason':'source_arm_failed'}
            return r
        ar=aa['result']['results'][0];br=bb['result']['results'][0]
        def signatures(r):return sorted(repr((str(x.get('reaction_id','')),up.soft_signature(x))) for x in r['reactions'])
        if signatures(ar)==signatures(br):
            r=copy.deepcopy(aa);r['ensemble']={'adjudicated':False,'reason':'canonical_agreement'};return r
        r=copy.deepcopy(aa);meta={}
        try:
            reviewed,meta=request(SOURCE/name,key,'gpt-5.6-sol',ADJUDICATION_PROMPT,crops=True,max_tokens=30000,
                text='Candidate A:\n'+json.dumps(ar)+'\nCandidate B:\n'+json.dumps(br),
                extra_context=rendered_disagreements(ar,br,up))
            reviewed=parse_result(json.dumps(reviewed));before=validate(ar);after=validate(reviewed)
            if len(reviewed['reactions'])!=len(ar['reactions']):raise ExtractionError('row_count_changed')
            reviewed=restore_review_ids(ar,reviewed)
            if len(after['invalid_smiles'])>len(before['invalid_smiles']):raise ExtractionError('invalid_smiles_regression')
            if len(after['duplicate_rows'])>len(before['duplicate_rows']):raise ExtractionError('duplicate_regression')
            r['result']['results']=[reviewed];r['ensemble']={'adjudicated':True,'accepted':True,'meta':meta}
        except ExtractionError as error:
            r['ensemble']={'adjudicated':True,'accepted':False,'error':str(error),'meta':error.metadata or meta}
        r['wall_seconds']=aa['wall_seconds']+bb['wall_seconds']+r['ensemble']['meta'].get('wall_seconds',0)
        return r
    with ThreadPoolExecutor(max_workers=2) as pool:
        for f in as_completed([pool.submit(one,n) for n in images if n not in done]):
            r=f.result();data['runs'].append(r);atomic_json(out/'aggregate.json',data)
            print(r['image'],r['ensemble'].get('reason',r['ensemble'].get('accepted')),flush=True)
    data['status']='completed';atomic_json(out/'aggregate.json',data)


if __name__=='__main__':main()
