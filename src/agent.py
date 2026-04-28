"""Orchestrator for the IT triage agent.

Confidence mechanism:
- We combine two trustworthy production signals:
    1) Retrieval confidence (top cosine score + margin vs second result)
    2) Output quality checks (enum validity + non-default summary)
- This avoids relying on model self-reported confidence, which is often
    miscalibrated.

Trade-offs:
- Pros: deterministic, auditable, and robust to prompt wording changes.
- Cons: heuristic thresholds may require tuning with real traffic.
"""

from config import client, MODEL, MAX_TOKENS, MAX_HISTORY_MESSAGES
from tools import TOOLS, execute_tool
from prompts import SYSTEM_PROMPT
from parser import parse_triage_response, DEFAULT_VALUES
from retrieval import retrieve_chunks


VALID_CATEGORIES = {"network", "software", "hardware", "access", "other"}
VALID_PRIORITIES = {"low", "medium", "high", "critical"}
VALID_TEAMS = {"L1", "L2", "L3", "security"}

# Tickets below this score are routed to human review.
HUMAN_REVIEW_THRESHOLD = 0.72


def _prune_history(history_list):
    """Keep only the most recent messages to prevent context exhaustion."""
    if len(history_list) > MAX_HISTORY_MESSAGES:
        del history_list[:-MAX_HISTORY_MESSAGES]
    return history_list


def _extract_text_block(response):
    """Return the first text block from an Anthropic response."""
    for block in response.content:
        if getattr(block, "type", None) == "text":
            return block.text
    return ""


def _retrieval_confidence(ticket_text):
    """Compute confidence from retrieval relevance and rank separation."""
    # Use threshold=0.0 so we can always inspect top scores for confidence.
    ranked = retrieve_chunks(ticket_text, top_k=2, similarity_threshold=0.0)
    if not ranked:
        return 0.0, 0.0, 0.0

    top_score = ranked[0][1]
    second_score = ranked[1][1] if len(ranked) > 1 else 0.0
    margin = max(top_score - second_score, 0.0)

    # Blend absolute relevance with ambiguity margin.
    score = min(1.0, (0.8 * top_score) + (0.2 * min(1.0, margin * 2)))
    return score, top_score, margin


def _output_quality_confidence(parsed):
    """Compute confidence from parser output validity checks."""
    score = 1.0

    if parsed.get("category") not in VALID_CATEGORIES:
        score -= 0.35
    if parsed.get("priority") not in VALID_PRIORITIES:
        score -= 0.30
    if parsed.get("assigned_team") not in VALID_TEAMS:
        score -= 0.30

    summary = (parsed.get("summary") or "").strip()
    if summary == DEFAULT_VALUES["summary"]:
        score -= 0.25
    if len(summary) < 20:
        score -= 0.10

    return max(0.0, score)


def _build_confidence_fields(ticket_text, parsed):
    """Return confidence metadata and human-review routing flag."""
    retrieval_score, top_score, margin = _retrieval_confidence(ticket_text)
    output_score = _output_quality_confidence(parsed)
    confidence_score = round((0.7 * retrieval_score) + (0.3 * output_score), 3)

    reasons = []
    if top_score < 0.60:
        reasons.append("low_retrieval_relevance")
    if margin < 0.03:
        reasons.append("ambiguous_retrieval_match")
    if output_score < 0.75:
        reasons.append("output_validation_issues")

    needs_human_review = confidence_score < HUMAN_REVIEW_THRESHOLD

    return {
        "confidence_score": confidence_score,
        "needs_human_review": needs_human_review,
        "confidence_signals": {
            "retrieval_score": round(retrieval_score, 3),
            "top_retrieval_score": round(top_score, 3),
            "retrieval_margin": round(margin, 3),
            "output_quality_score": round(output_score, 3),
            "reasons": reasons,
        },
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

    raw_response = _extract_text_block(response)
    conversation_history.append({"role": "assistant", "content": response.content})

    _prune_history(conversation_history)

    result = parse_triage_response(raw_response)
    result["ticket_id"] = ticket_id
    result.update(_build_confidence_fields(ticket_text, result))

    return result
