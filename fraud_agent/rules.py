import json
from pathlib import Path

_data = json.loads((Path(__file__).parent / "rules.json").read_text())

RULES = _data["rules"]            # list[dict] — rule_id, flag, points, description
THRESHOLDS = _data["thresholds"]  # numeric limits + risky_merchants list
