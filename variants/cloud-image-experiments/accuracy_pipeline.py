"""Experimental cloud accuracy routes; no dataset or ground truth dependencies."""
import base64
from io import BytesIO
import json
from pathlib import Path
import time
import requests
from PIL import Image
from rdkit import Chem
from efficient import BASE_URL, ExtractionError, PROMPT, parse_result, validate

TOPOLOGY_PROMPT = PROMPT + """
Use a structure-first transcription procedure. Identify the shared reactant and
product scaffolds, then read each row's substitutions independently. Trace each
ring atom in order; explicitly distinguish fusion bonds from exocyclic bonds,
adjacent heteroatoms, and the carbon attached to each substituent. Count every
unlabeled corner and terminal stroke as a carbon unless a printed atom overrides
it. A wedge specifies a bond direction, not an extra atom or a radical. Do not
write [CH] or [C] with unsatisfied valence unless a radical dot is visibly drawn.
For every row independently compare both reconstructed starting materials and
product against the generic scheme. Preserve the actual drawing over chemical
expectations. Close-ups overlap and must never create duplicate reactions.
"""

INVENTORY_PROMPT = """Read the reaction figure as a visual inventory, not an extraction answer.
Return JSON only: {"generic_scheme":{"left_structures":"literal atom/bond and
R-group description","product_scaffold":"ring-by-ring connectivity description"},
"rows":[{"reaction_id":"visible label","substituents":"literal positions,
abbreviations and identities","product_connectivity":"literal deviations from
the common core"}],"ambiguities":[]}. Inventory every labeled detailed product,
including 0% or trace yield. A row containing X=Br/Cl/F describes three products.
Read label mappings literally. Do not include generic template as a scope row.
No SMILES, reaction mechanism, or guesses. Distinguish printed text, unlabeled
skeletal carbons and bonds. Read only the image. Crops overlap.
"""

TEMPLATE_PROMPT = """Transcribe this substrate-scope reaction into a shared molecular
template plus a substitution table. First trace the complete shared reactant and
product molecular graphs, ring-by-ring. Count implicit carbon vertices and bond
orders literally. Never change ring connectivity to fit a familiar reaction.
Return JSON only:
{"templates":{"reactants":["valid SMILES containing mapped dummy atoms [*:1],
[*:2] at variable substituent attachment positions"],"products":["same format"]},
"rows":[{"reaction_id":"visible label","substitutions":{"1":"SMILES for
substituent with exactly one terminal dummy [*] attached to its connection atom",
"2":"same, or [H] when the variable is hydrogen"}}]}.
Use [*]c1ccccc1 for phenyl, [*]C for methyl, [*]OC for methoxy attached through
oxygen, [*]Cl for chlorine, [H] for hydrogen. Fixed groups such as Ts, Ph, Me
must be fully expanded in templates. Each variable has its own numeric map.
Use one row for every labeled product, including grouped X=Br/Cl/F rows and
trace/zero yield. No generic template row. Only structures LEFT of the reaction
arrow are reactants. No conditions. Templates must share variable numbering.
Never encode neutral carbon radicals unless the figure draws a radical dot.
If a single shared template cannot express the figure, return instead the
ordinary {"reactions":[{"reaction_id":"...","reactants":[{"smiles":"..."}],
"products":[{"smiles":"..."}],"conditions":[]}]} complete expanded schema.
"""


def context(path, crops=False):
    content = []
    with Image.open(path) as opened:
        im = opened.convert('RGB')
        w, h = im.size
        regions = [('Full figure', im)]
        if crops:
            regions += [(f'Overlapping close-up {i+1}', im.crop((0, int(h*a), w, int(h*b))))
                        for i, (a,b) in enumerate([(0,.45),(.25,.78),(.55,1)])]
        for label, region in regions:
            region.thumbnail((2400,2400), Image.Resampling.LANCZOS)
            buf = BytesIO(); region.save(buf, format='PNG')
            content.extend([{'type':'text','text':label}, {'type':'image_url','image_url': {
                'url':'data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode(), 'detail':'high'}}])
    return content


def request(path, key, model, prompt, *, crops=False, text='', max_tokens=32768, extra_context=None):
    payload = {'model':model, 'messages':[
        {'role':'system','content':prompt},
        {'role':'user','content':[{'type':'text','text':text or 'Read the image exactly.'}]+context(path,crops)+(extra_context or [])}]}
    if model.startswith('gpt-'):
        payload.update(max_completion_tokens=max_tokens, reasoning_effort='high',
                       response_format={'type':'json_object'})
    else:
        payload['max_tokens'] = max_tokens
        if model.startswith('qwen/'):
            payload['reasoning'] = {'effort':'high'}
    started = time.monotonic()
    meta = {'requested_model':model, 'request_count':1}
    try:
        r = requests.post(BASE_URL+'/chat/completions',headers={'api-key':key},json=payload,timeout=360)
        meta['wall_seconds'] = time.monotonic()-started
        if not r.ok:
            raise ExtractionError(f'http_{r.status_code}', meta)
        body = r.json(); choice=body.get('choices',[{}])[0]
        meta.update(returned_model=body.get('model'),usage=body.get('usage',{}),finish_reason=choice.get('finish_reason'))
        if choice.get('finish_reason') in ('length','content_filter'):
            raise ExtractionError('truncated_or_filtered',meta)
        answer = choice.get('message',{}).get('content')
        meta['response_text'] = answer
        if not isinstance(answer,str) or not answer.strip():
            raise ExtractionError('empty_response',meta)
        import re
        answer=re.sub(r'^```(?:json)?\s*|\s*```$','',answer.strip(),flags=re.I)
        return json.loads(answer),meta
    except requests.RequestException:
        meta['wall_seconds']=time.monotonic()-started
        raise ExtractionError('transport_error',meta) from None
    except (ValueError,KeyError,IndexError):
        raise ExtractionError('invalid_response_json',meta) from None


def substitute(template, substitutions):
    mol=Chem.MolFromSmiles(template)
    if mol is None:
        raise ExtractionError('invalid_template')
    maps=[a.GetAtomMapNum() for a in mol.GetAtoms() if a.GetAtomicNum()==0]
    if any(m<1 for m in maps):
        raise ExtractionError('unmapped_template_dummy')
    for map_id in maps:
        dummy=next(a for a in mol.GetAtoms() if a.GetAtomicNum()==0 and a.GetAtomMapNum()==map_id)
        if dummy.GetDegree()!=1:
            raise ExtractionError('nonterminal_template_dummy')
        idx=dummy.GetIdx(); neighbor=dummy.GetNeighbors()[0].GetIdx()
        smi=substitutions.get(str(map_id))
        if smi=='[H]':
            edit=Chem.RWMol(mol);edit.RemoveAtom(idx);mol=edit.GetMol();Chem.SanitizeMol(mol)
            continue
        fragment=Chem.MolFromSmiles(smi) if isinstance(smi,str) else None
        if fragment is None:
            raise ExtractionError('invalid_substituent')
        anchors=[a for a in fragment.GetAtoms() if a.GetAtomicNum()==0]
        if len(anchors)!=1 or anchors[0].GetDegree()!=1:
            raise ExtractionError('invalid_substituent_anchor')
        anchor=anchors[0];offset=mol.GetNumAtoms()
        root=anchor.GetNeighbors()[0].GetIdx()+offset
        bond=mol.GetBondBetweenAtoms(idx,neighbor).GetBondType()
        edit=Chem.RWMol(Chem.CombineMols(mol,fragment))
        edit.AddBond(neighbor,root,bond)
        for remove in sorted([idx,anchor.GetIdx()+offset],reverse=True):edit.RemoveAtom(remove)
        mol=edit.GetMol();Chem.SanitizeMol(mol)
    if any(a.GetAtomicNum()==0 for a in mol.GetAtoms()):
        raise ExtractionError('unresolved_template')
    for atom in mol.GetAtoms():atom.SetAtomMapNum(0)
    return Chem.MolToSmiles(mol)


def compile_templates(data):
    if 'reactions' in data:
        return parse_result(json.dumps(data))
    templates=data.get('templates',{});rows=data.get('rows')
    if not isinstance(rows,list) or not rows:
        raise ExtractionError('missing_template_rows')
    reactions=[]
    for row in rows:
        rx={'reaction_id':row['reaction_id'],'conditions':[]}
        for side in ('reactants','products'):
            rx[side]=[{'smiles':substitute(t,row['substitutions'])} for t in templates.get(side,[])]
        reactions.append(rx)
    return parse_result(json.dumps({'reactions':reactions}))


def extract_accuracy(path, key, model, design):
    calls=[]
    try:
        if design=='staged':
            inventory,meta=request(path,key,model,INVENTORY_PROMPT,crops=True,max_tokens=16000)
            calls.append(meta)
            result,meta=request(path,key,model,TOPOLOGY_PROMPT,crops=True,
                                text='Image-derived inventory (verify it independently):\n'+json.dumps(inventory))
        else:
            prompt={'direct':PROMPT,'topology':TOPOLOGY_PROMPT,'template':TEMPLATE_PROMPT}[design]
            result,meta=request(path,key,model,prompt,crops=design!='direct')
        calls.append(meta)
        result=compile_templates(result) if design=='template' else parse_result(json.dumps(result))
        return result,{'calls':calls,'validation':validate(result),
                       'wall_seconds':sum(c['wall_seconds'] for c in calls)}
    except ExtractionError as e:
        if e.metadata and (not calls or calls[-1] is not e.metadata):calls.append(e.metadata)
        e.metadata={'calls':calls,'wall_seconds':sum(c.get('wall_seconds',0) for c in calls)}
        raise
    except Exception as e:
        raise ExtractionError(type(e).__name__,{'calls':calls,'wall_seconds':sum(c.get('wall_seconds',0) for c in calls)}) from None
