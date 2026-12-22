"""Synthetic baseline fixture, intentionally accepts booleans."""
import json,sys
try:
    value=json.load(sys.stdin)
    print(json.dumps({"output":sum(value),"tools":[]}))
except (TypeError,ValueError):
    print(json.dumps({"error":"invalid-input","tools":[]}))
