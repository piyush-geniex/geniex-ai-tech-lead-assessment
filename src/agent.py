"""Orchestrator for the IT triage agent.

Confidence approach:
- Confidence is computed from deterministic system signals: retrieval quality
  (top similarity score + score margin) and response structure completeness
  (all required output fields present).
- This is preferred over model self-reported confidence because model-
  generated confidence is often poorly calibrated in production.
- Trade-offs: this is conservative and may route some good classifications to
  human review, but it reduces silent auto-classification failures.
"""

from config import (
    client,
    MODEL,
    MAX_TOKENS,
    MAX_HISTORY_MESSAGES,
    SIMILARITY_THRESHOLD,
    RETRIEVAL_TOP_K,
    CONFIDENCE_MIN_TOP_SCORE,
    CONFIDENCE_MIN_MARGIN,
)
from tools import TOOLS, execute_tool
from prompts import SYSTEM_PROMPT
from parser import parse_triage_response
from retrieval import retrieve_chunks


def _prune_history(history_list):
    """Keep only the most recent messages to prevent context exhaustion."""
    if len(history_list) > MAX_HISTORY_MESSAGES:
        del history_list[:-MAX_HISTORY_MESSAGES]
    return history_list


def _has_required_output_fields(raw_response_text):
    upper_text = raw_response_text.upper()
    required_fields = ["CATEGORY:", "PRIORITY:", "ASSIGNED_TEAM:", "SUMMARY:"]
    return all(field in upper_text for field in required_fields)


def _assess_confidence(ticket_text, raw_response_text):
    retrieved = retrieve_chunks(
        query_text=ticket_text,
        top_k=RETRIEVAL_TOP_K,
        similarity_threshold=SIMILARITY_THRESHOLD,
    )

    top_score = retrieved[0][1] if retrieved else 0.0
    second_score = retrieved[1][1] if len(retrieved) > 1 else 0.0
    score_margin = top_score - second_score
    has_structured_output = _has_required_output_fields(raw_response_text)

    is_confident = (
        top_score >= CONFIDENCE_MIN_TOP_SCORE
        and score_margin >= CONFIDENCE_MIN_MARGIN
        and has_structured_output
    )

    return {
        "is_confident": is_confident,
        "top_retrieval_score": round(top_score, 4),
        "retrieval_score_margin": round(score_margin, 4),
        "has_structured_output": has_structured_output,
    }


def triage_ticket(ticket_text, ticket_id, conversation_history):
    """Process a single ticket through the triage loop."""

    conversation_history.append({"role": "user", "content": ticket_text})

    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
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

        response = client.messages.create(
            model=MODEL,
            max_tokens=MAX_TOKENS,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=conversation_history,
        )

    raw_response = response.content[0].text
    conversation_history.append({"role": "assistant", "content": response.content})

    _prune_history(conversation_history)

    result = parse_triage_response(raw_response)
    confidence = _assess_confidence(ticket_text, raw_response)

    result["ticket_id"] = ticket_id
    result["needs_human_review"] = not confidence["is_confident"]
    result["confidence"] = {
        "top_retrieval_score": confidence["top_retrieval_score"],
        "retrieval_score_margin": confidence["retrieval_score_margin"],
        "has_structured_output": confidence["has_structured_output"],
    }
    if not confidence["is_confident"]:
        result["review_reason"] = (
            "Low confidence from retrieval quality and/or response structure checks"
        )

    return result
