"""Build self-contained private ChatGPT skill package from canonical repository."""
import json
import pathlib
import shutil
import sys
import tempfile
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
repo = "https://github.com/cardinal-consulting-llc/agentiq"

def build(output):
    with tempfile.TemporaryDirectory() as tmp:
        p = pathlib.Path(tmp) / "agentiq"
        p.mkdir()
        shutil.copytree(ROOT / "skills", p / "skills", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        arch = p / "skills/agentiq-architecture"
        shutil.copytree(ROOT / "agentiq", arch / "scripts/agentiq", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.copy2(ROOT / "LICENSE", arch / "LICENSE")
        (arch / "scripts/run_agentiq.py").write_text("""import sys
from pathlib import Path
if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10+ required.")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agentiq.cli import main
raise SystemExit(main())
""")
        # The primary skill is independently useful even if sibling skills are inaccessible.
        with (arch / "SKILL.md").open("a") as f:
            f.write("\n## ChatGPT execution boundary\nUse only files the user has explicitly provided or authorized in this environment. Do not assume access to their local filesystem or private GitHub. If Python or the packaged script is unavailable, explain the limitation and give a manual review, clearly distinguished from executed results. Do not upload source elsewhere.\n")
        for name in ("agentiq-refactor", "agentiq-evaluation"):
            q = p / "skills" / name / "SKILL.md"
            q.write_text(q.read_text().replace("Use the bundled launcher under the sibling agentiq-architecture skill.", "Use the bundled launcher under the sibling agentiq-architecture skill when accessible; otherwise ask the user to enable that skill or provide the AgentIQ package. Do not fabricate results."))
        config = json.loads((ROOT / "plugin.json").read_text())
        config["author"]["email"] = "cardinalcapitaladmin@gmail.com"
        config["repository"] = repo
        config["extensions"] = {"com.openai": {"interface": {
            "displayName": "AgentIQ",
            "shortDescription": "Audit and improve AI agents",
            "longDescription": "Analyze authorized agent repositories, identify duplicate instructions and architecture risks, draft refactoring candidates, and compare trusted adapters with local tests. Python execution and access to the supplied repository are required for measured results. Draft changes require human review.",
            "developerName": "Cardinal Consulting LLC",
            "category": "Developer Tools",
            "capabilities": ["Interactive"],
            "defaultPrompt": ["Analyze my authorized agent repository.", "Find reusable skills and draft refactoring candidates.", "Review my agent benchmark results."],
            "websiteURL": repo,
            "supportURL": repo + "/issues",
            "privacyPolicyURL": repo + "/blob/main/PRIVACY.md"
        }}}
        (p / "plugin.json").write_text(json.dumps(config, indent=2) + "\n")
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as z:
            for file in sorted(p.rglob("*")):
                if file.is_file():
                    z.write(file, file.relative_to(p))
if __name__ == "__main__":
    build(sys.argv[1])
