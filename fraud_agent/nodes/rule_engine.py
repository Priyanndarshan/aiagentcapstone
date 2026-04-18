from datetime import datetime

from database import lookup_account
from rules import RULES, THRESHOLDS
from state import FraudState


def _fires(rule_id: str, amount: float, merchant: str, hour: int | None, account: dict | None) -> bool:
    t = THRESHOLDS
    match rule_id:
        case "R001":
            return amount > t["amount_high"]
        case "R002":
            return amount > t["amount_very_high"]
        case "R003":
            return any(kw in merchant for kw in t["risky_merchants"])
        case "R004":
            return hour is not None and t["unusual_hour_start"] <= hour < t["unusual_hour_end"]
        case "R005":
            return account is not None and account["account_age_days"] < t["new_account_days"]
        case "R006":
            if not account:
                return False
            avg = account["avg_monthly_spend"]
            return avg > 0 and amount > avg * t["spend_anomaly_multiplier"]
        case _:
            return False


def rule_engine_node(state: FraudState) -> dict:
    """Score the transaction against every rule in rules.json.

    Reads:  account_id, amount, merchant, transaction_time.
    Writes: risk_score, risk_flags.
    """
    hour = None
    extra_flags = []
    try:
        hour = datetime.fromisoformat(state["transaction_time"]).hour
    except (ValueError, TypeError):
        extra_flags.append("INVALID_TIMESTAMP")

    account = lookup_account(state["account_id"])
    if account is None:
        extra_flags.append("UNKNOWN_ACCOUNT")

    amount = state["amount"]
    merchant = state["merchant"].lower()
    score = 0
    flags = []

    for rule in RULES:
        if _fires(rule["rule_id"], amount, merchant, hour, account):
            score += rule["points"]
            flags.append(rule["flag"])

    return {
        "risk_score": min(score, THRESHOLDS["max_score"]),
        "risk_flags": flags + extra_flags,
    }
