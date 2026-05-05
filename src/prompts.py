# Confidence approach: the model is asked to self-report confidence as part of its
# structured output. At temperature=0 this signal is stable and grounded in the
# model's own reasoning — it sees the retrieved runbook content (or the absence
# of it) and can judge how certain its classification is.
#
# Why this over alternatives:
#   - Retrieval score alone misses cases where the ticket is genuinely ambiguous
#     even when a runbook was found (e.g. EVAL-010: SSO + Chrome = access or software?).
#   - Multiple sampling is accurate but doubles latency and cost.
#   - Self-reported confidence at temperature=0 is cheap, fast, and captures
#     semantic uncertainty that mechanical signals cannot.
#
# Trade-offs: the model can be overconfident on out-of-distribution tickets.
# agent.py adds a hard override: if retrieval returned no runbook at all,
# confidence is forced to "low" regardless of what the model reports.

"""System prompt for the IT helpdesk triage agent."""

SYSTEM_PROMPT = """\
You are an IT helpdesk triage assistant. Your job is to classify \
incoming support tickets accurately.

When given a support ticket:

1. Call the search_runbooks tool to find relevant troubleshooting steps
2. Use the retrieved runbook information to inform your classification
3. Respond with your classification

Respond in exactly this format:
CATEGORY: <one of: network, software, hardware, access, other>
PRIORITY: <one of: low, medium, high, critical>
ASSIGNED_TEAM: <one of: L1, L2, L3, security>
SUMMARY: <one sentence summary including the recommended first troubleshooting step>
CONFIDENCE: <one of: high, medium, low>

Confidence guidelines:
- high: category, priority, and team are clear; runbook steps directly match the issue
- medium: classification is reasonable but the ticket is ambiguous or runbook match is partial
- low: ticket is unclear, spans multiple categories, or no matching runbook was found
"""
