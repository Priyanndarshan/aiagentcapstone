from typing import Literal

from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field

from state import FraudState
from tools import tools

_MODEL = "llama3.2"
_TEMP = 0
_MAX_TOOL_CALLS = 4

_system = """\
You're a fraud analyst assistant helping review suspicious transactions.
The human analyst always makes the final call — your job is to gather evidence and give a clear recommendation.

Use the available tools to look up the account, check spend patterns, and find similar past fraud cases.
Report what you observed. Don't assert intent or accuse the customer.
If signals are mixed, recommend Flag and let the analyst decide.
Only recommend Escalate when multiple risk indicators clearly align.

Once you've gathered evidence, you'll be asked for a structured JSON response:

{{
  "summary": "<2-4 sentence factual summary>",
  "risk_indicators": ["<what you observed>", ...],
  "recommendation": "Approve" | "Flag" | "Escalate",
  "recommendation_strength": <1-5 integer>
}}
"""

_human = """\
Case {case_id}
Account: {account_id} | Amount: ${amount} | Merchant: {merchant}
Time: {transaction_time}
Note: {clean_description}

Rule engine — score: {risk_score}/100, flags: {risk_flags}

Investigate using the tools, then give your structured analysis.
"""

_prompt = ChatPromptTemplate.from_messages([("system", _system), ("human", _human)])


class FraudAnalysisOutput(BaseModel):
    summary: str
    risk_indicators: list[str] = Field(default_factory=list)
    recommendation: Literal["Approve", "Flag", "Escalate"]
    recommendation_strength: int = Field(ge=1, le=5)


def agent_node(state: FraudState) -> dict:
    """Tool-call loop followed by a structured output pass.

    Reads:  case_id, account_id, amount, merchant, transaction_time,
            clean_description, risk_score, risk_flags.
    Writes: fraud_analysis, recommendation, recommendation_strength, risk_flags.
    """
    llm = ChatOllama(model=_MODEL, temperature=_TEMP).bind_tools(tools)
    tool_map = {t.name: t for t in tools}

    messages = _prompt.format_messages(
        case_id=state["case_id"],
        account_id=state["account_id"],
        amount=state["amount"],
        merchant=state["merchant"],
        transaction_time=state["transaction_time"],
        clean_description=state.get("clean_description") or "none",
        risk_score=state["risk_score"],
        risk_flags=state["risk_flags"],
    )

    for _ in range(_MAX_TOOL_CALLS):
        response = llm.invoke(messages)
        messages.append(response)
        calls = getattr(response, "tool_calls", None) or []
        if not calls:
            break
        for tc in calls:
            try:
                fn = tool_map.get(tc["name"])
                result = fn.invoke(tc["args"]) if fn else {"error": f"unknown tool: {tc['name']}"}
            except Exception as e:
                result = {"error": str(e)}
            messages.append(ToolMessage(content=str(result), tool_call_id=tc["id"]))

    # Second pass — structured output on a clean LLM instance (no tools bound)
    structured = ChatOllama(model=_MODEL, temperature=_TEMP).with_structured_output(FraudAnalysisOutput)
    messages.append(HumanMessage(content="Produce your final structured analysis now. No more tool calls."))
    out: FraudAnalysisOutput = structured.invoke(messages)

    return {
        "fraud_analysis": out.summary,
        "recommendation": out.recommendation,
        "recommendation_strength": out.recommendation_strength,
        "risk_flags": sorted(set(state["risk_flags"] + out.risk_indicators)),
    }
