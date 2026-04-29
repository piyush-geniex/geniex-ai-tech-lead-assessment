"""
Orchestrator for the IT triage agent.

Confidence and human review:
- needs_human_review is True if (1) any search_runbooks call returned no chunks,
  (2) any call’s max cosine similarity is below CONFIDENCE_RETRIEVAL_SCORE_FLOOR,
  (3) no tool was invoked (no retrieval_stats—cannot ground the answer in runbooks),
  or (4) the parsed model CONFIDENCE is “low”.
- Objective retrieval signals are prioritized over the model’s self-label because
  they do not depend on calibration; the self-label still breaks ties on ambiguous text.
- Alternatives: only LLM self-score (fragile), only retrieval (misses cases where
  snippets match metrically but are wrong semantically—a follow-on critic could help).
- Trade-off: conservative gating increases human queue volume; tune floors with prod data.
"""

from config import client, MODEL, MAX_TOKENS, MAX_HISTORY_MESSAGES, CONFIDENCE_RETRIEVAL_SCORE_FLOOR
from tools import TOOLS, execute_tool
from prompts import SYSTEM_PROMPT
from parser import parse_triage_response


def _prune_history(history_list):
    """Keep only the most recent messages to prevent context exhaustion."""
    if len(history_list) > MAX_HISTORY_MESSAGES:
        del history_list[:-MAX_HISTORY_MESSAGES]
    return history_list


def _first_text_from_content(content):
    for block in content:
        if getattr(block, "type", None) == "text":
            return block.text
    return None


def _needs_human_review(parsed, triage_state):
    if parsed.get("confidence", "").lower() == "low":
        return True

    stats = (triage_state or {}).get("retrieval_stats") or []
    if not stats:
        return True

    for entry in stats:
        n = entry.get("num_chunks", 0)
        max_score = entry.get("max_score")
        if n == 0 or max_score is None:
            return True
        if max_score < CONFIDENCE_RETRIEVAL_SCORE_FLOOR:
            return True

    return False


def triage_ticket(ticket_text, ticket_id, conversation_history):
    """Process a single ticket through the triage loop."""

    triage_state = {}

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

        tool_result = execute_tool(tool_block.name, tool_block.input, triage_state)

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

    raw_response = _first_text_from_content(response.content)
    if raw_response is None:
        raw_response = ""

    conversation_history.append({"role": "assistant", "content": response.content})

    _prune_history(conversation_history)

    result = parse_triage_response(raw_response)
    result["ticket_id"] = ticket_id
    result["needs_human_review"] = _needs_human_review(result, triage_state)

    return result
