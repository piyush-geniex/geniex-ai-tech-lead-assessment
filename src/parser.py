"""Response parsing for structured triage output.

Confidence note:
- Confidence uses deterministic parser metadata: a classification is less
  trustworthy when required fields are missing and defaulted.
- This is preferred over asking the model for a confidence score because parse
  completeness is observable and repeatable.
- The trade-off is conservative review: malformed but possibly correct text is
  flagged for a human instead of being silently auto-classified.
"""

import re

TRIAGE_FIELDS = ["CATEGORY", "PRIORITY", "ASSIGNED_TEAM", "SUMMARY"]

DEFAULT_VALUES = {
    "category": "other",
    "priority": "medium",
    "assigned_team": "L1",
    "summary": "Unable to parse model response",
}


def parse_triage_response(raw_text):
    """Parse the model's structured response into a dict.

    Extracts FIELD: value pairs from the model's text output.
    Falls back to defaults for any missing field.
    """
    result, _ = parse_triage_response_with_metadata(raw_text)
    return result


def parse_triage_response_with_metadata(raw_text):
    """Parse the model response and return parse metadata for confidence."""
    result = {}
    parsed_fields = []
    missing_fields = []

    for field in TRIAGE_FIELDS:
        match = re.search(rf"{field}:\s*(.+)", raw_text)
        if match:
            result[field.lower()] = match.group(1).strip()
            parsed_fields.append(field.lower())
        else:
            result[field.lower()] = DEFAULT_VALUES[field.lower()]
            missing_fields.append(field.lower())

    metadata = {
        "parsed_fields": parsed_fields,
        "missing_fields": missing_fields,
    }
    return result, metadata
