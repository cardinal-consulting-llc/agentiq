import json
import tempfile
import unittest
from pathlib import Path
from agentiq.core import scan,plan,safe_output,sections
from agentiq.cli import main,report_html

DEMO=Path(__file__).resolve().parents[1]/"examples"/"demo"

class CoreTests(unittest.TestCase):
    def test_inventory(self):
        r=scan(DEMO)
        self.assertEqual(r["summary"]["by_kind"]["agent"],3)
        self.assertEqual(r["summary"]["duplicate_groups"],1)
        self.assertTrue(r["duplicates"][0]["extractable"])
        self.assertEqual({f["rule"] for f in r["findings"]},{"broad-tool-access","llm-for-deterministic-task"})
    def test_plan_is_read_only(self):
        before={p:p.read_bytes() for p in DEMO.rglob("*") if p.is_file()}
        with tempfile.TemporaryDirectory() as d:
            g=scan(DEMO)["duplicates"][0]["id"]
            p=plan(DEMO,g,"evidence-validation","Verify material claims against source evidence.",Path(d)/"out")
            self.assertEqual(p["status"],"DRAFT_REQUIRES_REVIEW")
            skill=(Path(d)/"out/skills/evidence-validation/SKILL.md").read_text()
            self.assertIn("record the source file",skill)
            self.assertEqual(before,{p:p.read_bytes() for p in DEMO.rglob("*") if p.is_file()})
    def test_bad_output(self):
        with self.assertRaises(ValueError): safe_output(DEMO,DEMO)
        with self.assertRaises(ValueError): safe_output(DEMO,DEMO/"unsafe-folder")
    def test_html_escaped(self):
        r=scan(DEMO)
        r["root_name"]="<script>alert(1)</script>"
        result=report_html(r)
        self.assertNotIn("<script>",result)
        self.assertIn("&lt;script&gt;",result)
    def test_secret_not_reported(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            value="notarealcredential123456"
            (root/"agent.json").write_text('{"api_key":"'+value+'"}')
            r=scan(root)
            self.assertEqual(r["findings"][0]["rule"],"credential-like-value")
            self.assertNotIn(value,json.dumps(r))
    def test_symlink_exclusion(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); a=root/"repo"; a.mkdir()
            f=root/"agent.json"; f.write_text('{"tools":["*"]}')
            (a/"agent.json").symlink_to(f)
            self.assertEqual(scan(a)["summary"]["artifacts"],0)
    def test_cli_report(self):
        with tempfile.TemporaryDirectory() as d:
            o=Path(d)/"report"
            self.assertEqual(main(["scan",str(DEMO),"--out",str(o)]),0)
            self.assertTrue((o/"report.html").is_file())
    def test_unknown_group(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError): plan(DEMO,"missing","sample","Sample description",Path(d)/"output")
    def test_fenced_headings(self):
        body="~~~\n## not a heading\n~~~\n"
        self.assertEqual(list(sections(body)),[])
if __name__=="__main__": unittest.main()
