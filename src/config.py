"""Configuration for the IT Helpdesk Triage Agent.

Confidence note:
- Confidence tests should be able to import retrieval, tools, and agent modules
  without creating an external LLM client.
- The Anthropic client is initialized lazily so deterministic confidence and
  parser checks do not depend on API keys or network-ready provider setup.
- The trade-off is that missing Anthropic configuration fails at first real LLM
  use instead of import time, which keeps offline assessment tests runnable.
"""


class LazyAnthropicClient:
    """Initialize Anthropic only when the LLM is actually called."""

    def __init__(self):
        self._client = None

    @property
    def messages(self):
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic()
        return self._client.messages


client = LazyAnthropicClient()

# Model settings
MODEL = "claude-sonnet-4-20250514"
MAX_TOKENS = 1024

# Conversation management
MAX_HISTORY_MESSAGES = 10

# RAG retrieval settings
SIMILARITY_THRESHOLD = 0.85
RETRIEVAL_TOP_K = 3
