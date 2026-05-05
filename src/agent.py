# Confidence approach: this module adds a hard retrieval-failure override on top
# of the model's self-reported confidence. If search_runbooks returned no results
# ("No matching runbook found"), confidence is forced to "low" and the ticket is
# flagged for human review regardless of what the model said.
#
# Why this over relying solely on the model:
#   - The model sees the "No matching runbook found" message in its context but
#     might still emit CONFIDENCE: high if the category seems obvious from the
#     ticket text alone. That overconfidence is dangerous in production.
#   - The retrieval signal is mechanical and unforgeable — it's a fact about
#     the system, not an LLM judgement.
#
# Trade-offs: this creates two sources of truth for confidence. They are
# intentionally layered: model handles semantic ambiguity, retrieval handles
# the structural "we had no data" case. Either can independently trigger review.

"""Orchestrator for the IT triage agent."""

from config import client, MODEL, MAX_TOKENS, MAX_HISTORY_MESSAGES
from tools import TOOLS, execute_tool
from prompts import SYSTEM_PROMPT
from parser import parse_triage_response

NO_RUNBOOK_SENTINEL = "No matching runbook found"


def _prune_history(history_list):
    """Keep only the most recent messages to prevent context exhaustion."""
    if len(history_list) > MAX_HISTORY_MESSAGES:
        del history_list[:-MAX_HISTORY_MESSAGES]
    return history_list


def _extract_text(response):
    """Return the text from the first text block in the response."""
    for block in response.content:
        if block.type == "text":
            return block.text
    raise ValueError("No text block found in model response")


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

    # Track whether any tool call returned no runbook results.
    # Used as a hard override: missing runbook data always means low confidence.
    retrieval_failed = False

    while response.stop_reason == "tool_use":
        tool_block = next(b for b in response.content if b.type == "tool_use")

        tool_result = execute_tool(tool_block.name, tool_block.input)

        if NO_RUNBOOK_SENTINEL in tool_result:
            retrieval_failed = True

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

    raw_response = _extract_text(response)
    conversation_history.append({"role": "assistant", "content": response.content})

    _prune_history(conversation_history)

    result = parse_triage_response(raw_response)
    result["ticket_id"] = ticket_id

    # Hard override: if retrieval found nothing, confidence cannot be high or medium.
    if retrieval_failed:
        result["confidence"] = "low"
        result["needs_human_review"] = True

    return result
