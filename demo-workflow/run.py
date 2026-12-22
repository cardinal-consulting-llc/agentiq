import json,sys
from pathlib import Path
from deterministic import sum_numbers,validate_json,normalize_date
OPS={"sum_numbers":sum_numbers,"validate_json":validate_json,"normalize_date":normalize_date}
spec=json.loads(Path(__file__).with_name("workflow.json").read_text())
state={"input":json.load(sys.stdin)}
for step in spec["steps"]:
    state[step["id"]]=OPS[step["operation"]](state[step["from"]])
print(json.dumps({"output":state[spec["output"]]},allow_nan=False))
