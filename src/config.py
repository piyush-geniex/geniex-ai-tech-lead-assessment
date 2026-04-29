"""Configuration for the IT Helpdesk Triage Agent.

Confidence approach:
- Confidence thresholds are centrally configured so production teams can tune
  review sensitivity without changing confidence logic.
- Centralized thresholds are chosen over hardcoded values in agent logic to
  improve operational control and incident response speed.
- Trade-offs: static thresholds can drift as data changes; periodic calibration
  is required to maintain precision/recall of human-review routing.
"""

import anthropic

client = anthropic.Anthropic()

# Model settings
MODEL = "claude-sonnet-4-20250514"
MAX_TOKENS = 1024

# Conversation management
MAX_HISTORY_MESSAGES = 10

# RAG retrieval settings
SIMILARITY_THRESHOLD = 0.85
RETRIEVAL_TOP_K = 3

# Confidence routing settings
CONFIDENCE_MIN_TOP_SCORE = 0.88
CONFIDENCE_MIN_MARGIN = 0.015
