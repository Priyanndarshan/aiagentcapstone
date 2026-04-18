from datetime import datetime

from langchain_core.tools import tool

from database import get_recent_transactions, get_similar_past_fraud, lookup_account
from rules import THRESHOLDS


@tool
def lookup_account_history(account_id: str) -> dict:
    """Look up an account's profile and recent transaction history.

    Args:
        account_id: The account identifier, e.g. "ACC1001".

    Returns:
        A dict with keys: profile (account row), recent_transactions (list of
        up to 5 recent transactions), or {"error": "..."} if not found.
    """
    profile = lookup_account(account_id)
    if profile is None:
        return {"error": f"Account not found: {account_id}"}
    recent = get_recent_transactions(account_id, limit=5)
    return {"profile": profile, "recent_transactions": recent}


@tool
def calculate_spend_anomaly(account_id: str, current_amount: float) -> dict:
    """Compare the current transaction amount to the account's average monthly spend.

    Args:
        account_id: The account identifier.
        current_amount: The transaction amount to compare.

    Returns:
        A dict with avg_monthly_spend, current_amount, multiplier, is_anomaly
        (True when multiplier > SPEND_ANOMALY_MULTIPLIER). Returns
        {"error": "account not found"} if the account does not exist.
    """
    account = lookup_account(account_id)
    if account is None:
        return {"error": "account not found"}
    avg = account["avg_monthly_spend"]
    multiplier = round(current_amount / avg, 2) if avg > 0 else 0.0
    return {
        "avg_monthly_spend": avg,
        "current_amount": current_amount,
        "multiplier": multiplier,
        "is_anomaly": multiplier > THRESHOLDS["spend_anomaly_multiplier"],
    }


@tool
def get_similar_fraud_cases(merchant: str, amount: float) -> dict:
    """Find past transactions at a similar merchant and amount that were confirmed fraud.

    Args:
        merchant: Merchant name or keyword to search.
        amount: Transaction amount for the similarity band.

    Returns:
        A dict with match_count and up to 3 sample cases (amount, merchant, txn_time).
    """
    cases = get_similar_past_fraud(merchant, amount)
    samples = [
        {
            "amount": c["amount"],
            "merchant": c["merchant"],
            "txn_time": c["txn_time"],
        }
        for c in cases[:3]
    ]
    return {"match_count": len(cases), "samples": samples}


@tool
def check_business_hours(transaction_time: str) -> dict:
    """Determine whether a transaction occurred during business hours.

    Args:
        transaction_time: ISO 8601 datetime string.

    Returns:
        A dict with hour, is_business_hours (9-18 inclusive on weekdays),
        is_weekend. If the timestamp fails to parse, returns
        {"error": "invalid timestamp"}.
    """
    try:
        dt = datetime.fromisoformat(transaction_time)
    except (ValueError, TypeError):
        return {"error": "invalid timestamp"}
    hour = dt.hour
    is_weekend = dt.weekday() >= 5  # 0=Monday … 6=Sunday
    is_business_hours = (not is_weekend) and (9 <= hour <= 18)
    return {
        "hour": hour,
        "is_business_hours": is_business_hours,
        "is_weekend": is_weekend,
    }


tools = [
    lookup_account_history,
    calculate_spend_anomaly,
    get_similar_fraud_cases,
    check_business_hours,
]
