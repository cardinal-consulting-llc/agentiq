"""Explicit local entry point. No network, installation, or execution hooks."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
if not (ROOT / "agentiq" / "cli.py").is_file():
    raise SystemExit("AgentIQ engine missing. Import the full Power directory.")
if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10+ required.")
sys.path.insert(0, str(ROOT))
from agentiq.cli import main
raise SystemExit(main())
