"""Score fixed Table 1 rows from exported reactions only."""
from collections import defaultdict
from decimal import Decimal
import json
from pathlib import Path
import re
import unicodedata

root = Path(__file__).resolve().parent
gold = json.loads((root/'gold.json').read_text())
tasks = json.loads((root/'tasks.json').read_text())
aliases = {
    'yield': 'yield', 'yieldpercent': 'yield', 'yieldpercentage': 'yield',
    'isolatedyield': 'yield', 'ee': 'ee', 'eepercent': 'ee', 'enantiomericexcess': 'ee',
    'er': 'er', 'enantiomericratio': 'er',
}
skip = {'field_evidence','evidence','notes','confidence','recognized_candidates',
        'rejected_graph_candidates','raw','checkpoint','recognized_graphs'}

def normalized_key(key):
    return aliases.get(re.sub('[^a-z]','',str(key).lower()))

def code(value,field):
    if not isinstance(value,(str,int,float)) or isinstance(value,bool):
        return None
    text = unicodedata.normalize('NFKC',str(value)).lower().replace('−','-').strip()
    outcomes = {'nd':'ND','not determined':'ND','n.d.':'ND','nr':'NR','no reaction':'NR','n.r.':'NR',
                'na':'NA','n/a':'NA','not analysed':'NA','not analyzed':'NA'}
    if text in outcomes:
        return outcomes[text]
    if field == 'er':
        match = re.fullmatch(r'(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)',text)
        return ':'.join(str(Decimal(item).normalize()) for item in match.groups()) if match else None
    match = re.fullmatch(r'([<>≤≥]?)[ ]*([+-]?\d+(?:\.\d*)?)\s*%?',text)
    if match:
        return match[1] + format(Decimal(match[2]).normalize(),'f')
    return None

def outcomes(row):
    values = defaultdict(set)
    def add(field,value):
        canon = code(value,field)
        if canon is not None: values[field].add(canon)

    def walk(obj):
        if isinstance(obj,dict):
            role = normalized_key(obj.get('role') or obj.get('name') or obj.get('outcome_label') or '')
            if role:
                add(role,obj.get('value',obj.get('text')))
            for key,value in obj.items():
                if key in skip: continue
                name = normalized_key(key)
                if name: add(name,value)
                if isinstance(value,(dict,list)): walk(value)
        elif isinstance(obj,list):
            for child in obj: walk(child)
    walk(row)
    return {key:sorted(val) for key,val in values.items()}

def records(obj):
    if isinstance(obj,str):
        try: obj = json.loads(obj)
        except ValueError: return
    if isinstance(obj,dict):
        if isinstance(obj.get('products'),list): yield obj
        else:
            for child in obj.values(): yield from records(child)
    elif isinstance(obj,list):
        for child in obj: yield from records(child)

def explicit(row):
    entry = str(row.get('entry_label','')).strip().lower()
    if re.fullmatch(r'table\s*1\s*[,;:]?\s*entry\s*\d+[a-z]?',entry):
        return int(re.search(r'entry\s*(\d+)',entry)[1])
    if row.get('source_reference') and not re.fullmatch(r'table\s*1',str(row['source_reference']).strip().lower()):
        return None
    match = re.fullmatch(r'(?:entry\s*)?(\d+)[a-z]?',entry)
    return int(match[1]) if match else None

def link(row,logs):
    labelled = explicit(row)
    if labelled is not None: return labelled
    rid = str(row.get('reaction_id',''))
    match = re.fullmatch(r'(\d+)_1',rid)
    if not match: return None
    occurrences = [(log.get('name',''),rxn) for log in logs for rxn in records(log.get('result'))
                   if str(rxn.get('reaction_id','')) == rid]
    if len(occurrences)==1 and 'table' in occurrences[0][0].lower(): return int(match[1])
    return None

def score(task):
    case = gold[task['case']]
    field = 'er' if 'er' in case else 'ee'
    task_dir = root / 'results' / task['id']
    final_file = task_dir/'final.json'
    art_file = task_dir/'artifacts.json'
    status_file = task_dir/'status.json'
    summary = {
        'task':task, 'rows_expected':len(case['yield']), 'linked_rows':0,
        'correct_yield_values':0, 'correct_selectivity_values':0, 'outcome_pairs_correct':0,
        'unlinked_predictions':0, 'ambiguous_entries':0, 'inventory_only_rows':0, 'rows':[],
        'status':json.loads(status_file.read_text()) if status_file.exists() else None,
    }
    final = json.loads(final_file.read_text()) if final_file.exists() else {}
    art = json.loads(art_file.read_text()) if art_file.exists() else {}
    by_entry = defaultdict(list)
    for row in (final.get('reactions') or []):
        if not isinstance(row,dict):
            continue
        # Inventory-only placeholders represent a row being queued for review.
        if row.get('disposition') == 'awaiting_review' and not outcomes(row):
            summary['inventory_only_rows'] += 1
            continue
        label = link(row,art.get('execution_logs') or [])
        if label is None or not 1 <= label <= summary['rows_expected']:
            summary['unlinked_predictions'] += 1
        else:
            by_entry[label].append(row)
    for entry,(expected_yield,expected_selectivity) in enumerate(zip(case['yield'],case[field]),1):
        rows = by_entry[entry]
        actual = outcomes(rows[0]) if len(rows)==1 else {}
        yield_correct = actual.get('yield') == [code(expected_yield,'yield')]
        selectivity_correct = actual.get(field) == [code(expected_selectivity,field)]
        summary['linked_rows'] += len(rows)==1
        summary['ambiguous_entries'] += len(rows)>1
        summary['correct_yield_values'] += yield_correct
        summary['correct_selectivity_values'] += selectivity_correct
        summary['outcome_pairs_correct'] += yield_correct and selectivity_correct
        summary['rows'].append({'entry':entry,'exported_records':len(rows),
                                'actual':actual,'expected':{'yield':expected_yield,field:expected_selectivity}})
    return summary

if __name__ == '__main__':
    results = [score(task) for task in tasks]
    (root/'scored.json').write_text(json.dumps(results,indent=2)+'\n')
    for result in results:
        print(result['task']['id'],*(result[k] for k in ('linked_rows','rows_expected','correct_yield_values',
                                                        'correct_selectivity_values','outcome_pairs_correct')))
