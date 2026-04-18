from langgraph.types import interrupt

from database import save_decision
from state import FraudState


def save_decision_node(state: FraudState) -> dict:
    """Pause for the analyst's 1/2/3 choice, then persist the decision row.

    Reads:  case_id, account_id, amount, merchant, risk_score, risk_flags,
            recommendation, recommendation_strength, fraud_analysis, and all
            other fields needed for the audit row.
    Writes: analyst_choice (Literal string), decision_id (DB primary key).

    The decision is written to the DB before the email step so that even if
    the analyst closes the terminal at the email draft interrupt, the decision
    is already persisted.
    """
    response = interrupt({
        "prompt": "Pick 1=Approve, 2=Flag, 3=Escalate",
        "case_id": state["case_id"],
        "account_id": state["account_id"],
        "amount": state["amount"],
        "merchant": state["merchant"],
        "risk_score": state["risk_score"],
        "risk_flags": state["risk_flags"],
        "recommendation": state["recommendation"],
        "recommendation_strength": state["recommendation_strength"],
        "fraud_analysis": state["fraud_analysis"],
    })

    mapping = {
        1: "approve", 2: "flag", 3: "escalate",
        "1": "approve", "2": "flag", "3": "escalate",
        "approve": "approve", "flag": "flag", "escalate": "escalate",
    }
    choice = mapping.get(response)
    if choice is None:
        raise ValueError(f"Invalid analyst choice: {response!r}")

    decision_id = save_decision({**state, "analyst_choice": choice})
    return {"analyst_choice": choice, "decision_id": decision_id}
