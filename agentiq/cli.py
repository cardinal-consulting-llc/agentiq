"""Command-line interface and static, escaped HTML reports."""
import argparse
import html
import json
from pathlib import Path
from .core import scan,plan,safe_output
from . import __version__
from .architecture import architecture
from .transforms import bundle,compile_workflow,write_json
from .evaluation import benchmark,critic

def report_html(r):
    e=lambda v:html.escape(str(v),quote=True)
    s=r["summary"]
    cards="".join(f'<div class="metric"><span>{e(k)}</span><strong>{e(v)}</strong></div>' for k,v in [
        ("Artifacts",s["artifacts"]),("Agent definitions",s["by_kind"].get("agent",0)),("Duplicate groups",s["duplicate_groups"]),("Review findings",s["review_findings"])])
    groups=""
    for g in r["duplicates"]:
        rows="".join(f'<li><code>{e(o["path"])}</code> · lines {o["start_line"]}–{o["end_line"]} · {e(o["heading"])}</li>' for o in g["occurrences"])
        label="Extraction candidate" if g["extractable"] else "Review only"
        groups+=f'<article><h3>{e(label)} <small>{e(g["id"])}</small></h3><p>{g["duplicated_chars_estimate"]} duplicated characters (estimate)</p><ul>{rows}</ul></article>'
    finding_rows="".join(f'<tr><td>{e(f["rule"])}</td><td><code>{e(f["path"])}:{f["line"]}</code></td><td>{e(f["message"])}</td></tr>' for f in r["findings"])
    item_rows="".join(f'<tr><td><code>{e(a["path"])}</code></td><td>{e(a["kind"])}</td><td>{e(a["platform"])}</td><td>{a["estimated_tokens"]}</td></tr>' for a in r["artifacts"])
    limits="".join(f'<li>{e(x)}</li>' for x in r["limitations"])
    warning='<p class="warning">Scan stopped at the file cap. Inventory is incomplete.</p>' if s["scan_truncated"] else ""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"><title>AgentIQ | Architecture scan</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#f7f7fa;color:#192133;font:15px/1.55 system-ui,sans-serif}}header{{background:#191c26;color:white;padding:22px 5vw;display:flex;align-items:center;gap:20px;justify-content:space-between}} .brand{{font-size:23px;font-weight:750;letter-spacing:-1px}}.brand b{{color:#f06b7e}}header small{{color:#ccd2df}}main{{max-width:1140px;margin:auto;padding:36px 24px 60px}}h1{{font-size:32px;margin:0 0 4px;letter-spacing:-1px}}h2{{margin:36px 0 12px;font-size:22px}}h3{{margin:0;font-size:16px}}p{{margin:7px 0;color:#536074}}.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin:24px 0}}.metric,article,.panel{{background:white;border:1px solid #e3e5eb;border-radius:12px;padding:18px}}.metric span{{display:block;color:#586479;font-size:13px}}.metric strong{{font-size:34px;color:#941d35;font-weight:700}}article{{margin-bottom:10px}}article small{{color:#677185;font-weight:500;display:inline-block;margin-left:8px}}ul{{padding-left:21px}}code{{font-family:ui-monospace,monospace;font-size:12px;overflow-wrap:anywhere}}.tablewrap{{overflow-x:auto;background:#fff;border:1px solid #e3e5eb;border-radius:12px}}table{{border-collapse:collapse;width:100%}}th,td{{padding:12px;text-align:left;border-bottom:1px solid #e7e9ee;vertical-align:top}}th{{font-size:12px;letter-spacing:.02em;color:#5b667b;background:#f2f3f6}}tr:last-child td{{border-bottom:0}}.warning{{color:#9b3424}}.sub{{color:#5b667b}}footer{{padding-top:24px;color:#667085;font-size:13px}}@media(max-width:600px){{header{{display:block}}main{{padding:22px 14px}}h1{{font-size:26px}}}}
</style></head><body><header><div class="brand">Agent<b>IQ</b></div><small>Cardinal Consulting LLC · Local prototype v{__version__}</small></header><main><h1>Architecture scan</h1><p class="sub">Repository: {e(r["root_name"])} · static analysis only</p>{warning}<div class="metrics">{cards}</div><h2>Skill extraction opportunities</h2>{groups or '<div class="panel">No exact duplicated agent sections detected.</div>'}<h2>Architecture review findings</h2><div class="tablewrap"><table><thead><tr><th>Rule</th><th>Source</th><th>Recommendation</th></tr></thead><tbody>{finding_rows or '<tr><td colspan="3">No findings from the implemented rules.</td></tr>'}</tbody></table></div><h2>Artifact inventory</h2><div class="tablewrap"><table><thead><tr><th>Path</th><th>Type</th><th>Platform</th><th>Est. tokens</th></tr></thead><tbody>{item_rows or '<tr><td colspan="4">No recognized artifacts.</td></tr>'}</tbody></table></div><h2>Scope and limitations</h2><div class="panel"><ul>{limits}</ul></div><footer>Local report. No source code executed and no network requests made.</footer></main></body></html>"""

def advanced_report(r):
    e=lambda v:html.escape(str(v),quote=True)
    g=r["architecture"]
    rec="".join(f'<tr><td>{e(x["kind"])}</td><td><code>{e(x["id"])}</code></td><td>{e(x["reason"])}</td></tr>' for x in r["recommendations"])
    sim="".join(f'<tr><td>{e(p["a"]["path"])} · {e(p["a"]["heading"])}</td><td>{e(p["b"]["path"])} · {e(p["b"]["heading"])}</td><td>{p["similarity"]:.3f}</td><td>{e(", ".join(p["shared_concepts"]))}</td></tr>' for p in r["semantic_candidates"])
    links="".join(f'<tr><td><code>{e(x["source"])}</code></td><td>{e(x["relation"])}</td><td><code>{e(x["target"])}</code></td><td>{e(x.get("resolution","declared"))}</td></tr>' for x in g["edges"])
    extra=f'<h2>Transformation candidates</h2><div class="tablewrap"><table><tr><th>Type</th><th>Candidate</th><th>Rationale</th></tr>{rec}</table></div><h2>Conceptually similar sections</h2><p>Heuristic similarity; review before extraction.</p><div class="tablewrap"><table><tr><th>Source A</th><th>Source B</th><th>Similarity</th><th>Shared concepts</th></tr>{sim}</table></div><h2>Architecture dependency edges</h2><p>{len(g["nodes"])} nodes · {len(g["edges"])} edges</p><div class="tablewrap"><table><tr><th>From</th><th>Relation</th><th>To</th><th>Resolution</th></tr>{links}</table></div>'
    return report_html(r).replace("<h2>Scope and limitations</h2>",extra+"<h2>Scope and limitations</h2>")

def benchmark_html(r):
    e=lambda v:html.escape(str(v),quote=True)
    rows="".join(f'<tr><td>{e(k.replace("_"," "))}</td><td>{e(r["baseline"][k])}</td><td>{e(r["candidate"][k])}</td></tr>' for k in r["baseline"])
    checks="".join(f'<li>{e(k)}: {"PASS" if v else "FAIL"}</li>' for k,v in r["checks"].items())
    detail="".join(f'<tr><td>{e(label)}</td><td>{e(x["case"])}</td><td>{e(x["split"])}</td><td>{"PASS" if x["passed"] else "FAIL"}</td><td>{x["latency_ms"]:.2f}</td><td>{e(", ".join(x["failures"]))}</td></tr>' for label,items in r["runs"].items() for x in items)
    limits="".join("<li>"+e(v)+"</li>" for v in r["limitations"])
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'"><title>AgentIQ | Evaluation</title><style>body{{margin:24px auto;padding:0 16px;max-width:1000px;font:15px/1.5 system-ui;color:#192133;background:#f7f7fa}}h1{{color:#941d35}}table{{width:100%;border-collapse:collapse;background:white}}td,th{{padding:10px;text-align:left;border-bottom:1px solid #ddd}}section{{overflow:auto}}.status{{font-size:24px;font-weight:700}}</style><h1>AgentIQ · Independent evaluation</h1><p>Cardinal Consulting LLC</p><p class="status">{e(r["status"])}</p><h2>Held-out performance</h2><section><table><tr><th>Metric</th><th>Baseline</th><th>Candidate</th></tr>{rows}</table></section><h2>Release gates</h2><ul>{checks}</ul><h2>Case results</h2><section><table><tr><th>Variant</th><th>Case</th><th>Split</th><th>Result</th><th>ms</th><th>Reason</th></tr>{detail}</table></section><h2>Limitations</h2><ul>{limits}</ul></html>'''

def main(argv=None):
    parser=argparse.ArgumentParser(prog="agentiq",description="Local-first agent architecture scanner")
    parser.add_argument("--version",action="version",version=__version__)
    subs=parser.add_subparsers(dest="command",required=True)
    p=subs.add_parser("scan",help="Produce JSON and HTML inventory/report")
    p.add_argument("repo"); p.add_argument("--out",required=True)
    p=subs.add_parser("extract",help="Draft a shared skill and review plan")
    p.add_argument("repo"); p.add_argument("--group",required=True); p.add_argument("--name",required=True)
    p.add_argument("--description",required=True); p.add_argument("--out",required=True)
    p=subs.add_parser("analyze",help="Build graph and semantic refactor candidates")
    p.add_argument("repo"); p.add_argument("--out",required=True); p.add_argument("--threshold",type=float,default=.62)
    p=subs.add_parser("refactor",help="Create reviewable candidate source files and patch")
    p.add_argument("repo"); p.add_argument("--id",required=True); p.add_argument("--out",required=True)
    p.add_argument("--name"); p.add_argument("--description"); p.add_argument("--canonical",choices=["a","b"]); p.add_argument("--threshold",type=float,default=.62)
    p=subs.add_parser("workflow",help="Compile explicit deterministic workflow JSON")
    p.add_argument("spec"); p.add_argument("--out",required=True)
    p=subs.add_parser("benchmark",help="Evaluate trusted baseline and candidate adapter scripts")
    p.add_argument("--cases",required=True); p.add_argument("--baseline",required=True); p.add_argument("--candidate",required=True); p.add_argument("--out",required=True)
    p.add_argument("--allow-execution",action="store_true"); p.add_argument("--timeout",type=float,default=10); p.add_argument("--repeats",type=int,default=1)
    p.add_argument("--min-success",type=float,default=1); p.add_argument("--max-regression",type=float,default=0); p.add_argument("--max-latency-ratio",type=float); p.add_argument("--max-cost-ratio",type=float); p.add_argument("--bundle")
    p=subs.add_parser("critic",help="Check transformation integrity and evaluate release gate")
    p.add_argument("repo"); p.add_argument("--bundle",required=True); p.add_argument("--benchmark"); p.add_argument("--out",required=True)
    a=parser.parse_args(argv)
    try:
        if a.command=="scan":
            r=scan(a.repo)
            out=safe_output(a.repo,a.out)
            (out/"report.json").write_text(json.dumps(r,indent=2),encoding="utf-8")
            (out/"report.html").write_text(report_html(r),encoding="utf-8")
            print(json.dumps(r["summary"],indent=2))
            print("Report:",out/"report.html")
            for g in r["duplicates"]:
                if g["extractable"]: print("Extraction candidate:",g["id"])
        elif a.command=="analyze":
            r=architecture(a.repo,a.threshold)
            out=safe_output(a.repo,a.out)
            write_json(out/"architecture.json",r)
            write_json(out/"graph.json",r["architecture"])
            (out/"report.html").write_text(advanced_report(r),encoding="utf-8")
            print(json.dumps(r["summary"],indent=2))
            for rec in r["recommendations"]: print(rec["kind"],rec["id"],rec["reason"])
        elif a.command=="refactor":
            r=bundle(a.repo,a.id,a.out,name=a.name,description=a.description,canonical=a.canonical,threshold=a.threshold)
            print(json.dumps(r,indent=2))
        elif a.command=="workflow":
            r=compile_workflow(json.loads(Path(a.spec).read_text()),a.out)
            print(json.dumps(r,indent=2))
        elif a.command=="benchmark":
            # Output directory may not overwrite existing data.
            out=safe_output(Path(a.cases).parent,a.out)
            r=benchmark(a.cases,a.baseline,a.candidate,allow_execution=a.allow_execution,timeout=a.timeout,repeats=a.repeats,min_success=a.min_success,max_regression=a.max_regression,max_latency_ratio=a.max_latency_ratio,max_cost_ratio=a.max_cost_ratio)
            from .core import digest
            r["provenance"].update({key+"_sha256":digest(Path(path).read_text()) for key,path in (("cases",a.cases),("baseline",a.baseline),("candidate",a.candidate))})
            if a.bundle: r["provenance"]["bundle_manifest_sha256"]=digest((Path(a.bundle)/"manifest.json").read_text())
            write_json(out/"benchmark.json",r)
            (out/"benchmark.html").write_text(benchmark_html(r),encoding="utf-8")
            print(json.dumps({"status":r["status"],"baseline":r["baseline"],"candidate":r["candidate"],"checks":r["checks"]},indent=2))
            return 0 if r["status"]=="PASS" else 1
        elif a.command=="critic":
            r=critic(a.repo,a.bundle,json.loads(Path(a.benchmark).read_text()) if a.benchmark else None)
            out=safe_output(a.repo,a.out)
            write_json(out/"critic.json",r)
            print(json.dumps(r,indent=2)); return 0 if r["status"]=="READY_FOR_HUMAN_REVIEW" else 1
        else:
            r=plan(a.repo,a.group,a.name,a.description,a.out)
            print(json.dumps({"status":r["status"],"skill":r["skill"],"sources":len(r["source_occurrences"])},indent=2))
        return 0
    except (ValueError,OSError) as exc:
        parser.exit(2,"AgentIQ: "+str(exc)+"\n")
