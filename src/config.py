"""
Configuration for the IT Helpdesk Triage Agent.

Confidence gating:
- CONFIDENCE_RETRIEVAL_SCORE_FLOOR mirrors the idea that only retrievals with
  max cosine similarity at or above this bar are trustworthy for auto-triage.
  We reuse the same numeric bar as RAG retrieval for consistency.
- Trade-off: a higher floor flags more humans (precision vs coverage); a lower
  floor automates more but risks wrong fixes when runbooks are only weakly related.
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

# Auto-triage only when retrieval strength is at least this (max score per tool call)
CONFIDENCE_RETRIEVAL_SCORE_FLOOR = SIMILARITY_THRESHOLD
