"""Cloud transcription that preserves genuinely underdetermined Markush groups."""
import json
from accuracy_pipeline import request
from efficient import parse_result, validate

FAITHFUL_PROMPT = """Transcribe every detailed reaction represented by this figure.
Use only information in the supplied image. Return JSON only with
{"reactions":[{"reaction_id":"visible product label","reactants":[{"smiles":"..."}],
"products":[{"smiles":"..."}],"conditions":[]}]}. No generic template row.

First trace shared molecular cores atom by atom, including ring fusion, carbon
corners, terminal carbons, heteroatoms and exact bond orders. Then independently
read each product's substitution positions and reconstruct its starting materials
from the generic scheme. Read table labels, grouped substituents and abbreviations
literally. Reactants are only the structures LEFT of the arrow; omit above/below
arrow reagents. Include trace/zero yield and N.D. rows if a product is drawn.

Do not confuse a wedge for a radical. A neutral carbon has ordinary implicit
hydrogens unless the drawing explicitly shows a charge or radical dot. Keep
stereochemistry where legible. Return syntactically valid expanded SMILES for
all fully determined structures. Expand fixed abbreviations such as Ph, Ts and Me.

CRITICAL SOURCE FIDELITY: an R group is only resolved if the image actually
determines it. A variable in a starting material can disappear in the product;
the product then does not determine that original substituent. Never silently
replace such a variable with hydrogen, methyl, or any chemically plausible guess.
Preserve an undetermined Rn as an isotopically labeled dummy [n*] at its exact
attachment position; use [*] for an unnumbered unknown variable. This is explicit
uncertainty, not a claim of a complete molecule. Numbered scope rows must be kept.

The close-ups overlap. Each visible product label appears once. Preserve different
ring skeletons in exceptional rows; never force them into the majority template.
Compare each reactant and product to the actual lines in the image before returning.
"""


def extract_faithful(path,key,model,design='faithful'):
    data,meta=request(path,key,model,FAITHFUL_PROMPT,crops=True,max_tokens=30000)
    result=parse_result(json.dumps(data))
    return result,{'calls':[meta],'wall_seconds':meta['wall_seconds'],'validation':validate(result)}
