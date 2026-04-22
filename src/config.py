"""Configuration for the IT Helpdesk Triage Agent.

Confidence mechanism rationale:
- Confidence should be computed from deterministic runtime evidence rather than
  model self-reported certainty because deterministic signals are more stable
  and auditable in production.
- We use thresholded signals (retrieval strength and ambiguity) to decide when
  auto-classification is unsafe and human review is required.
- Trade-off: conservative thresholds increase review volume, but this is safer
  than silently auto-routing ambiguous tickets.
"""

import anthropic

client = anthropic.Anthropic()

# Model settings
MODEL = "claude-sonnet-4-20250514"
MAX_TOKENS = 1024
MODEL_TEMPERATURE = 0.0

# Conversation management
MAX_HISTORY_MESSAGES = 10

# RAG retrieval settings
SIMILARITY_THRESHOLD = 0.85
RETRIEVAL_TOP_K = 3

# Confidence gating thresholds
CONFIDENCE_REVIEW_THRESHOLD = 0.72
CONFIDENCE_MIN_TOP_SCORE = 0.83
CONFIDENCE_MIN_MARGIN = 0.025
