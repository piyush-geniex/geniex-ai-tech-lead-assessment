"""Orchestrator for the IT triage agent.

Confidence approach:
- We use deterministic runtime signals rather than self-reported LLM confidence:
  (1) response includes all required structured fields, (2) parsed enum values are valid,
  and (3) retrieval returned a concrete runbook match.
- This was chosen because these signals are observable and reproducible in production,
  while model self-estimates can be overconfident and inconsistent.
- Trade-offs: this method may flag some correct outputs for review when retrieval is thin,
  but that false-positive bias is safer than silently auto-classifying uncertain tickets.
- We also retry transient LLM API failures with bounded exponential backoff so temporary
  transport/provider issues do not incorrectly route tickets as failed workflow outcomes.
"""

import re
import time
from config import client, MODEL, MAX_TOKENS, MAX_HISTORY_MESSAGES
from tools import TOOLS, execute_tool
from prompts import SYSTEM_PROMPT
from parser import parse_triage_response

REQUIRED_FIELDS = ("CATEGORY", "PRIORITY", "ASSIGNED_TEAM", "SUMMARY")
ALLOWED_CATEGORIES = {"network", "software", "hardware", "access", "other"}
ALLOWED_PRIORITIES = {"low", "medium", "high", "critical"}
ALLOWED_TEAMS = {"L1", "L2", "L3", "security"}
MAX_LLM_RETRIES = 3
INITIAL_RETRY_DELAY_SECONDS = 1.0


def _prune_history(history_list):
    """Keep only the most recent messages to prevent context exhaustion."""
    if len(history_list) > MAX_HISTORY_MESSAGES:
        del history_list[:-MAX_HISTORY_MESSAGES]
    return history_list


def _extract_text_response(response):
    """Extract text content safely from mixed response blocks."""
    text_blocks = [block.text for block in response.content if block.type == "text"]
    return "\n".join(text_blocks).strip()


def _has_all_required_fields(raw_response):
    """Check whether all required output keys are explicitly present."""
    for field in REQUIRED_FIELDS:
        if not re.search(rf"^{field}:\s*.+$", raw_response, flags=re.MULTILINE):
            return False
    return True


def _has_valid_enum_values(result):
    """Validate parsed categorical values against supported enums."""
    return (
        result.get("category") in ALLOWED_CATEGORIES
        and result.get("priority") in ALLOWED_PRIORITIES
        and result.get("assigned_team") in ALLOWED_TEAMS
    )


def _build_confidence(result, raw_response, last_tool_result):
    """Compute confidence score and low-confidence routing decision."""
    fields_present = _has_all_required_fields(raw_response)
    valid_enums = _has_valid_enum_values(result)
    retrieval_match = (
        bool(last_tool_result)
        and "No matching runbook found. Escalate to L2 support." not in last_tool_result
    )

    confidence_score = (
        0.35 * float(fields_present)
        + 0.35 * float(valid_enums)
        + 0.30 * float(retrieval_match)
    )

    signals = {
        "fields_present": fields_present,
        "valid_enums": valid_enums,
        "retrieval_match": retrieval_match,
    }
    needs_human_review = confidence_score < 0.70
    return confidence_score, signals, needs_human_review


def _create_message_with_retry(messages):
    """Call the model API with bounded exponential backoff."""
    attempt = 0
    delay_seconds = INITIAL_RETRY_DELAY_SECONDS
    last_error = None

    while attempt < MAX_LLM_RETRIES:
        try:
            return client.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                system=SYSTEM_PROMPT,
                tools=TOOLS,
                messages=messages,
            )
        except Exception as exc:  # Keep broad to catch provider/network transient failures.
            last_error = exc
            attempt += 1
            if attempt >= MAX_LLM_RETRIES:
                break
            time.sleep(delay_seconds)
            delay_seconds *= 2

    raise RuntimeError(
        f"LLM call failed after {MAX_LLM_RETRIES} attempts: {last_error}"
    ) from last_error


def triage_ticket(ticket_text, ticket_id, conversation_history):
    """Process a single ticket through the triage loop."""

    conversation_history.append({"role": "user", "content": ticket_text})
    last_tool_result = ""

    response = _create_message_with_retry(messages=conversation_history)

    while response.stop_reason == "tool_use":
        tool_block = next(b for b in response.content if b.type == "tool_use")

        tool_result = execute_tool(tool_block.name, tool_block.input)
        last_tool_result = tool_result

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

        response = _create_message_with_retry(messages=conversation_history)

    raw_response = _extract_text_response(response)
    conversation_history.append({"role": "assistant", "content": response.content})

    _prune_history(conversation_history)

    result = parse_triage_response(raw_response)
    result["ticket_id"] = ticket_id
    confidence_score, confidence_signals, needs_human_review = _build_confidence(
        result=result,
        raw_response=raw_response,
        last_tool_result=last_tool_result,
    )
    result["confidence_score"] = round(confidence_score, 2)
    result["confidence_signals"] = confidence_signals
    result["needs_human_review"] = needs_human_review

    return result
