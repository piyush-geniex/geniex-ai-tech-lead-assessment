"""Orchestrator for the IT triage agent.

Confidence note:
- Confidence is added after parsing from deterministic parser metadata and
  retrieval evidence captured from the runbook search query.
- This is preferred over model self-confidence because API text can be
  inconsistent while parser and retrieval signals are inspectable.
- The trade-off is conservative escalation: uncertain tickets are flagged for
  human review rather than accepted as automatic classifications.
"""

import time

from config import (
    client,
    MODEL,
    MAX_TOKENS,
    MAX_HISTORY_MESSAGES,
    RETRIEVAL_TOP_K,
    SIMILARITY_THRESHOLD,
)
from tools import TOOLS, execute_tool
from prompts import SYSTEM_PROMPT
from parser import parse_triage_response_with_metadata
from retrieval import retrieve_chunks
from confidence import evaluate_confidence

MAX_LLM_ATTEMPTS = 3


def _prune_history(history_list):
    """Keep recent messages without orphaning a leading tool result."""
    while len(history_list) > MAX_HISTORY_MESSAGES:
        del history_list[0]
    while history_list and _is_tool_result_message(history_list[0]):
        del history_list[0]
    return history_list


def _is_tool_result_message(message):
    content = message.get("content")
    if message.get("role") != "user" or not isinstance(content, list):
        return False
    return any(
        isinstance(item, dict) and item.get("type") == "tool_result"
        for item in content
    )


def _create_message_with_retry(**kwargs):
    """Call the LLM API with bounded retry for transient failures."""
    last_error = None
    for attempt in range(MAX_LLM_ATTEMPTS):
        try:
            return client.messages.create(**kwargs)
        except Exception as exc:
            last_error = exc
            if attempt == MAX_LLM_ATTEMPTS - 1:
                break
            time.sleep(2 ** attempt)
    raise last_error


def _extract_text_response(response):
    """Return the first text block from an Anthropic response."""
    for block in response.content:
        if getattr(block, "type", None) == "text":
            return block.text
    raise ValueError("No text block in response")


def triage_ticket(ticket_text, ticket_id, conversation_history):
    """Process a single ticket through the triage loop."""

    retrieval_evidence = []
    conversation_history.append({"role": "user", "content": ticket_text})

    response = _create_message_with_retry(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=SYSTEM_PROMPT,
        tools=TOOLS,
        messages=conversation_history,
    )

    while response.stop_reason == "tool_use":
        tool_block = next(b for b in response.content if b.type == "tool_use")

        if tool_block.name == "search_runbooks":
            query = tool_block.input.get("query", "")
            retrieval_evidence = retrieve_chunks(
                query_text=query,
                top_k=RETRIEVAL_TOP_K,
                similarity_threshold=SIMILARITY_THRESHOLD,
            )

        tool_result = execute_tool(tool_block.name, tool_block.input)

        conversation_history.append(
            {"role": "assistant", "content": response.content}
        )
        conversation_history.append(
            {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": tool_block.id,
                        "content": tool_result,
                    }
                ],
            }
        )

        _prune_history(conversation_history)

        response = _create_message_with_retry(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=conversation_history,
        )

    raw_response = _extract_text_response(response)
    conversation_history.append({"role": "assistant", "content": response.content})

    _prune_history(conversation_history)

    result, parse_metadata = parse_triage_response_with_metadata(raw_response)
    result["ticket_id"] = ticket_id
    if not retrieval_evidence:
        retrieval_evidence = retrieve_chunks(
            query_text=ticket_text,
            top_k=RETRIEVAL_TOP_K,
            similarity_threshold=SIMILARITY_THRESHOLD,
        )
    result.update(evaluate_confidence(result, parse_metadata, retrieval_evidence))

    return result
