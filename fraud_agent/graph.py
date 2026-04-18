from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from nodes.agent import agent_node
from nodes.decision import save_decision_node
from nodes.email_node import generate_email_node, send_email_node
from nodes.guardrails import input_guardrail_node, output_guardrail_node
from nodes.rule_engine import rule_engine_node
from state import FraudState


def _after_input_guardrail(state: FraudState) -> str:
    return END if state.get("blocked") else "rule_engine"


def _after_decision(state: FraudState) -> str:
    return "generate_email" if state.get("analyst_choice") == "escalate" else END


def _after_email_draft(state: FraudState) -> str:
    return END if state.get("email_cancelled") else "send_email"


def build_graph():
    """Compile and return the fraud-analysis StateGraph.

    Calling this as a function (rather than at module level) avoids side effects
    on import and makes the graph testable in isolation.
    """
    workflow = StateGraph(FraudState)

    workflow.add_node("input_guardrail", input_guardrail_node)
    workflow.add_node("rule_engine", rule_engine_node)
    workflow.add_node("agent", agent_node)
    workflow.add_node("output_guardrail", output_guardrail_node)
    workflow.add_node("save_decision", save_decision_node)
    workflow.add_node("generate_email", generate_email_node)
    workflow.add_node("send_email", send_email_node)

    workflow.add_edge(START, "input_guardrail")
    workflow.add_conditional_edges(
        "input_guardrail",
        _after_input_guardrail,
        {END: END, "rule_engine": "rule_engine"},
    )
    workflow.add_edge("rule_engine", "agent")
    workflow.add_edge("agent", "output_guardrail")
    workflow.add_edge("output_guardrail", "save_decision")
    workflow.add_conditional_edges(
        "save_decision",
        _after_decision,
        {"generate_email": "generate_email", END: END},
    )
    workflow.add_conditional_edges(
        "generate_email",
        _after_email_draft,
        {"send_email": "send_email", END: END},
    )
    workflow.add_edge("send_email", END)

    return workflow.compile(checkpointer=InMemorySaver())
