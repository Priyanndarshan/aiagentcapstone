import os
import uuid

import streamlit as st
from dotenv import load_dotenv
from langgraph.types import Command

from database import init_db
from graph import build_graph

st.set_page_config(
    page_title="Fraud Analyst Assistant",
    page_icon="🔒",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def _setup():
    load_dotenv()
    init_db()


_setup()


# ── session state ────────────────────────────────────────────────────────────

def _init_state():
    defaults = {
        "phase": "form",   # form | decision | email | blocked | done
        "app": None,
        "config": None,
        "interrupt": None,
        "result": None,
    }
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)


_init_state()


# ── helpers ──────────────────────────────────────────────────────────────────

def _risk_badge(score: int) -> str:
    if score >= 70:
        return f"🔴 **{score}/100** — High Risk"
    if score >= 40:
        return f"🟡 **{score}/100** — Medium Risk"
    return f"🟢 **{score}/100** — Low Risk"


def _flag_chips(flags: list) -> str:
    if not flags:
        return "_none_"
    return "  ".join(f"`{f}`" for f in flags)


def _start_analysis(account_id, amount, merchant, txn_time, note):
    case_id = f"CASE-{uuid.uuid4().hex[:8].upper()}"
    initial_state = {
        "messages": [],
        "case_id": case_id,
        "account_id": account_id,
        "amount": float(amount),
        "merchant": merchant,
        "transaction_time": txn_time,
        "raw_description": note,
        "clean_description": None,
        "risk_score": 0,
        "risk_flags": [],
        "fraud_analysis": "",
        "recommendation": "Flag",
        "recommendation_strength": 1,
        "blocked": False,
        "block_reason": None,
        "analyst_choice": None,
        "decision_id": None,
        "email_subject": None,
        "email_body": None,
        "email_to": os.environ.get("ANALYST_EMAIL"),
        "email_cancelled": False,
        "email_sent": False,
    }
    app = build_graph()
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    with st.spinner("Running rule engine and LLM analysis — this may take a moment…"):
        try:
            app.invoke(initial_state, config=config)
        except Exception as e:
            st.error(f"Analysis error: {e}")
            return

    st.session_state.app = app
    st.session_state.config = config
    snap = app.get_state(config)

    if snap.values.get("blocked"):
        st.session_state.phase = "blocked"
        st.session_state.result = snap.values
    elif snap.next:
        st.session_state.interrupt = snap.tasks[0].interrupts[0].value
        st.session_state.phase = "decision"
    else:
        st.session_state.phase = "done"
        st.session_state.result = snap.values


def _resume(value):
    app = st.session_state.app
    config = st.session_state.config
    with st.spinner("Processing…"):
        try:
            app.invoke(Command(resume=value), config=config)
        except Exception as e:
            st.error(f"Error: {e}")
            return

    snap = app.get_state(config)
    if snap.next:
        payload = snap.tasks[0].interrupts[0].value
        st.session_state.interrupt = payload
        st.session_state.phase = "email" if ("subject" in payload and "body" in payload) else "decision"
    else:
        st.session_state.phase = "done"
        st.session_state.result = snap.values
    st.rerun()


def _reset():
    for k in list(st.session_state.keys()):
        del st.session_state[k]
    _init_state()


# ── sidebar ───────────────────────────────────────────────────────────────────

def _sidebar():
    with st.sidebar:
        st.markdown("## 🔒 Fraud Assistant")
        st.caption("Deterministic rules + LLM reasoning + human decision")
        st.divider()

        resend_ok = bool(os.environ.get("RESEND_API_KEY"))
        email_ok = bool(os.environ.get("ANALYST_EMAIL"))
        st.markdown("**Environment**")
        st.markdown(f"{'✅' if resend_ok else '⚠️'} RESEND_API_KEY {'set' if resend_ok else 'not set — email sending will fail'}")
        st.markdown(f"{'✅' if email_ok else '⚠️'} ANALYST_EMAIL {'set' if email_ok else 'not set'}")
        st.divider()

        st.markdown("**Demo accounts**")
        st.markdown(
            "| ID | Avg spend | Age |\n"
            "|---|---|---|\n"
            "| ACC1001 | $300/mo | 5 yrs |\n"
            "| ACC1002 | $2k/mo | 2 yrs |\n"
            "| ACC1003 | $8k/mo | 10 yrs |\n"
            "| ACC1004 | $500/mo | 2 yrs |\n"
            "| ACC1005 | $50/mo | **10 days** |"
        )

        phase = st.session_state.phase
        if phase != "form":
            st.divider()
            if st.button("↩ Start New Case", use_container_width=True):
                _reset()
                st.rerun()


# ── pages ─────────────────────────────────────────────────────────────────────

def page_form():
    st.title("Fraud Analyst Assistant")
    st.markdown("Fill in the transaction details and submit to run the rule engine and LLM analysis.")
    st.divider()

    with st.form("tx_form", border=True):
        col_l, col_r = st.columns(2)
        with col_l:
            account_id = st.text_input("Account ID", value="ACC1001", placeholder="e.g. ACC1001")
            amount = st.number_input("Amount (USD)", min_value=0.01, value=500.0, step=0.01, format="%.2f")
            merchant = st.text_input("Merchant", value="Grocery Store")
        with col_r:
            txn_time = st.text_input("Transaction Time (ISO 8601)", value="2024-03-15 14:00:00",
                                     help="e.g. 2024-03-15 02:30:00")
            note = st.text_area("Analyst Note", value="Routine check", height=130,
                                help="Free text — PII will be automatically redacted")

        submitted = st.form_submit_button("🔍 Analyze Transaction", use_container_width=True, type="primary")

    if submitted:
        _start_analysis(account_id, amount, merchant, txn_time, note)
        st.rerun()


def page_blocked():
    r = st.session_state.result
    st.title("🚫 Transaction Blocked")
    st.error(f"**Block reason:** {r.get('block_reason', 'Unknown')}", icon="🚫")
    st.markdown(f"Case `{r.get('case_id')}` was stopped at the input guardrail before reaching the LLM.")
    st.divider()
    if st.button("Start New Case", type="primary"):
        _reset()
        st.rerun()


def page_decision():
    payload = st.session_state.interrupt
    score = payload.get("risk_score", 0)
    flags = payload.get("risk_flags", [])
    rec = payload.get("recommendation", "Flag")
    strength = payload.get("recommendation_strength", 1)
    analysis = payload.get("fraud_analysis", "")

    st.title("📋 Case Review")
    st.caption(f"Case `{payload.get('case_id')}` · Account `{payload.get('account_id')}`")
    st.divider()

    # top metrics row
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Risk Score", f"{score} / 100")
    col2.metric("LLM Recommendation", rec)
    col3.metric("Strength", f"{strength} / 5")
    col4.metric("Amount", f"${payload.get('amount', 0):,.2f}")

    st.progress(score / 100)
    st.markdown(_risk_badge(score))
    st.divider()

    col_detail, col_analysis = st.columns([1, 2])
    with col_detail:
        st.markdown("**Transaction**")
        st.markdown(f"- Merchant: {payload.get('merchant')}")
        st.markdown(f"- Time: {payload.get('transaction_time', '—')}")
        st.divider()
        st.markdown("**Risk Flags**")
        st.markdown(_flag_chips(flags))

    with col_analysis:
        st.markdown("**LLM Analysis**")
        level = "error" if score >= 70 else "warning" if score >= 40 else "info"
        getattr(st, level)(analysis or "_No analysis available_")

    st.divider()
    st.markdown("### Your Decision")

    rec_index = {"Approve": 0, "Flag": 1, "Escalate": 2}.get(rec, 1)
    choice = st.radio(
        "Choose an action — you have the final say:",
        options=["Approve", "Flag for Review", "Escalate"],
        index=rec_index,
        horizontal=True,
        key="decision_radio",
    )

    st.markdown(" ")
    if st.button("Submit Decision", type="primary", use_container_width=True):
        mapping = {"Approve": 1, "Flag for Review": 2, "Escalate": 3}
        _resume(mapping[choice])


def page_email():
    payload = st.session_state.interrupt
    st.title("📧 Escalation Email")
    st.markdown("Review the LLM draft and edit before sending. No changes are required.")
    st.divider()

    to_addr = st.text_input("To", value=payload.get("to") or os.environ.get("ANALYST_EMAIL", ""),
                             placeholder="recipient@example.com")
    subject = st.text_input("Subject", value=payload.get("subject", ""))
    body = st.text_area("Body", value=payload.get("body", ""), height=220)

    st.divider()
    col_send, col_cancel = st.columns([3, 1])
    with col_send:
        if st.button("Send Email", type="primary", use_container_width=True):
            _resume({"action": "send", "subject": subject, "body": body, "to": to_addr})
    with col_cancel:
        if st.button("Cancel", use_container_width=True):
            _resume({"action": "cancel"})


def page_done():
    r = st.session_state.result
    score = r.get("risk_score", 0)
    choice = (r.get("analyst_choice") or "N/A").title()
    email_sent = r.get("email_sent", False)
    cancelled = r.get("email_cancelled", False)

    st.title("✅ Case Complete")
    st.divider()

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Case ID", r.get("case_id", "—"))
    col2.metric("Risk Score", f"{score} / 100")
    col3.metric("Your Decision", choice)
    col4.metric("Email Sent", "Yes" if email_sent else ("Cancelled" if cancelled else "No"))

    st.divider()

    col_left, col_right = st.columns([2, 1])
    with col_left:
        st.markdown("**LLM Analysis**")
        st.info(r.get("fraud_analysis") or "_Not available_")
    with col_right:
        st.markdown("**Risk Flags**")
        st.markdown(_flag_chips(r.get("risk_flags", [])))
        st.divider()
        st.markdown("**LLM Recommendation**")
        st.markdown(f"`{r.get('recommendation', '—')}` (strength {r.get('recommendation_strength', '—')}/5)")

    st.divider()
    st.button("Start New Case", type="primary", on_click=lambda: (_reset(), st.rerun()))


# ── router ────────────────────────────────────────────────────────────────────

_sidebar()

phase = st.session_state.phase
if phase == "form":
    page_form()
elif phase == "blocked":
    page_blocked()
elif phase == "decision":
    page_decision()
elif phase == "email":
    page_email()
elif phase == "done":
    page_done()
