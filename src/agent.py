"""Orchestrator for the IT triage agent.

Confidence mechanism rationale:
- The agent computes confidence from deterministic evidence after classification
  and flags uncertain cases for human review.
- This is safer than relying on model self-reported confidence, which is often
  poorly calibrated for operational routing decisions.
- Trade-off: some borderline tickets may be escalated to humans, increasing
  review load in exchange for higher safety.
"""

import time

from config import (
    client,
    MODEL,
    MAX_TOKENS,
    MAX_HISTORY_MESSAGES,
    MODEL_TEMPERATURE,
    CONFIDENCE_REVIEW_THRESHOLD,
    CONFIDENCE_MIN_TOP_SCORE,
    CONFIDENCE_MIN_MARGIN,
)
from tools import TOOLS, execute_tool
from prompts import SYSTEM_PROMPT
from parser import parse_triage_response
from confidence import evaluate_confidence


def _prune_history(history_list):
    """Keep only the most recent messages to prevent context exhaustion."""
    if len(history_list) > MAX_HISTORY_MESSAGES:
        del history_list[:-MAX_HISTORY_MESSAGES]
    return history_list


def _create_message_with_retry(**kwargs):
    """Call the LLM API with bounded retry and exponential backoff."""
    for attempt in range(3):
        try:
            return client.messages.create(**kwargs)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def _extract_text(content_blocks):
    """Safely extract the first text block from provider response content."""
    for block in content_blocks:
        if getattr(block, "type", None) == "text":
            return block.text
    raise ValueError("No text block found in model response")


def triage_ticket(ticket_text, ticket_id, conversation_history):
    """Process a single ticket through the triage loop."""

    conversation_history.append({"role": "user", "content": ticket_text})

    response = _create_message_with_retry(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        temperature=MODEL_TEMPERATURE,
        system=SYSTEM_PROMPT,
        tools=TOOLS,
        messages=conversation_history,
    )

    while response.stop_reason == "tool_use":
        tool_block = next(b for b in response.content if b.type == "tool_use")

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
            temperature=MODEL_TEMPERATURE,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=conversation_history,
        )

    raw_response = _extract_text(response.content)
    conversation_history.append({"role": "assistant", "content": response.content})

    _prune_history(conversation_history)

    result = parse_triage_response(raw_response)
    result["ticket_id"] = ticket_id
    result.update(
        evaluate_confidence(
            ticket_text,
            result,
            review_threshold=CONFIDENCE_REVIEW_THRESHOLD,
            min_top_score=CONFIDENCE_MIN_TOP_SCORE,
            min_margin=CONFIDENCE_MIN_MARGIN,
        )
    )

    return result
