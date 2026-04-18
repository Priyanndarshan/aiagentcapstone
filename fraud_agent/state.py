from typing import Annotated, Optional, Literal
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages


class FraudState(TypedDict):
    # Conversation trace — add_messages reducer; no other node reads this field.
    messages: Annotated[list, add_messages]

    # Transaction input
    case_id: str
    account_id: str
    amount: float
    merchant: str
    transaction_time: str             # ISO 8601 string
    raw_description: str              # Free-text analyst note (PII-prone)
    clean_description: Optional[str]  # PII-redacted version written by input_guardrail

    # Rule engine output
    risk_score: int                   # 0-100 (capped)
    risk_flags: list[str]             # e.g. ["HIGH_AMOUNT", "UNUSUAL_HOUR"]

    # Agent output
    fraud_analysis: str               # Final human-readable summary
    recommendation: Literal["Approve", "Flag", "Escalate"]
    recommendation_strength: int      # 1-5 integer

    # Guardrails
    blocked: bool
    block_reason: Optional[str]

    # Human-in-the-loop
    analyst_choice: Optional[Literal["approve", "flag", "escalate"]]
    decision_id: Optional[int]        # DB row id; used to UPDATE after email sends
    email_subject: Optional[str]
    email_body: Optional[str]
    email_to: Optional[str]
    email_cancelled: bool
    email_sent: bool
