import sqlite3
import json
from typing import Optional

DB_PATH = "fraud_agent.db"


def init_db() -> None:
    """Create all tables and indexes if they do not already exist."""
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS accounts (
                account_id        TEXT PRIMARY KEY,
                account_name      TEXT,
                avg_monthly_spend REAL,
                account_age_days  INTEGER,
                country           TEXT
            );

            CREATE TABLE IF NOT EXISTS transactions (
                txn_id     INTEGER PRIMARY KEY AUTOINCREMENT,
                account_id TEXT,
                amount     REAL,
                merchant   TEXT,
                txn_time   TEXT,
                was_fraud  INTEGER DEFAULT 0
            );

            CREATE INDEX IF NOT EXISTS idx_txn_account_time
                ON transactions (account_id, txn_time DESC);

            CREATE INDEX IF NOT EXISTS idx_txn_merchant
                ON transactions (merchant);

            CREATE TABLE IF NOT EXISTS decisions (
                decision_id              INTEGER PRIMARY KEY AUTOINCREMENT,
                case_id                  TEXT,
                account_id               TEXT,
                amount                   REAL,
                merchant                 TEXT,
                risk_score               INTEGER,
                risk_flags               TEXT,
                llm_recommendation       TEXT,
                recommendation_strength  INTEGER,
                analyst_choice           TEXT,
                fraud_analysis           TEXT,
                email_sent               INTEGER DEFAULT 0,
                created_at               TEXT DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()
    finally:
        conn.close()


def lookup_account(account_id: str) -> Optional[dict]:
    """Return the account row as a dict, or None if not found."""
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM accounts WHERE account_id = ?", (account_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_recent_transactions(account_id: str, limit: int = 10) -> list[dict]:
    """Return up to *limit* most-recent transactions for the given account."""
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """SELECT * FROM transactions
               WHERE account_id = ?
               ORDER BY txn_time DESC
               LIMIT ?""",
            (account_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_similar_past_fraud(
    merchant: str, amount: float, band_pct: float = 0.2
) -> list[dict]:
    """Return confirmed-fraud transactions matching merchant (LIKE) and amount band."""
    low = amount * (1 - band_pct)
    high = amount * (1 + band_pct)
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """SELECT * FROM transactions
               WHERE was_fraud = 1
                 AND merchant LIKE ?
                 AND amount BETWEEN ? AND ?""",
            (f"%{merchant}%", low, high),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def save_decision(state: dict) -> int:
    """Persist a new decision row and return the new decision_id.

    Serialises risk_flags as JSON. Uses state.get() for every optional field.
    Always inserts email_sent=0 on first save.
    """
    conn = sqlite3.connect(DB_PATH)
    try:
        cursor = conn.execute(
            """INSERT INTO decisions (
                case_id, account_id, amount, merchant,
                risk_score, risk_flags, llm_recommendation,
                recommendation_strength, analyst_choice,
                fraud_analysis, email_sent
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)""",
            (
                state.get("case_id"),
                state.get("account_id"),
                state.get("amount"),
                state.get("merchant"),
                state.get("risk_score"),
                json.dumps(state.get("risk_flags") or []),
                state.get("recommendation"),
                state.get("recommendation_strength"),
                state.get("analyst_choice"),
                state.get("fraud_analysis"),
            ),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def mark_email_sent(decision_id: int) -> None:
    """Set email_sent=1 on the decision row identified by its primary key."""
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.execute(
            "UPDATE decisions SET email_sent = 1 WHERE decision_id = ?",
            (decision_id,),
        )
        conn.commit()
    finally:
        conn.close()


def get_all_decisions(limit: int = 50) -> list[dict]:
    """Return up to *limit* most-recent decision rows."""
    conn = sqlite3.connect(DB_PATH)
    try:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM decisions ORDER BY created_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
