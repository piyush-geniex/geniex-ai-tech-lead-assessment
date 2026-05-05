# Confidence approach: parse the CONFIDENCE field emitted by the model and
# derive needs_human_review from it. Defaulting to "low" on a missing field
# is a safe fail-open: if parsing breaks, we send the ticket to a human
# rather than silently auto-classifying with unknown confidence.
#
# Why this over alternatives:
#   - A post-hoc heuristic (e.g. checking if SUMMARY contains hedge words)
#     is fragile and easy to fool.
#   - Enforcing confidence as part of the structured output keeps the signal
#     in the same place as the classification — easy to audit together.
#
# Trade-offs: the model controls this field; a systematic prompt injection
# could force "high". agent.py's retrieval override mitigates the worst case.

"""Response parsing for structured triage output."""

import re

DEFAULT_VALUES = {
    "category": "other",
    "priority": "medium",
    "assigned_team": "L1",
    "summary": "Unable to parse model response",
    # Default to "low" so a parse failure is treated as uncertain,
    # not silently auto-approved.
    "confidence": "low",
}


def parse_triage_response(raw_text):
    """Parse the model's structured response into a dict.

    Extracts FIELD: value pairs from the model's text output.
    Falls back to defaults for any missing field.
    Derives needs_human_review from the confidence field.
    """
    result = {}

    for field in ["CATEGORY", "PRIORITY", "ASSIGNED_TEAM", "SUMMARY", "CONFIDENCE"]:
        match = re.search(rf"{field}:\s*(.+)", raw_text)
        if match:
            result[field.lower()] = match.group(1).strip().lower()
        else:
            result[field.lower()] = DEFAULT_VALUES[field.lower()]

    result["needs_human_review"] = result["confidence"] == "low"

    return result
