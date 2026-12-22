"""Offline semantic candidate discovery and evidence-backed architecture graph."""
from collections import Counter, defaultdict
from pathlib import Path
import ast
import json
import math
import re
from .core import scan, read_safe, digest, SECRET

STOP=set("a an and are as at be by for from has have in is it of on or that the their then this to each with your you every all".split())
# Deliberately transparent domain vocabulary, not a language model.
CONCEPTS={
 "verify":"validate","verification":"validate","confirm":"validate","check":"validate",
 "claims":"claim","assertion":"claim","assertions":"claim","sources":"source","evidence":"source",
 "uncertain":"uncertainty","unknown":"uncertainty","assumptions":"assumption",
 "record":"document","cite":"document","capture":"document","log":"document",
 "compute":"calculate","sum":"calculate","total":"calculate","totals":"calculate",
 "authorization":"permission","permissions":"permission","access":"permission",
 "tests":"test","testing":"test","scenarios":"scenario","requirements":"requirement",
 "respond":"response","reply":"response","answers":"response","report":"response",
 "invent":"fabricate","fabrication":"fabricate","hallucinate":"fabricate",
 "missing":"absent","unavailable":"absent","gaps":"absent",
 "ask":"request","requesting":"request","request":"request",
 "files":"file","documents":"file","documented":"document","sections":"section",
 "steps":"step","sequence":"workflow","process":"workflow","procedures":"workflow",
}
def terms(text):
    return [CONCEPTS.get(w,w) for w in re.findall(r"[a-z][a-z0-9-]{2,}",text.lower()) if w not in STOP]

def blocks(text):
    """Leaf-like markdown sections with original line spans, not code fences."""
    rs=[]; active=None; fence=None
    lines=text.splitlines()
    for i,line in enumerate(lines,1):
        s=line.strip()
        if s.startswith((chr(96)*3,"~~~")):
            mark=s[:3]
            fence=None if fence==mark else mark if fence is None else fence
        if fence: continue
        m=re.match(r"^#{1,6}\s+(.+)$",line)
        if m:
            if active: rs.append((*active,i-1))
            active=(m[1],i)
    if active: rs.append((*active,len(lines)))
    for heading,start,end in rs:
        body="\n".join(lines[start:end]).strip()
        if len(terms(body))>=8 and not SECRET.search(body):
            yield {"heading":heading,"start_line":start,"end_line":end,"body":body}

def cosine(a,b,idf):
    x={k:v*idf[k] for k,v in a.items()}; y={k:v*idf[k] for k,v in b.items()}
    norm=math.sqrt(sum(v*v for v in x.values())*sum(v*v for v in y.values()))
    return sum(v*y.get(k,0) for k,v in x.items())/norm if norm else 0

def semantic_pairs(units,threshold=.62,limit=600):
    if not .2<=threshold<=1: raise ValueError("Similarity threshold must be between 0.2 and 1")
    units=units[:limit]
    cs=[Counter(terms(u["body"])) for u in units]
    df=Counter(k for c in cs for k in c)
    idf={k:1+math.log((1+len(cs))/(1+v)) for k,v in df.items()}
    pairs=[]
    for i,a in enumerate(units):
        for j in range(i+1,len(units)):
            b=units[j]
            if a["path"]==b["path"] or a["kind"]!="agent" or b["kind"]!="agent": continue
            overlap=set(cs[i])&set(cs[j])
            if len(overlap)<4: continue
            score=cosine(cs[i],cs[j],idf)
            exact=" ".join(a["body"].split())==" ".join(b["body"].split())
            if score<threshold or exact: continue
            def loc(x): return {k:v for k,v in x.items() if k!="body"}
            aid=digest(a["path"]+":"+str(a["start_line"])+":"+b["path"]+":"+str(b["start_line"]))[:16]
            pairs.append({"id":aid,"similarity":round(score,3),"a":loc(a),"b":loc(b),
                          "shared_concepts":sorted(overlap)[:16],"status":"review_required",
                          "warning":"Related wording is not proof of equivalent behavior; check negation, scope and access rules."})
    return sorted(pairs,key=lambda x:(-x["similarity"],x["id"]))

def architecture(root,threshold=.62):
    root=Path(root).resolve(); r=scan(root)
    nodes=[]; edges=[]; units=[]; refs=[]; permissions=[]; recommendations=[]
    names=defaultdict(list)
    for a in r["artifacts"]:
        p=a["path"]; text=read_safe(root/p)
        if text is None: continue
        kind=a["kind"]
        name=Path(p).parent.name if kind=="skill" else Path(p).stem
        config={}
        if p.endswith(".json"):
            try:
                val=json.loads(text)
                if isinstance(val,dict): config=val
            except (ValueError,RecursionError): pass
        if isinstance(config.get("name"),str): name=config["name"]
        fm=re.search(r"(?m)^name:\s*([a-zA-Z0-9_-]+)\s*$",text[:1000]) if text.startswith("---") else None
        if fm: name=fm[1]
        node={"id":p,"name":name,"kind":kind,"platform":a["platform"],"sha256":a["sha256"]}
        nodes.append(node); names[name.lower()].append(p)
        if kind in {"agent","skill","instructions"} and p.endswith(".md"):
            units.extend({**b,"path":p,"kind":kind} for b in blocks(text))
        if kind=="agent" and config:
            for field,relation in (("skills","uses-skill"),("tools","declares-tool"),("allowedTools","allows-tool"),("allowed_tools","allows-tool"),("agents","delegates-to"),("resources","references-resource"),("mcpServers","references-mcp")):
                vals=config.get(field,[])
                if isinstance(vals,dict): vals=list(vals)
                if isinstance(vals,list):
                    for v in vals:
                        if isinstance(v,str) and len(v)<200 and not SECRET.search(v):
                            refs.append((p,v,relation,field))
                            if relation in {"declares-tool","allows-tool"}: permissions.append({"agent":p,"tool":v,"source":field})
            # Do not publish raw inline prompts.
            if isinstance(config.get("prompt"),str) and len(terms(config["prompt"]))>=8 and not SECRET.search(config["prompt"]):
                units.append({"path":p,"kind":kind,"heading":"JSON prompt","start_line":None,"end_line":None,"body":config["prompt"]})
        if kind=="agent" and p.endswith(".md"):
            # Explicit skill references only. Markdown frontmatter tool fields are hints.
            for m in re.finditer(r"(?im)\b(?:load|use|follow)\s+(?:and follow\s+)?(?:the\s+)?([a-z0-9]+(?:-[a-z0-9]+)+)\s+skill\b",text):
                refs.append((p,m[1],"uses-skill","instruction line "+str(text.count("\n",0,m.start())+1)))
        if kind=="mcp-config" and isinstance(config.get("mcpServers"),dict):
            for n in config["mcpServers"]:
                if isinstance(n,str) and len(n)<200:
                    nid=p+"::mcp:"+n
                    nodes.append({"id":nid,"name":n,"kind":"mcp-server","platform":a["platform"]})
                    names[n.lower()].append(nid); edges.append({"source":p,"target":nid,"relation":"defines-mcp","evidence":"mcpServers"})
        if kind=="source" and p.endswith(".py"):
            try: tree=ast.parse(text)
            except (SyntaxError,ValueError,RecursionError): continue
            for f in tree.body:
                if isinstance(f,(ast.FunctionDef,ast.AsyncFunctionDef)):
                    nid=p+"::"+f.name
                    nodes.append({"id":nid,"name":f.name,"kind":"function","platform":a["platform"]})
                    names[f.name.lower()].append(nid)
                    edges.append({"source":p,"target":nid,"relation":"defines-function","evidence":"line "+str(f.lineno)})
        if kind=="agent":
            for m in re.finditer(r"(?im)(?:ask|use)\s+(?:the\s+)?(?:llm|model|ai)\s+to\s+(calculate totals from (?:the )?input list|validate json syntax|format iso dates)",text):
                op={"calculate":"sum_numbers","validate":"validate_json","format":"normalize_date"}[m[1].split()[0].lower()]
                recommendations.append({"id":digest(p+op+str(m.start()))[:16],"kind":"function","operation":op,"path":p,"line":text.count("\n",0,m.start())+1,"status":"draft","reason":"Explicit narrow deterministic task; replace only after input/output contract validation."})
    node_ids={n["id"] for n in nodes}
    for p,v,relation,ev in refs:
        targets=[v] if v in node_ids else names.get(v.lower(),[])
        if len(targets)==1: target=targets[0]; resolution="resolved"
        else:
            target="external:"+relation+":"+v
            if target not in node_ids:
                nodes.append({"id":target,"kind":"unresolved-reference","name":v,"platform":"Unknown"}); node_ids.add(target)
            resolution="ambiguous" if targets else "unresolved"
        edges.append({"source":p,"target":target,"relation":relation,"evidence":ev,"resolution":resolution})
    for g in r["duplicates"]:
        if g["extractable"]:
            recommendations.append({"id":g["id"],"kind":"skill","status":"draft","reason":"Exact repeated instruction sections","paths":sorted({o["path"] for o in g["occurrences"]})})
    pairs=semantic_pairs(units,threshold)
    for g in pairs:
        recommendations.append({"id":g["id"],"kind":"semantic-skill","status":"review-required","reason":"Concept similarity, not verified equivalence","paths":[g["a"]["path"],g["b"]["path"]]})
    r.update({"architecture":{"nodes":nodes,"edges":edges,"declared_permissions":permissions},"semantic_candidates":pairs,"recommendations":recommendations,"semantic_units_capped":len(units)>600})
    r["summary"].update({"graph_nodes":len(nodes),"graph_edges":len(edges),"semantic_candidates":len(pairs),"refactor_candidates":len(recommendations)})
    r["limitations"]+=["Concept-weighted lexical similarity is a heuristic, not a trained embedding or an LLM. Only the first 600 eligible blocks are compared.","Graph edges represent explicit supported declarations, not complete call graphs or effective authorization."]
    return r
