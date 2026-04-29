"""
System prompt for the IT helpdesk triage agent.

Confidence in the prompt:
- We ask the model to self-label CONFIDENCE (high/medium/low) using a short rubric.
  Self-reports are noisy, so the orchestrator also uses objective retrieval scores
  from tool execution (see agent/tools) to decide needs_human_review.
- Alternatives considered: logprobs (not available here), duplicate LLM “critic” pass
  (latency/cost), or only retrieval—which ignores ambiguity the model sees in text.
- Trade-off: extra line in the prompt can be ignored or gamed; coupling human-review
  to retrieval max score is deterministic but may miss semantic false positives.
"""

SYSTEM_PROMPT = """\
You are an IT helpdesk triage assistant. Your job is to classify \
incoming support tickets accurately.

When given a support ticket:

1. Call the search_runbooks tool to find relevant troubleshooting steps
2. Use the retrieved runbook information to inform your classification
3. Respond with your classification

Set CONFIDENCE to:
- high: runbooks clearly match the issue and steps are actionable for this ticket
- medium: partial match, unclear root cause, or runbook steps may not apply
- low: no runbooks, contradicting snippets, or you are guessing

Respond in exactly this format:
CATEGORY: <one of: network, software, hardware, access, other>
PRIORITY: <one of: low, medium, high, critical>
ASSIGNED_TEAM: <one of: L1, L2, L3, security>
CONFIDENCE: <one of: high, medium, low>
SUMMARY: <one sentence summary including the recommended first troubleshooting step>
"""
