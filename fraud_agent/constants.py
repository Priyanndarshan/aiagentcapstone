# constants.py has been removed.
# Rule thresholds and rule definitions → rules.py
# LLM / PII / guardrail / email settings  → config.py
raise ImportError(
    "constants.py no longer exists. "
    "Import rule constants from rules.py and all other settings from config.py."
)
