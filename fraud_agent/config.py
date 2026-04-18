# Removed. Settings have moved to the files that use them:
#   LLM settings (model, temperature)  →  nodes/agent.py, nodes/email_node.py
#   PII patterns + guardrail word-lists →  nodes/guardrails.py
#   Email sender address                →  nodes/email_node.py
#   Rule thresholds                     →  rules.json / rules.py
raise ImportError("config.py has been removed. See comment above for where each setting lives.")
