"""Independent contract evaluation: trusted adapters only, no cloud required."""
from pathlib import Path
from collections import Counter
import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
import time
from .core import read_safe,digest,scan

def nonnegative(v):
    return type(v) in (int,float) and math.isfinite(v) and v>=0

def load_cases(path):
    cases=json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(cases,list) or not 1<=len(cases)<=200: raise ValueError("Provide 1–200 cases")
    seen=set()
    for case in cases:
        if not isinstance(case,dict) or not isinstance(case.get("id"),str) or case["id"] in seen or "input" not in case or ("expected" not in case and "expected_error" not in case): raise ValueError("Every case needs unique id, input, and expected or expected_error")
        if case.get("split","heldout") not in {"calibration","heldout"}: raise ValueError("Invalid split")
        if "expected" in case and "expected_error" in case: raise ValueError("Specify either expected or expected_error")
        if "expected_error" in case and not isinstance(case["expected_error"],str): raise ValueError("expected_error must be a string")
        for k in ("required_tools","forbidden_tools","required_skills"):
            if k in case and (not isinstance(case[k],list) or any(not isinstance(v,str) for v in case[k])): raise ValueError("Invalid assertion list: "+k)
        seen.add(case["id"])
    if not any(c.get("split","heldout")=="heldout" for c in cases): raise ValueError("At least one held-out case required")
    return cases

def run_adapter(path,value,timeout):
    # Explicitly trusted adapter; not an OS sandbox. No shell. Minimal env.
    p=Path(path).resolve()
    if not p.is_file() or p.suffix!=".py": raise ValueError("Select a trusted Python adapter file")
    start=time.perf_counter()
    try:
        with tempfile.TemporaryDirectory(prefix="agentiq-eval-") as work:
            res=subprocess.run([sys.executable,"-I",str(p)],input=json.dumps(value,allow_nan=False),text=True,
                 capture_output=True,cwd=work,timeout=timeout,env={k:os.environ[k] for k in ("PATH","SYSTEMROOT","WINDIR","LANG") if k in os.environ})
        elapsed=(time.perf_counter()-start)*1000
        if res.returncode: return {"transport_error":"adapter exit "+str(res.returncode),"latency_ms":elapsed}
        if len(res.stdout)>1_000_000: return {"transport_error":"adapter output too large","latency_ms":elapsed}
        try: payload=json.loads(res.stdout,parse_constant=lambda x:(_ for _ in ()).throw(ValueError("non-finite JSON")))
        except (ValueError,RecursionError): return {"transport_error":"invalid JSON output","latency_ms":elapsed}
        if not isinstance(payload,dict): return {"transport_error":"adapter must return JSON object","latency_ms":elapsed}
        return {"payload":payload,"latency_ms":elapsed}
    except (subprocess.TimeoutExpired,OSError) as exc:
        return {"transport_error":type(exc).__name__,"latency_ms":(time.perf_counter()-start)*1000}

def judge(case,result):
    failures=[]
    if "transport_error" in result: return [result["transport_error"]]
    p=result["payload"]
    if "expected_error" in case:
        if p.get("error")!=case["expected_error"]: failures.append("expected error mismatch")
    elif "error" in p or "output" not in p or json.dumps(p["output"],sort_keys=True,ensure_ascii=False)!=json.dumps(case["expected"],sort_keys=True,ensure_ascii=False):
        failures.append("output mismatch")
    for key,field,forbidden in (("required_tools","tools",False),("forbidden_tools","tools",True),("required_skills","skills",False)):
        if key not in case: continue
        actual=p.get(field)
        if not isinstance(actual,list) or any(not isinstance(v,str) for v in actual):
            failures.append("missing/invalid "+field+" telemetry"); continue
        expected=set(case[key]); present=set(actual)
        if (expected&present if forbidden else expected-present): failures.append(key+" assertion failed")
    return failures

def metrics(rows):
    n=len(rows); timings=sorted(r["latency_ms"] for r in rows)
    result={"runs":n,"passed":sum(r["passed"] for r in rows),"success_rate":sum(r["passed"] for r in rows)/n,
       "median_latency_ms":round(statistics.median(timings),3),"p95_latency_ms":round(timings[math.ceil(.95*n)-1],3)}
    for field in ("input_tokens","output_tokens","cost_usd"):
        vals=[r.get("usage",{}).get(field) for r in rows]
        result["total_"+field]=sum(vals) if all(nonnegative(v) for v in vals) else None
    return result

def benchmark(cases,baseline,candidate,*,allow_execution=False,timeout=10,repeats=1, min_success=1.0,max_regression=0.0,max_latency_ratio=None,max_cost_ratio=None):
    if not allow_execution: raise ValueError("Pass --allow-execution only for trusted adapters; execution is not sandboxed")
    if not 1<=repeats<=5 or not 0<timeout<=120 or not 0<=min_success<=1 or not 0<=max_regression<=1: raise ValueError("Invalid evaluation bounds")
    for limit in (max_latency_ratio,max_cost_ratio):
        if limit is not None and (not nonnegative(limit) or limit<=0): raise ValueError("Ratios must be finite positive numbers")
    cases=load_cases(cases)
    records={"baseline":[],"candidate":[]}
    # Alternate execution order; record elapsed wall-clock including process startup.
    for index,c in enumerate(cases):
        for i in range(repeats):
            order=[("baseline",baseline),("candidate",candidate)]
            if (index+i)%2: order.reverse()
            for label,path in order:
                x=run_adapter(path,c["input"],timeout); fail=judge(c,x)
                u=x.get("payload",{}).get("usage",{})
                if not isinstance(u,dict): u={}
                records[label].append({"case":c["id"],"split":c.get("split","heldout"),"repeat":i+1,"passed":not fail,"failures":fail,"latency_ms":x["latency_ms"],"usage":{k:v for k,v in u.items() if k in {"input_tokens","output_tokens","cost_usd"} and nonnegative(v)}})
    held={k:[r for r in v if r["split"]=="heldout"] for k,v in records.items()}
    b,c=metrics(held["baseline"]),metrics(held["candidate"])
    bm={(r["case"],r["repeat"]):r for r in held["baseline"]}
    regressions=[r["case"] for r in held["candidate"] if bm[(r["case"],r["repeat"])]["passed"] and not r["passed"]]
    checks={"minimum_success":c["success_rate"]>=min_success,
            "aggregate_regression_limit":b["success_rate"]-c["success_rate"]<=max_regression+1e-12,
            "no_baseline_pass_to_candidate_fail":not regressions}
    def ratio(x,y): return x/y if x is not None and y is not None and y>0 else None
    latency=ratio(c["median_latency_ms"],b["median_latency_ms"]); cost=ratio(c["total_cost_usd"],b["total_cost_usd"])
    if max_latency_ratio is not None: checks["latency_budget"]=latency is not None and latency<=max_latency_ratio
    if max_cost_ratio is not None: checks["cost_budget"]=cost is not None and cost<=max_cost_ratio
    return {"status":"PASS" if all(checks.values()) else "FAIL","checks":checks,"baseline":b,"candidate":c,
            "ratios":{"median_latency":latency,"cost":cost},"regressed_cases":sorted(set(regressions)),"runs":records,
            "provenance":{"cases":len(cases),"repeats":repeats},
            "limitations":["Trusted subprocesses only; no security isolation. Adapter outputs and telemetry are self-reported.","Held-out labels are user supplied. Elapsed time includes subprocess startup. Missing usage is null; no estimated savings.","Exact JSON comparisons and trace assertions; not an LLM judge or a proof of semantic equivalence."]}

def critic(root,bundle_path,benchmark_report=None):
    root=Path(root).resolve(); bundle_path=Path(bundle_path).resolve()
    m=json.loads((bundle_path/"manifest.json").read_text())
    if not isinstance(m.get("original_sha256"),dict) or not isinstance(m.get("candidate_sha256"),dict): raise ValueError("Invalid transformation manifest")
    def checked(base,relative):
        p=(base/relative).resolve()
        if base not in p.parents or Path(relative).is_absolute(): raise ValueError("Manifest path escapes root")
        return p
    checks={}
    for rel,expected in m["original_sha256"].items():
        text=read_safe(checked(root,rel)); checks["original:"+rel]=text is not None and digest(text)==expected
    for rel,expected in m["candidate_sha256"].items():
        text=read_safe(checked(bundle_path/"candidate",rel)); checks["candidate:"+rel]=text is not None and digest(text)==expected
    # Count only findings in corresponding changed/source-generated files.
    before=Counter((f["path"],f["rule"]) for f in scan(root)["findings"] if f["path"] in m["original_sha256"])
    after=Counter((f["path"],f["rule"]) for f in scan(bundle_path/"candidate")["findings"])
    increased=[{"path":p,"rule":r} for (p,r),n in after.items() if n>before[(p,r)]]
    checks["no_new_static_findings"]=not increased
    from .architecture import architecture
    original_permissions={(x["agent"],x["tool"],x["source"]) for x in architecture(root)["architecture"]["declared_permissions"]}
    candidate_permissions={(x["agent"],x["tool"],x["source"]) for x in architecture(bundle_path/"candidate")["architecture"]["declared_permissions"]}
    added_permissions=sorted(candidate_permissions-original_permissions)
    checks["no_new_supported_permission_declarations"]=not added_permissions
    checks["benchmark_present_and_passed"]=bool(benchmark_report and benchmark_report.get("status")=="PASS" and benchmark_report.get("checks") and all(benchmark_report["checks"].values()))
    checks["benchmark_manifest_match"]=bool(benchmark_report and benchmark_report.get("provenance",{}).get("bundle_manifest_sha256")==digest((bundle_path/"manifest.json").read_text()))
    actual={p.relative_to(bundle_path/"candidate").as_posix() for p in (bundle_path/"candidate").rglob("*") if p.is_file()}
    checks["candidate_file_inventory_matches"]=actual==set(m["candidate_sha256"])
    return {"status":"READY_FOR_HUMAN_REVIEW" if all(checks.values()) else "BLOCKED","checks":checks,"new_static_findings":increased,"new_permission_declarations":added_permissions,
        "limitations":["Static findings are heuristics, not effective permission proofs.","Manifest hash links the report to a bundle identifier; reviewers must still verify the adapter executes that candidate. No deployment attestation.","No automatic merge or deployment."]}
