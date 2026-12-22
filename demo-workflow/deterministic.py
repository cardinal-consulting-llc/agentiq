import datetime
import json
import math
import re

def sum_numbers(value):
    if not isinstance(value, list) or any(type(v) not in (int, float) or (type(v) is float and not math.isfinite(v)) for v in value):
        raise ValueError("Expected a list of finite numbers; booleans are not numbers")
    try:
        result = sum(value)
    except OverflowError as exc:
        raise ValueError("Non-finite result") from exc
    if isinstance(result, float) and not math.isfinite(result):
        raise ValueError("Non-finite result")
    return result

def validate_json(value):
    if not isinstance(value, str):
        raise ValueError("Expected JSON text")
    def reject_constant(constant):
        raise ValueError("Non-standard JSON constant")
    try:
        json.loads(value, parse_constant=reject_constant)
        return True
    except (ValueError, RecursionError):
        return False

def normalize_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Expected YYYY-MM-DD")
    return datetime.date.fromisoformat(value).isoformat()
