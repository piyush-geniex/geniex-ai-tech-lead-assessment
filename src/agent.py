"""
Confidence Strategy:
- Confidence is determined using deterministic system signals instead of LLM self-reported confidence scores.
- The system checks:
    1. Retrieval quality
    2. Parser reliability
    3. Agreement between retrieved runbook categories and final classification

Why:
- LLM confidence scores are often poorly calibrated and unreliable in production systems.
- Retrieval grounding and consistency checks are easier to validate, debug, and monitor over time.

Trade-offs:
- Thresholds may require tuning using real ticket data.
- Conservative confidence rules may increase human review volume but reduce incorrect auto-classifications.
"""

from config import client, MODEL, MAX_TOKENS, MAX_HISTORY_MESSAGES
from tools import TOOLS, execute_tool
from prompts import SYSTEM_PROMPT
from parser import parse_triage_response
from retrieval import retrieve_chunks


def _prune_history(history_list):
    """Keep only the most recent messages to prevent context exhaustion."""
    if len(history_list) > MAX_HISTORY_MESSAGES:
        del history_list[:-MAX_HISTORY_MESSAGES]
    return history_list


def needs_human_review(ticket_text, result):
    """
    Determine whether the classification should be reviewed by a human.

    Confidence is based on:
    - retrieval quality
    - parser reliability
    - agreement between retrieved evidence and final classification

    Note:
    Retrieval is recomputed here for simplicity and to avoid larger
    orchestration changes in this small codebase. In a production
    system, retrieval metadata would ideally be reused from the
    original tool execution.
    """

    retrieved_chunks = retrieve_chunks(ticket_text)

    # No matching runbook evidence retrieved
    if not retrieved_chunks:
        return True, "no matching runbook evidence"

    # Weak retrieval grounding
    top_score = retrieved_chunks[0][1]

    if top_score < 0.90:
        return True, "weak retrieval similarity"

    # Parser fallback indicates malformed model output
    if result["summary"] == "Unable to parse model response":
        return True, "model response parsing failed"

    # Check whether retrieved evidence supports the predicted category
    retrieved_categories = [
        chunk.category for chunk, _ in retrieved_chunks
    ]

    dominant_category = max(
        set(retrieved_categories),
        key=retrieved_categories.count,
    )

    if result["category"] != dominant_category:
        return True, "classification does not match retrieved evidence"

    return False, None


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

    conversation_history.append(
        {"role": "assistant", "content": response.content}
    )

    _prune_history(conversation_history)

    result = parse_triage_response(raw_response)

    needs_review, confidence_reason = needs_human_review(ticket_text,result)

    result["ticket_id"] = ticket_id
    result["needs_human_review"] = needs_review

    if confidence_reason:
        result["confidence_reason"] = confidence_reason

    return result