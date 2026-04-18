import os

import resend
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from database import mark_email_sent
from nodes.guardrails import redact_pii
from state import FraudState

_MODEL = "llama3.2"
_TEMP = 0
_FROM = "Fraud Bot <onboarding@resend.dev>"

_system = """\
You write escalation emails for a fraud investigation team.
Keep it factual and non-accusatory — describe what was observed, not what the customer intended.
No customer PII. Body should be 4-6 sentences. Subject line under 80 characters.
Respond with JSON only: {{ "subject": "...", "body": "..." }}
"""

_human = """\
Case {case_id} — Account {account_id}, ${amount} at {merchant}
Risk flags: {risk_flags}
Analysis: {fraud_analysis}

Draft the escalation email.
"""

_prompt = ChatPromptTemplate.from_messages([("system", _system), ("human", _human)])


class EmailDraft(BaseModel):
    subject: str = Field(description="Subject line, max 80 chars")
    body: str = Field(description="4-6 sentence plain-text body, no PII")


def generate_email_node(state: FraudState) -> dict:
    """Draft escalation email with LLM, then pause for analyst review.

    Reads:  case_id, account_id, amount, merchant, risk_flags, fraud_analysis, email_to.
    Writes: email_subject, email_body, email_to, email_cancelled.
    """
    messages = _prompt.format_messages(
        case_id=state["case_id"],
        account_id=state["account_id"],
        amount=state["amount"],
        merchant=state["merchant"],
        risk_flags=state["risk_flags"],
        fraud_analysis=state["fraud_analysis"],
    )
    llm = ChatOllama(model=_MODEL, temperature=_TEMP).with_structured_output(EmailDraft)
    draft: EmailDraft = llm.invoke(messages)

    subject = redact_pii(draft.subject)
    body = redact_pii(draft.body)

    response = interrupt({
        "prompt": "Review the draft: [S]end / [E]dit / [C]ancel",
        "subject": subject,
        "body": body,
        "to": state.get("email_to") or "",
    })

    if not isinstance(response, dict) or "action" not in response:
        raise ValueError(f"Unexpected interrupt response: {response!r}")

    if response["action"] == "cancel":
        return {"email_cancelled": True}

    if response["action"] == "send":
        return {
            "email_cancelled": False,
            "email_subject": response.get("subject", subject),
            "email_body": response.get("body", body),
            "email_to": response.get("to") or state.get("email_to"),
        }

    raise ValueError(f"Unknown action: {response['action']!r}")


def send_email_node(state: FraudState) -> dict:
    """Send via Resend and mark the audit row.

    Reads:  email_subject, email_body, email_to, decision_id.
    Writes: email_sent.
    """
    api_key = os.environ.get("RESEND_API_KEY")
    if not api_key:
        raise RuntimeError("RESEND_API_KEY not set.")
    if not state.get("email_to"):
        raise RuntimeError("email_to is empty — cannot send.")

    resend.api_key = api_key
    try:
        resend.Emails.send({
            "from": _FROM,
            "to": [state["email_to"]],
            "subject": state["email_subject"],
            "html": f"<pre>{state['email_body']}</pre>",
        })
    except Exception as e:
        raise RuntimeError(f"Resend failed: {e}") from e

    if state.get("decision_id") is not None:
        mark_email_sent(state["decision_id"])
    return {"email_sent": True}
