"""Read-only repository inventory and conservative skill extraction."""
from pathlib import Path
from collections import defaultdict
import hashlib
import difflib
import json
import os
import re

SKIP = {".git","node_modules",".venv","venv","__pycache__","dist","build",".agentiq",".pytest_cache"}
MAX_BYTES = 250_000
MAX_FILES = 5000
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
HEADER = re.compile(r"^#{1,6}\s+(.+?)\s*$")
SECRET = re.compile(r"(?i)(?:api[_-]?key|secret|password|access[_-]?token)[\x22\x27]?\s*[:=]\s*['\"]?[A-Za-z0-9_+/=-]{12,}")
RISK = [
 ("broad-tool-access", re.compile(r'(?im)(?:"(?:allowedTools|tools|allowed_tools)"\s*:\s*\[\s*"\*"|allowed-tools:\s*\*|dangerously-skip-permissions|--yolo\b)'), "Broad tool permission or approval bypass; inspect effective permissions."),
 ("shell-operation", re.compile(r"(?m)\b(?:subprocess\.(?:run|Popen)|os\.system)\s*\(|shell\s*=\s*True"), "Shell execution present; assess untrusted inputs and sandbox boundaries."),
 ("credential-like-value", SECRET, "Possible hard-coded credential. Review locally; matched value omitted."),
 ("llm-for-deterministic-task", re.compile(r"(?im)(?:ask (?:the )?(?:llm|model|ai) to|use (?:the )?(?:llm|model|ai) to)\s+(?:calculate|validate json|check permissions|format dates)"), "Consider a deterministic function or enforced policy; confirm requirements first."),
]

def classify(path):
    parts=path.lower().split("/")
    base=parts[-1]
    platform=next((n for d,n in ((".claude","Claude"),(".kiro","Kiro"),(".codex","Codex"),(".cursor","Cursor"),(".github","GitHub")) if d in parts),"Generic")
    if base=="skill.md": return "skill",platform
    if base in {"agents.md","claude.md","gemini.md",".cursorrules"} or "steering" in parts or base.endswith(".mdc"): return "instructions",platform
    if ("agents" in parts and base.endswith((".md",".json",".yaml",".yml"))) or base.endswith(".agent.md"): return "agent",platform
    if base in {"mcp.json",".mcp.json","mcp_config.json"} or ("mcp" in base and base.endswith(".json")): return "mcp-config",platform
    if base.endswith((".py",".js",".ts",".tsx")): return "source",platform
    if base.endswith((".md",".json",".yaml",".yml")) and any(x in base for x in ("agent","prompt","workflow","tool","skill","policy")): return "candidate-config",platform
    return None

def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def sections(text):
    lines=text.splitlines(keepends=True)
    heads=[]
    fence=None
    for idx,line in enumerate(lines):
        t=line.lstrip()
        if t.startswith((chr(96)*3,"~~~")):
            mark=t[:3]
            if fence is None: fence=mark
            elif fence==mark: fence=None
            continue
        if fence: continue
        m=HEADER.match(line.strip("\r\n"))
        if m: heads.append((idx,m.group(1)))
    for i,(start,title) in enumerate(heads):
        end=heads[i+1][0] if i+1<len(heads) else len(lines)
        body="".join(lines[start+1:end])
        normalized=re.sub(r"\s+"," ",body.strip())
        if len(normalized)>=100 and len(normalized.split())>=15 and not SECRET.search(body):
            yield {"heading":title,"start_line":start+1,"end_line":end,"body":body,"key":digest(normalized)}

def read_safe(path):
    try:
        if path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_BYTES: return None
        return path.read_bytes().decode("utf-8")
    except (UnicodeError,OSError): return None

def scan(root):
    root=Path(root).resolve()
    if not root.is_dir(): raise ValueError("Repository must be a directory")
    artifacts,findings,groups=[],[],defaultdict(list)
    files_seen=0
    truncated=False
    for directory,dirs,files in os.walk(root,followlinks=False):
        dirs[:]=sorted(d for d in dirs if d not in SKIP and not (Path(directory)/d).is_symlink())
        for name in sorted(files):
            if files_seen>=MAX_FILES:
                truncated=True
                break
            files_seen+=1
            path=Path(directory)/name
            rel=path.relative_to(root).as_posix()
            if name.startswith(".env") or name in {".npmrc",".pypirc"}: continue
            typ=classify(rel)
            if not typ: continue
            text=read_safe(path)
            if text is None: continue
            kind,platform=typ
            artifacts.append({"path":rel,"kind":kind,"platform":platform,"size_bytes":len(text.encode()),"sha256":digest(text),"estimated_tokens":(len(text)+3)//4})
            for rule,pattern,message in RISK:
                for m in list(pattern.finditer(text))[:5]:
                    findings.append({"rule":rule,"severity":"review","path":rel,"line":text.count("\n",0,m.start())+1,"message":message})
            if kind in {"agent","instructions","skill"} and path.suffix.lower()==".md":
                for s in sections(text):
                    groups[s["key"]].append({"path":rel,"kind":kind,"platform":platform,"heading":s["heading"],"start_line":s["start_line"],"end_line":s["end_line"],"chars":len(s["body"].strip())})
        if truncated: break
    duplicates=[]
    for key,entries in sorted(groups.items()):
        agents=[e for e in entries if e["kind"]=="agent"]
        if len({e["path"] for e in entries})<2: continue
        duplicates.append({"id":key[:16],"occurrences":entries,"extractable":len({e["path"] for e in agents})>=2,"duplicated_chars_estimate":min(e["chars"] for e in entries)*(len(entries)-1)})
    duplicates.sort(key=lambda g:(-g["duplicated_chars_estimate"],g["id"]))
    kinds=defaultdict(int)
    for a in artifacts: kinds[a["kind"]]+=1
    return {"schema_version":1,"root_name":root.name,"summary":{"files_inspected":files_seen,"scan_truncated":truncated,"artifacts":len(artifacts),"by_kind":dict(kinds),"duplicate_groups":len(duplicates),"review_findings":len(findings)},"artifacts":artifacts,"findings":findings,"duplicates":duplicates,
      "limitations":["Exact normalized-text duplicates only; no semantic equivalence claim.","Token estimate uses characters / 4, not a provider tokenizer.","Static heuristics can miss risks and report false positives. No execution or runtime validation.","Scan skips symlinks, ignored directories, selected secret files, non-UTF-8 files and files over 250 KB.","Reports include paths and section headings. Review before sharing externally."]}

def safe_output(root,output):
    root=Path(root).resolve()
    output=Path(output).resolve()
    if output==root or output in root.parents: raise ValueError("Choose a dedicated output directory, not the repository or an ancestor")
    if output.exists() and (not output.is_dir() or any(output.iterdir())): raise ValueError("Output directory must be new or empty")
    if root in output.parents and output.relative_to(root).parts[0]!=".agentiq": raise ValueError("Use an external output directory or a new directory under .agentiq/")
    output.mkdir(parents=True,exist_ok=True)
    return output

def plan(root,group_id,skill_name,description,output):
    if not NAME.fullmatch(skill_name) or len(skill_name)>64: raise ValueError("Skill name must be lowercase, hyphen-separated and <=64 chars")
    if not description.strip() or len(description)>1024 or "\n" in description or "\r" in description: raise ValueError("Provide a single-line skill activation description (1–1024 characters)")
    if SECRET.search(description): raise ValueError("Description appears to contain a credential")
    root=Path(root).resolve()
    result=scan(root)
    group=next((g for g in result["duplicates"] if g["id"]==group_id and g["extractable"]),None)
    if not group: raise ValueError("Select an extractable duplicate group from a current scan")
    selected=[e for e in group["occurrences"] if e["kind"]=="agent"]
    samples=[]
    for e in selected:
        txt=read_safe(root/e["path"])
        if txt is None: raise ValueError("Source file unavailable")
        s=next((s for s in sections(txt) if s["key"].startswith(group_id) and s["start_line"]==e["start_line"]),None)
        if not s: raise ValueError("Repository changed during analysis; rescan")
        samples.append(s["body"].strip())
    out=safe_output(root,output)
    folder=out/"skills"/skill_name
    folder.mkdir(parents=True)
    (folder/"SKILL.md").write_text("---\nname: "+skill_name+"\ndescription: "+json.dumps(description,ensure_ascii=False)+"\n---\n\n# "+skill_name.replace("-"," ").title()+"\n\n"+samples[0]+"\n")
    # Draft a patch only for Markdown definitions. No automatic skill activation is assumed.
    patches=[]
    by_file=defaultdict(list)
    for occurrence in selected:
        by_file[occurrence["path"]].append(occurrence)
    for rel, occurrences in sorted(by_file.items()):
        original=read_safe(root/rel)
        if original is None: raise ValueError("Source file became unavailable")
        lines=original.splitlines(keepends=True)
        for occurrence in sorted(occurrences,key=lambda e:e["start_line"],reverse=True):
            start=occurrence["start_line"]
            end=occurrence["end_line"]
            lines[start:end]=["\n", "Load and follow the "+skill_name+" skill when this section applies. If the skill is not available, stop and report the missing capability.\n", "\n"]
        patches.extend(difflib.unified_diff(original.splitlines(keepends=True),lines,fromfile="a/"+rel,tofile="b/"+rel,n=0))
    (out/"candidate.patch").write_text("".join(patches),encoding="utf-8")
    manifest={"status":"DRAFT_REQUIRES_REVIEW","skill":skill_name,"group_id":group_id,"source_occurrences":selected,"source_hashes":{a["path"]:a["sha256"] for a in result["artifacts"] if a["path"] in {e["path"] for e in selected}},"steps":["Review the generated skill and confirm instructions are safe to share.","Configure skill discovery for each target agent environment; do not assume a file reference activates a skill.","Review candidate.patch; apply it only to a test branch after verifying activation and scope.","Run baseline and candidate task tests, including failed activation, negative cases and permission checks.","Keep original instructions until behavior is verified. Approve and merge manually."],"qualification":"No source files changed. This is a candidate extraction; functional equivalence is unverified."}
    (out/"PLAN.json").write_text(json.dumps(manifest,indent=2))
    return manifest
