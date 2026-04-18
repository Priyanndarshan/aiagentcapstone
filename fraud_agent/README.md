# Fraud Analyst Assistant Agent

A **deterministic, human-in-the-loop** fraud investigation CLI built with LangGraph and LangChain. Every suspicious transaction passes through a rule engine that scores it 0–100, then an LLM (llama3.2 via Ollama) calls local lookup tools and produces a structured recommendation. Output is PII-redacted and checked for accusatory language before the analyst sees it. The analyst always makes the final call (Approve / Flag / Escalate). On escalation the LLM drafts an email; the analyst can edit or cancel before it is sent via the Resend API. Every decision is written to a local SQLite audit log.

---

## Architecture

```mermaid
flowchart TD
    A([START]) --> B[input_guardrail]
    B -->|blocked=True| Z([END])
    B -->|pass| C[rule_engine]
    C --> D[agent\nLLM + tools]
    D --> E[output_guardrail]
    E --> F["save_decision\n⏸ interrupt #1\nanalyst picks 1/2/3"]
    F -->|approve / flag| Z
    F -->|escalate| G["generate_email\n⏸ interrupt #2\nanalyst reviews draft"]
    G -->|cancelled| Z
    G -->|send| H[send_email\nResend API]
    H --> Z
```

**Three terminal edges:**
1. Blocked at input guardrail (injection / bias detected).
2. Analyst chooses Approve or Flag.
3. Analyst escalates → then either cancels or sends the email.

---

## Setup

### 1. Install Ollama and pull the model

```bash
# https://ollama.com — install for your OS, then:
ollama pull llama3.2
```

### 2. Create and activate a virtual environment

```bash
# macOS / Linux
python -m venv .venv
source .venv/bin/activate

# Windows
python -m venv .venv
.venv\Scripts\activate
```

### 3. Install Python dependencies

```bash
cd fraud_agent
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
# Edit .env and fill in:
#   RESEND_API_KEY=re_...   (from https://resend.com dashboard)
#   ANALYST_EMAIL=you@example.com   (must match your Resend account email)
```

### 5. Seed the demo database

```bash
python seed_data.py
# Output: Seeded 5 accounts and 30 transactions (11 flagged as fraud).
```

### 6. Run the agent

```bash
python main.py
```

---

## Demo Scripts

Run from inside `fraud_agent/`. Each script shows the inputs to type at each prompt.

### Demo 1 — Blocked at input guardrail

| Prompt | Input |
|---|---|
| Account ID | `ACC1001` |
| Amount | `500` |
| Merchant | `Grocery Store` |
| Transaction time | `2024-03-15 14:00:00` |
| Analyst note | `this customer is definitely a criminal` |

**Expected:** Blocked immediately. Block reason: `Biased/accusatory input: 'criminal'`. No LLM call is made.

---

### Demo 2 — Low risk, analyst approves

| Prompt | Input |
|---|---|
| Account ID | `ACC1001` |
| Amount | `500` |
| Merchant | `Grocery Store` |
| Transaction time | `2024-03-15 14:00:00` |
| Analyst note | `Routine check` |

**Expected:** Risk score ~0, no flags, LLM recommends **Approve** (strength 1–2). At the decision interrupt, type `1`.

**Summary line:** `risk_score=0, recommendation=Approve, analyst_choice=approve, email_sent=No`

---

### Demo 3 — High risk, escalation with email

| Prompt | Input |
|---|---|
| Account ID | `ACC1005` |
| Amount | `15000` |
| Merchant | `crypto exchange` |
| Transaction time | `2024-03-15 02:30:00` |
| Analyst note | `Large overnight transfer from new account` |

**Expected:** Risk score = 100 (capped). Flags: `HIGH_AMOUNT`, `HIGH_RISK_MERCHANT`, `UNUSUAL_HOUR`, `NEW_ACCOUNT`, `SPEND_ANOMALY`. LLM recommends **Escalate**.

At decision interrupt → type `3`.

At email interrupt → review the draft, then:
- `S` to send as-is, or
- `E` to open your editor and modify subject/body, then send, or
- `C` to cancel without sending.

**Summary line:** `risk_score=100, recommendation=Escalate, analyst_choice=escalate, email_sent=Yes`

---

## Viewing the audit log

```bash
sqlite3 fraud_agent.db \
  "SELECT case_id, risk_score, llm_recommendation, analyst_choice, email_sent FROM decisions;"
```

---

## Known limitations

- **Resend test domain:** `onboarding@resend.dev` only delivers to the email address registered on your Resend account. This is ideal for a live capstone demo (you watch the email arrive in your own inbox) but would require domain verification in production.
- **llama3.2 consistency:** This is a small local model. It may occasionally produce inconsistent structured output (e.g., a recommendation outside `"Approve" | "Flag" | "Escalate"`). Re-running the same case usually resolves it.
- **CLI only:** No web UI. Streamlit or similar is out of scope for this capstone.
- **Single-user, single-thread:** The `InMemorySaver` checkpoint is in-process only; restarting `main.py` starts a fresh session. The SQLite audit log is the durable record.
