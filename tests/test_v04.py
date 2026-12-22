import json
import tempfile
import unittest
from pathlib import Path
from agentiq.architecture import architecture
from agentiq.transforms import bundle, execute_workflow, validate_workflow, compile_workflow
from agentiq.deterministic import sum_numbers,validate_json,normalize_date
from agentiq.evaluation import benchmark,critic,judge
from agentiq.core import digest

ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/"examples/advanced"
class V04Tests(unittest.TestCase):
    def test_graph(self):
        r=architecture(DEMO)
        self.assertTrue(any(e["relation"]=="uses-skill" and e.get("resolution")=="resolved" for e in r["architecture"]["edges"]))
        self.assertTrue(any(n["kind"]=="mcp-server" for n in r["architecture"]["nodes"]))
        self.assertTrue(any(p["tool"]=="*" for p in r["architecture"]["declared_permissions"]))
    def test_semantic(self):
        r=architecture(DEMO)
        self.assertGreaterEqual(len(r["semantic_candidates"]),1)
        self.assertTrue(all(c["similarity"]>=.62 for c in r["semantic_candidates"]))
        self.assertEqual(architecture(DEMO,1)["semantic_candidates"],[])
    def test_semantic_requires_canonical(self):
        rec=next(x for x in architecture(DEMO)["recommendations"] if x["kind"]=="semantic-skill")
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                bundle(DEMO,rec["id"],Path(d)/"out",name="review",description="Review evidence.")
            result=bundle(DEMO,rec["id"],Path(d)/"approved",name="review",description="Review evidence.",canonical="a")
            self.assertEqual(result["status"],"DRAFT_REQUIRES_REVIEW")
    def test_function_bundle(self):
        r=architecture(DEMO); rec=next(x for x in r["recommendations"] if x["kind"]=="function")
        before=(DEMO/rec["path"]).read_bytes()
        with tempfile.TemporaryDirectory() as d:
            o=Path(d)/"out"
            m=bundle(DEMO,rec["id"],o)
            self.assertTrue((o/"candidate/functions/deterministic.py").is_file())
            self.assertIn("Call the registered deterministic", (o/"candidate"/rec["path"]).read_text())
            self.assertEqual(before,(DEMO/rec["path"]).read_bytes())
            self.assertEqual(m["original_sha256"][rec["path"]],digest(before.decode()))
    def test_exact_skill_bundle(self):
        rec=next(x for x in architecture(DEMO)["recommendations"] if x["kind"]=="skill")
        with tempfile.TemporaryDirectory() as d:
            o=Path(d)/"out";m=bundle(DEMO,rec["id"],o,name="evidence",description="Validate evidence.")
            self.assertEqual(len(m["changed_files"]),2)
            self.assertTrue((o/"candidate/skills/evidence/SKILL.md").is_file())
    def test_number_contract(self):
        self.assertEqual(sum_numbers([1,-1,3]),3)
        for v in [[True],["2"],[float("inf")],None]:
            with self.assertRaises(ValueError): sum_numbers(v)
    def test_json_contract(self):
        self.assertTrue(validate_json('{"a":1}'))
        self.assertFalse(validate_json('NaN'))
        self.assertFalse(validate_json('{"a":}'))
    def test_date_contract(self):
        self.assertEqual(normalize_date("2024-02-29"),"2024-02-29")
        for v in ["2023-02-29","2024-2-1","20240229"]:
            with self.assertRaises(ValueError): normalize_date(v)
    def test_workflow(self):
        spec={"steps":[{"id":"a","operation":"sum_numbers","from":"input"}]}
        self.assertEqual(execute_workflow(spec,[2,3])["output"],5)
        with tempfile.TemporaryDirectory() as d:
            compile_workflow(spec,Path(d)/"out")
            self.assertTrue((Path(d)/"out/run.py").exists())
    def test_workflow_rejects_unknown_ops(self):
        for op,source in [("shell","input"),("sum_numbers","future")]:
            with self.assertRaises(ValueError): validate_workflow({"steps":[{"id":"a","operation":op,"from":source}]})
    def test_judge_tool_assertions(self):
        c={"expected":2,"forbidden_tools":["write"],"required_skills":["audit"]}
        self.assertEqual(len(judge(c,{"payload":{"output":2}})),2)
        self.assertEqual(judge(c,{"payload":{"output":2,"tools":[],"skills":["audit"]}}),[])
        self.assertTrue(judge(c,{"payload":{"output":2,"tools":["write"],"skills":["audit"]}}))
    def test_benchmark_requires_optin(self):
        with self.assertRaises(ValueError): benchmark("none","none","none")
    def test_benchmark_blocks_regression(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            (p/"cases.json").write_text(json.dumps([{"id":"a","input":2,"expected":2}]))
            (p/"baseline.py").write_text('print(\'{"output":2}\')')
            (p/"candidate.py").write_text('print(\'{"output":3}\')')
            r=benchmark(p/"cases.json",p/"baseline.py",p/"candidate.py",allow_execution=True)
            self.assertEqual(r["status"],"FAIL")
            self.assertEqual(r["regressed_cases"],["a"])
            self.assertIsNone(r["candidate"]["total_cost_usd"])
    def test_critic_blocks_tamper(self):
        rec=next(x for x in architecture(DEMO)["recommendations"] if x["kind"]=="function")
        with tempfile.TemporaryDirectory() as d:
            o=Path(d)/"out";bundle(DEMO,rec["id"],o)
            r=critic(DEMO,o)
            self.assertEqual(r["status"],"BLOCKED")
            self.assertTrue(r["checks"]["candidate_file_inventory_matches"])
            (o/"candidate/functions/deterministic.py").write_text("# changed")
            r=critic(DEMO,o)
            self.assertFalse(r["checks"]["candidate:functions/deterministic.py"])
    def test_critic_manifest_binding(self):
        from agentiq.core import digest
        rec=next(x for x in architecture(DEMO)["recommendations"] if x["kind"]=="function")
        with tempfile.TemporaryDirectory() as d:
            o=Path(d)/"out";bundle(DEMO,rec["id"],o)
            b={"status":"PASS","checks":{"example":True},"provenance":{"bundle_manifest_sha256":digest((o/"manifest.json").read_text())}}
            self.assertEqual(critic(DEMO,o,b)["status"],"READY_FOR_HUMAN_REVIEW")
            (o/"candidate/untracked.txt").write_text("unexpected")
            self.assertEqual(critic(DEMO,o,b)["status"],"BLOCKED")
if __name__=="__main__": unittest.main()
