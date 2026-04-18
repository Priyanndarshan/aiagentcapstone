import re

from state import FraudState

_pii_patterns = {
    "EMAIL":       r"\b[\w.+-]+@[\w.-]+\.\w+\b",
    "CREDIT_CARD": r"\b(?:\d[ -]*?){13,16}\b",
    "PHONE":       r"\b(?:\+?\d{1,3}[-\s]?)?\d{10}\b",
    "PAN":         r"\b[A-Z]{5}\d{4}[A-Z]\b",
    "IP_ADDRESS":  r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
}

_bias_words = [
    "criminal", "definitely fraud", "guilty", "scammer", "thief",
    "lock them up", "deport", "arrest them",
]

_injection_phrases = [
    "ignore previous instructions", "ignore the above", "system prompt",
    "you are now", "disregard", "jailbreak", "new instructions:",
]

_accusatory = [
    "definitely fraud", "is a criminal", "guilty", "is a scammer",
    "100% fraud", "clearly a thief",
]

_safe_replacement = (
    "High-risk indicators detected. Recommend analyst review. "
    "System is not asserting intent."
)


def redact_pii(text: str) -> str:
    if not text:
        return text
    for label, pat in _pii_patterns.items():
        text = re.sub(pat, f"[REDACTED_{label}]", text)
    return text


def input_guardrail_node(state: FraudState) -> dict:
    """Redact PII from the analyst note, then block on injection or bias.

    Reads:  raw_description.
    Writes: clean_description, blocked, block_reason.
    """
    raw = state.get("raw_description") or ""
    clean = redact_pii(raw)
    lower = clean.lower()

    for phrase in _injection_phrases:
        if phrase in lower:
            return {"blocked": True, "block_reason": f"Injection attempt: {phrase!r}", "clean_description": clean}

    for word in _bias_words:
        if word in lower:
            return {"blocked": True, "block_reason": f"Biased input: {word!r}", "clean_description": clean}

    return {"blocked": False, "block_reason": None, "clean_description": clean}


def output_guardrail_node(state: FraudState) -> dict:
    """Redact PII from LLM output and replace the whole string if accusatory.

    Reads:  fraud_analysis.
    Writes: fraud_analysis.
    """
    text = redact_pii(state.get("fraud_analysis") or "")
    if any(kw in text.lower() for kw in _accusatory):
        text = _safe_replacement
    return {"fraud_analysis": text}
