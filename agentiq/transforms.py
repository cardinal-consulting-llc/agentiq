"""Reviewable, source-preserving transformation bundles and deterministic workflows."""
from pathlib import Path
import datetime
import difflib
import json
import math
import re
from .core import safe_output,read_safe,digest,NAME,SECRET
from .architecture import architecture,blocks

from .deterministic import sum_numbers, validate_json, normalize_date
FUNCTION_SOURCE=Path(__file__).with_name("deterministic.py").read_text(encoding="utf-8")
OPS={"sum_numbers":sum_numbers,"validate_json":validate_json,"normalize_date":normalize_date}
CONTRACTS={"sum_numbers":"list of finite numbers -> sum; reject bool/non-numeric",
 "validate_json":"JSON string -> boolean syntax validity (not schema validation)",
 "normalize_date":"YYYY-MM-DD string -> validated YYYY-MM-DD string"}

def write_json(path,value):
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False),encoding="utf-8")

def bundle(root,identifier,output,*,name=None,description=None,canonical=None,threshold=.62):
    root=Path(root).resolve(); r=architecture(root,threshold)
    rec=next((x for x in r["recommendations"] if x["id"]==identifier),None)
    if not rec: raise ValueError("Unknown candidate; run analyze first with the same threshold")
    replacements=defaultdict_list(); generated={}; scope=[]
    if rec["kind"] in {"skill","semantic-skill"}:
        if not name or not NAME.fullmatch(name) or len(name)>64: raise ValueError("Valid --name required")
        if not description or not description.strip() or len(description)>1024 or "\n" in description or SECRET.search(description): raise ValueError("Safe single-line activation description required")
        if rec["kind"]=="skill":
            group=next(g for g in r["duplicates"] if g["id"]==identifier)
            occurrences=[o for o in group["occurrences"] if o["kind"]=="agent"]
            selected=occurrences[0]
        else:
            g=next(g for g in r["semantic_candidates"] if g["id"]==identifier)
            occurrences=[g["a"],g["b"]]
            if canonical not in {"a","b"}: raise ValueError("Semantic candidate requires explicit --canonical a or b after human review")
            selected=g[canonical]
        if any(o["start_line"] is None or not o["path"].endswith(".md") for o in occurrences):
            raise ValueError("Automatic patching is limited to Markdown agent sections")
        canonical_text=read_safe(root/selected["path"])
        source=next((b["body"] for b in blocks(canonical_text) if b["start_line"]==selected["start_line"]),None)
        if not source: raise ValueError("Source section unavailable")
        generated["skills/"+name+"/SKILL.md"]="---\nname: "+name+"\ndescription: "+json.dumps(description)+"\n---\n\n# "+name.replace("-"," ").title()+"\n\n"+source+"\n"
        for o in occurrences:
            replacements[o["path"]].append((o["start_line"],o["end_line"],"\nLoad and follow the "+name+" skill when this section applies. If unavailable, stop and report the missing capability.\n\n"))
        scope=["Confirm target harness skill discovery and activation.","Compare canonical content against all source sections; preserve unique requirements and security constraints."]
    elif rec["kind"]=="function":
        op=rec["operation"]; p=rec["path"]
        if not p.endswith(".md"): raise ValueError("Function patch targets Markdown agent definitions only")
        text=read_safe(root/p); line=text.splitlines()[rec["line"]-1].strip()
        # Do not rewrite a complex statement or discard qualifiers.
        patterns={"sum_numbers":r"(?:ask|use)\s+(?:the\s+)?(?:llm|model|ai)\s+to\s+calculate totals from (?:the )?input list\.?","validate_json":r"(?:ask|use)\s+(?:the\s+)?(?:llm|model|ai)\s+to\s+validate json syntax\.?","normalize_date":r"(?:ask|use)\s+(?:the\s+)?(?:llm|model|ai)\s+to\s+format iso dates\.?"}
        if not re.fullmatch(patterns[op],line,re.I): raise ValueError("Complex or qualified instruction requires manual contract mapping")
        generated["functions/deterministic.py"]=FUNCTION_SOURCE
        replacements[p].append((rec["line"]-1,rec["line"],"Call the registered deterministic "+op+" function using its documented contract. If unavailable, stop and report the missing function.\n"))
        scope=["Register and authorize the deterministic function in the target harness.","Verify the input/output contract: "+CONTRACTS[op]]
    else: raise ValueError("Unsupported candidate type")
    # Build patches and exact candidate files without modifying source.
    originals={}; candidates={}; patch=[]
    for rel,edits in sorted(replacements.items()):
        text=read_safe(root/rel)
        if text is None: raise ValueError("Source became unavailable")
        previous=next(a["sha256"] for a in r["artifacts"] if a["path"]==rel)
        if digest(text)!=previous: raise ValueError("Source changed since analysis")
        lines=text.splitlines(keepends=True); last=len(lines)
        for start,end,new in sorted(edits,reverse=True):
            if not 0<=start<end<=last: raise ValueError("Overlapping/invalid edit spans")
            lines[start:end]=[new]; last=start
        new="".join(lines); originals[rel]=previous; candidates[rel]=new
        patch.extend(difflib.unified_diff(text.splitlines(keepends=True),new.splitlines(keepends=True),fromfile="a/"+rel,tofile="b/"+rel))
    out=safe_output(root,output)
    for rel,text in {**generated,**candidates}.items():
        f=out/"candidate"/rel; f.parent.mkdir(parents=True,exist_ok=True); f.write_text(text,encoding="utf-8")
    (out/"candidate.patch").write_text("".join(patch),encoding="utf-8")
    manifest={"status":"DRAFT_REQUIRES_REVIEW","candidate_id":identifier,"kind":rec["kind"],"original_sha256":originals,
       "changed_files":sorted(candidates),"generated_files":sorted(generated),"candidate_sha256":{k:digest(v) for k,v in {**generated,**candidates}.items()},
       "review_steps":scope+["Run held-out baseline/candidate evaluations and inspect permissions before applying.","Human approval required; source not modified."]}
    write_json(out/"manifest.json",manifest)
    return manifest

def defaultdict_list():
    from collections import defaultdict
    return defaultdict(list)

def validate_workflow(spec):
    if not isinstance(spec,dict) or not isinstance(spec.get("steps"),list) or not 1<=len(spec["steps"])<=50: raise ValueError("Workflow requires 1–50 steps")
    available={"input"}; normal=[]
    for step in spec["steps"]:
        if not isinstance(step,dict): raise ValueError("Invalid step")
        sid=step.get("id"); op=step.get("operation"); source=step.get("from")
        if not isinstance(sid,str) or not NAME.fullmatch(sid) or sid in available: raise ValueError("Step ID must be unique and valid")
        if op not in OPS or source not in available: raise ValueError("Only allowlisted operations and earlier step references are supported")
        normal.append({"id":sid,"operation":op,"from":source}); available.add(sid)
    final=spec.get("output",normal[-1]["id"])
    if final not in available: raise ValueError("Unknown workflow output")
    return {"steps":normal,"output":final}

def execute_workflow(spec,value):
    spec=validate_workflow(spec); state={"input":value}; trace=[]
    for step in spec["steps"]:
        state[step["id"]]=OPS[step["operation"]](state[step["from"]])
        trace.append({"step":step["id"],"operation":step["operation"]})
    return {"output":state[spec["output"]],"trace":trace}

def compile_workflow(spec,output):
    spec=validate_workflow(spec)
    out=Path(output).resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())): raise ValueError("Output must be new or empty")
    out.mkdir(parents=True,exist_ok=True)
    write_json(out/"workflow.json",spec)
    (out/"deterministic.py").write_text(FUNCTION_SOURCE,encoding="utf-8")
    (out/"run.py").write_text("""import json,sys
from pathlib import Path
from deterministic import sum_numbers,validate_json,normalize_date
OPS={"sum_numbers":sum_numbers,"validate_json":validate_json,"normalize_date":normalize_date}
spec=json.loads(Path(__file__).with_name("workflow.json").read_text())
state={"input":json.load(sys.stdin)}
for step in spec["steps"]:
    state[step["id"]]=OPS[step["operation"]](state[step["from"]])
print(json.dumps({"output":state[spec["output"]]},allow_nan=False))
""",encoding="utf-8")
    return spec
