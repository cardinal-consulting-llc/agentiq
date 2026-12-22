"""Executes generated function from the bundled demo transformation."""
import importlib.util,json,sys
from pathlib import Path
sys.dont_write_bytecode=True
module=Path(__file__).resolve().parents[2]/"demo-function"/"candidate"/"functions"/"deterministic.py"
spec=importlib.util.spec_from_file_location("generated",module)
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
try:
    print(json.dumps({"output":m.sum_numbers(json.load(sys.stdin)),"tools":["sum_numbers"]}))
except (TypeError,ValueError):
    print(json.dumps({"error":"invalid-input","tools":["sum_numbers"]}))
